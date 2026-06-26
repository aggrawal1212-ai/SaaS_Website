from __future__ import annotations

import time

from django.utils import timezone

_connected = False
_task_starts: dict[str, tuple[float, object]] = {}


def connect_observability_signals() -> None:
    global _connected
    if _connected:
        return
    try:
        from celery.signals import task_failure, task_postrun, task_prerun, task_retry
    except Exception:
        return

    task_prerun.connect(_task_prerun, weak=False)
    task_postrun.connect(_task_postrun, weak=False)
    task_failure.connect(_task_failure, weak=False)
    task_retry.connect(_task_retry, weak=False)
    _connected = True


def _task_prerun(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra):
    task_name = getattr(sender, "name", None) or getattr(task, "name", "") or "unknown"
    _task_starts[str(task_id or task_name)] = (time.perf_counter(), timezone.now())
    from .services import record_background_job_metric

    record_background_job_metric(
        task_name=task_name,
        task_id=str(task_id or ""),
        status="started",
        started_at=timezone.now(),
        context=_task_context(args=args, kwargs=kwargs, extra=extra),
    )


def _task_postrun(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **extra):
    task_name = getattr(sender, "name", None) or getattr(task, "name", "") or "unknown"
    key = str(task_id or task_name)
    started = _task_starts.pop(key, None)
    duration_ms = (time.perf_counter() - started[0]) * 1000 if started else None
    started_at = started[1] if started else None
    status = "succeeded" if str(state or "").upper() in {"SUCCESS", "SUCCEEDED"} else "unknown"
    from .services import record_background_job_metric

    record_background_job_metric(
        task_name=task_name,
        task_id=str(task_id or ""),
        status=status,
        duration_ms=duration_ms,
        started_at=started_at,
        finished_at=timezone.now(),
        context=_task_context(args=args, kwargs=kwargs, state=state, extra=extra),
    )


def _task_failure(sender=None, task_id=None, exception=None, args=None, kwargs=None, traceback=None, einfo=None, **extra):
    task_name = getattr(sender, "name", "") or "unknown"
    key = str(task_id or task_name)
    started = _task_starts.pop(key, None)
    duration_ms = (time.perf_counter() - started[0]) * 1000 if started else None
    started_at = started[1] if started else None
    context = _task_context(args=args, kwargs=kwargs, extra=extra)
    from .services import record_background_job_metric, record_exception

    record_background_job_metric(
        task_name=task_name,
        task_id=str(task_id or ""),
        status="failed",
        duration_ms=duration_ms,
        started_at=started_at,
        finished_at=timezone.now(),
        error=exception,
        context=context,
    )
    if exception is not None:
        record_exception(exception, source="celery", status_code=500, context={**context, "task_id": str(task_id or ""), "task_name": task_name})


def _task_retry(sender=None, request=None, reason=None, einfo=None, **extra):
    task_name = getattr(sender, "name", "") or "unknown"
    task_id = getattr(request, "id", "") if request is not None else ""
    from .services import record_background_job_metric

    record_background_job_metric(
        task_name=task_name,
        task_id=str(task_id or ""),
        status="retried",
        error=reason if isinstance(reason, BaseException) else None,
        context={"reason": str(reason or ""), "extra": _safe_extra(extra)},
    )


def _task_context(*, args=None, kwargs=None, state=None, extra=None):
    payload = {
        "args_count": len(args or []),
        "kwargs_keys": sorted((kwargs or {}).keys()),
        "state": str(state or ""),
        "extra": _safe_extra(extra or {}),
    }
    for key in ["tenant_id", "tenant_slug"]:
        if isinstance(kwargs, dict) and kwargs.get(key):
            payload[key] = str(kwargs[key])
    return payload


def _safe_extra(extra):
    return {str(k): str(v)[:200] for k, v in (extra or {}).items() if k in {"queue", "routing_key", "exchange"}}
