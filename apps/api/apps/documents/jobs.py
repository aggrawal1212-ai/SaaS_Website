"""Media job queue helpers.

This module provides a database-backed async contract that works locally without
Celery and can dispatch to Celery when a worker is configured. It deliberately
keeps all job results in the database so admin screens and management commands
can inspect and retry failed media work.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .derivatives import generate_asset_derivatives, queue_asset_derivatives
from .maintenance import repair_asset_metadata
from .models import DocumentLifecycleEvent, FileAsset, MediaJob
from .services import create_lifecycle_event, physical_delete_archived_asset_file

DEFAULT_MEDIA_JOB_BATCH_SIZE = 25


def media_job_policy_payload() -> dict[str, Any]:
    return {
        "enabled": bool(getattr(settings, "MEDIA_JOBS_ENABLED", True)),
        "dispatch_mode": media_job_dispatch_mode(),
        "celery_configured": _celery_configured(),
        "default_batch_size": int(getattr(settings, "MEDIA_JOB_BATCH_SIZE", DEFAULT_MEDIA_JOB_BATCH_SIZE)),
        "max_attempts": int(getattr(settings, "MEDIA_JOB_MAX_ATTEMPTS", 3)),
        "supported_job_types": [choice for choice, _label in MediaJob.JobType.choices],
        "description": "Database-backed media job queue; local command runner now, Celery-ready for production workers.",
    }


def media_job_dispatch_mode() -> str:
    mode = str(getattr(settings, "MEDIA_JOBS_DISPATCH_MODE", "local") or "local").lower()
    return mode if mode in {"local", "celery"} else "local"


def _celery_configured() -> bool:
    try:
        import celery  # noqa: F401
    except Exception:
        return False
    return bool(getattr(settings, "CELERY_BROKER_URL", ""))


def media_jobs_queryset(*, tenant=None, asset: FileAsset | None = None):
    queryset = MediaJob.objects.select_related("tenant", "asset", "created_by").all()
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    if asset is not None:
        queryset = queryset.filter(asset=asset)
    return queryset


def media_job_summary(*, tenant=None) -> dict[str, Any]:
    queryset = media_jobs_queryset(tenant=tenant)
    counts = {choice: 0 for choice, _label in MediaJob.Status.choices}
    type_counts = {choice: 0 for choice, _label in MediaJob.JobType.choices}
    counts.update(Counter(queryset.values_list("status", flat=True)))
    type_counts.update(Counter(queryset.values_list("job_type", flat=True)))
    return {
        "tenant": getattr(tenant, "slug", None),
        "generated_at": timezone.now().isoformat(),
        "total": queryset.count(),
        "status_counts": counts,
        "job_type_counts": type_counts,
        "retryable_failed": queryset.filter(status=MediaJob.Status.FAILED, attempts__lt=models_max_attempts_expression()).count(),
        "policy": media_job_policy_payload(),
    }


def models_max_attempts_expression():
    # Isolated helper keeps django.db.models import lazy and avoids import cycles
    # when the module is imported by migrations/tests before app setup completes.
    from django.db.models import F

    return F("max_attempts")


def serialize_media_job(job: MediaJob) -> dict[str, Any]:
    asset = job.asset
    return {
        "id": str(job.id),
        "tenant": getattr(job.tenant, "slug", None),
        "asset_id": str(job.asset_id) if job.asset_id else None,
        "asset_filename": asset.original_filename if asset else None,
        "job_type": job.job_type,
        "status": job.status,
        "priority": job.priority,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "scheduled_at": job.scheduled_at.isoformat() if job.scheduled_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "created_by_email": getattr(job.created_by, "email", None),
        "last_error": job.last_error,
        "payload": job.payload or {},
        "result": job.result or {},
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
        "can_retry": job.status == MediaJob.Status.FAILED and job.attempts < job.max_attempts,
    }


def enqueue_media_job(
    *,
    job_type: str,
    asset: FileAsset | None = None,
    tenant=None,
    actor=None,
    payload: dict[str, Any] | None = None,
    priority: int = 50,
    dispatch: bool = True,
) -> MediaJob:
    if job_type not in {choice for choice, _label in MediaJob.JobType.choices}:
        raise ValueError("Unsupported media job type.")
    resolved_tenant = tenant if tenant is not None else getattr(asset, "tenant", None)
    job = MediaJob.objects.create(
        tenant=resolved_tenant,
        asset=asset,
        job_type=job_type,
        priority=max(0, min(int(priority), 100)),
        max_attempts=int(getattr(settings, "MEDIA_JOB_MAX_ATTEMPTS", 3)),
        scheduled_at=timezone.now(),
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
        payload=payload or {},
    )
    if asset is not None:
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.MEDIA_JOB_QUEUED,
            actor=actor,
            after={"job_id": str(job.id), "job_type": job.job_type, "payload": job.payload},
            note=f"Media job queued: {job.job_type}",
        )
    if dispatch:
        dispatch_media_job(job)
    return job


def dispatch_media_job(job: MediaJob) -> dict[str, Any]:
    mode = media_job_dispatch_mode()
    if mode != "celery":
        return {"dispatched": False, "mode": mode, "reason": "local_command_runner"}
    if not _celery_configured():
        return {"dispatched": False, "mode": mode, "reason": "celery_not_configured"}
    try:
        from .celery_tasks import run_media_job_task

        run_media_job_task.delay(str(job.id))
    except Exception as exc:  # pragma: no cover - requires optional Celery/runtime broker
        return {"dispatched": False, "mode": mode, "reason": "dispatch_failed", "error": str(exc)[:160]}
    return {"dispatched": True, "mode": mode}


def retry_media_job(job: MediaJob, *, actor=None, dispatch: bool = True) -> MediaJob:
    if job.status not in {MediaJob.Status.FAILED, MediaJob.Status.CANCELLED}:
        raise ValueError("Only failed or cancelled media jobs can be retried.")
    if job.attempts >= job.max_attempts:
        raise ValueError("This media job has reached the maximum retry count.")
    job.status = MediaJob.Status.QUEUED
    job.last_error = ""
    job.scheduled_at = timezone.now()
    job.started_at = None
    job.finished_at = None
    job.save(update_fields=["status", "last_error", "scheduled_at", "started_at", "finished_at", "updated_at"])
    if job.asset_id:
        create_lifecycle_event(
            job.asset,
            DocumentLifecycleEvent.EventType.MEDIA_JOB_RETRIED,
            actor=actor,
            after={"job_id": str(job.id), "attempts": job.attempts, "max_attempts": job.max_attempts},
            note="Failed media job queued for retry.",
        )
    if dispatch:
        dispatch_media_job(job)
    return job


def run_media_job(job: MediaJob, *, actor=None) -> MediaJob:
    if job.status not in {MediaJob.Status.QUEUED, MediaJob.Status.FAILED}:
        return job
    if job.attempts >= job.max_attempts:
        job.status = MediaJob.Status.FAILED
        job.last_error = job.last_error or "Maximum attempts reached."
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "last_error", "finished_at", "updated_at"])
        return job

    with transaction.atomic():
        locked = MediaJob.objects.select_for_update().select_related("asset", "tenant").get(pk=job.pk)
        if locked.status not in {MediaJob.Status.QUEUED, MediaJob.Status.FAILED}:
            return locked
        locked.status = MediaJob.Status.RUNNING
        locked.attempts = locked.attempts + 1
        locked.started_at = timezone.now()
        locked.last_error = ""
        locked.save(update_fields=["status", "attempts", "started_at", "last_error", "updated_at"])
        job = locked

    if job.asset_id:
        create_lifecycle_event(
            job.asset,
            DocumentLifecycleEvent.EventType.MEDIA_JOB_STARTED,
            actor=actor or job.created_by,
            after={"job_id": str(job.id), "attempts": job.attempts},
            note=f"Media job started: {job.job_type}",
        )

    try:
        result = execute_media_job(job, actor=actor or job.created_by)
    except Exception as exc:  # pragma: no cover - defensive job boundary
        job.status = MediaJob.Status.FAILED
        job.last_error = str(exc)[:2000]
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "last_error", "finished_at", "updated_at"])
        if job.asset_id:
            create_lifecycle_event(
                job.asset,
                DocumentLifecycleEvent.EventType.MEDIA_JOB_FAILED,
                actor=actor or job.created_by,
                after={"job_id": str(job.id), "attempts": job.attempts, "error": job.last_error},
                note=f"Media job failed: {job.job_type}",
            )
        return job

    success = bool(result.get("success", True))
    job.status = MediaJob.Status.SUCCEEDED if success else MediaJob.Status.FAILED
    job.result = result
    job.last_error = "" if success else str(result.get("error") or result.get("reason") or "Job failed.")[:2000]
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "result", "last_error", "finished_at", "updated_at"])
    if job.asset_id:
        create_lifecycle_event(
            job.asset,
            DocumentLifecycleEvent.EventType.MEDIA_JOB_COMPLETED if success else DocumentLifecycleEvent.EventType.MEDIA_JOB_FAILED,
            actor=actor or job.created_by,
            after={"job_id": str(job.id), "result": result},
            note=f"Media job {'completed' if success else 'failed'}: {job.job_type}",
        )
    return job


def execute_media_job(job: MediaJob, *, actor=None) -> dict[str, Any]:
    payload = job.payload or {}
    asset = job.asset
    if job.job_type == MediaJob.JobType.DERIVATIVE_QUEUE:
        if asset is None:
            return {"success": False, "error": "asset_missing"}
        result = queue_asset_derivatives(asset, actor=actor, force=bool(payload.get("force")))
        return {"success": bool(result.get("queued") or result.get("reason") in {"no_variants_planned", "not_image"}), **result}
    if job.job_type == MediaJob.JobType.DERIVATIVE_GENERATE:
        if asset is None:
            return {"success": False, "error": "asset_missing"}
        if payload.get("queue_first"):
            queue_asset_derivatives(asset, actor=actor, force=bool(payload.get("force")))
            asset.refresh_from_db(fields=["metadata", "updated_at"])
        result = generate_asset_derivatives(asset, actor=actor, force=bool(payload.get("force")))
        return {"success": bool(result.get("generated")), **result}
    if job.job_type == MediaJob.JobType.METADATA_REPAIR:
        if asset is None:
            return {"success": False, "error": "asset_missing"}
        result = repair_asset_metadata(asset, actor=actor, save=True)
        return {"success": True, **result}
    if job.job_type == MediaJob.JobType.ARCHIVE_PURGE:
        if asset is None:
            return {"success": False, "error": "asset_missing"}
        result = physical_delete_archived_asset_file(asset, actor=actor)
        return {"success": bool(result.get("purged") or result.get("reason") == "already_deleted"), **result}
    return {"success": False, "error": "unsupported_job_type"}


def process_queued_media_jobs(*, tenant=None, limit: int | None = None, actor=None) -> dict[str, Any]:
    limit = int(limit or getattr(settings, "MEDIA_JOB_BATCH_SIZE", DEFAULT_MEDIA_JOB_BATCH_SIZE))
    queryset = media_jobs_queryset(tenant=tenant).filter(status=MediaJob.Status.QUEUED).order_by("priority", "created_at")[:limit]
    processed = 0
    succeeded = 0
    failed = 0
    job_ids: list[str] = []
    for job in list(queryset):
        processed += 1
        job = run_media_job(job, actor=actor)
        job_ids.append(str(job.id))
        if job.status == MediaJob.Status.SUCCEEDED:
            succeeded += 1
        elif job.status == MediaJob.Status.FAILED:
            failed += 1
    return {"processed": processed, "succeeded": succeeded, "failed": failed, "job_ids": job_ids}
