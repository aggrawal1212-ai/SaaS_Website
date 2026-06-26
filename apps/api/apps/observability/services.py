from __future__ import annotations

import hashlib
import logging
import traceback
from collections import Counter
from datetime import timedelta
from typing import Any, Iterable
from uuid import UUID

from django.conf import settings
from django.db import DatabaseError
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.tenants.middleware import get_current_tenant

from .models import AlertEvent, BackgroundJobMetric, ErrorEvent, PublicAnalyticsEvent, RequestMetric, SupportAccessGrant, SupportNote

logger = logging.getLogger("hei_saas.observability")
request_logger = logging.getLogger("hei_saas.request")


def record_request_metric(request, response, duration_ms: float) -> None:
    """Persist one API request metric and emit a structured log record.

    The function must never break a user request. All database write errors are
    swallowed after being sent to the observability logger.
    """

    if not _should_record_request(request):
        return

    status_code = int(getattr(response, "status_code", 0) or 0)
    payload = {
        "tenant": get_current_tenant(request),
        "actor_user": _authenticated_user(request),
        "request_id": _request_id(request),
        "method": request.method.upper(),
        "path": _safe_path(request),
        "host": _safe_host(request),
        "status_code": status_code,
        "duration_ms": round(float(duration_ms), 3),
        "is_error": status_code >= 500,
        "ip_address": _client_ip(request),
        "user_agent": _user_agent(request),
    }
    try:
        RequestMetric.objects.create(**payload)
    except Exception as exc:  # pragma: no cover - defensive; observability cannot break requests
        logger.debug("request metric write failed: %s", exc)

    request_logger.info(
        "api_request",
        extra={
            "request_id": payload["request_id"],
            "tenant_slug": getattr(payload["tenant"], "slug", ""),
            "method": payload["method"],
            "path": payload["path"],
            "status_code": status_code,
            "duration_ms": payload["duration_ms"],
        },
    )


def record_exception(
    exc: BaseException,
    *,
    request=None,
    source: str = ErrorEvent.Source.API,
    status_code: int = 500,
    context: dict[str, Any] | None = None,
) -> ErrorEvent | None:
    tb_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    tb_hash = _hash_text(tb_text) if tb_text else ""
    exception_class = exc.__class__.__name__
    path = _safe_path(request) if request is not None else ""
    fingerprint = _hash_text("|".join([source, exception_class, path, tb_hash]))
    severity = ErrorEvent.Severity.CRITICAL if int(status_code or 500) >= 500 else ErrorEvent.Severity.ERROR
    now = timezone.now()
    payload = {
        "tenant": get_current_tenant(request) if request is not None else _tenant_from_context(context or {}),
        "actor_user": _authenticated_user(request) if request is not None else None,
        "source": source,
        "severity": severity,
        "status": ErrorEvent.Status.OPEN,
        "request_id": _request_id(request) if request is not None else str((context or {}).get("request_id", ""))[:64],
        "method": request.method.upper() if request is not None else "",
        "path": path,
        "status_code": int(status_code or 500),
        "exception_class": exception_class[:160],
        "message": _truncate(str(exc), 2000),
        "fingerprint": fingerprint,
        "traceback_hash": tb_hash,
        "context": _json_safe(context or {}),
        "first_seen_at": now,
        "last_seen_at": now,
    }
    try:
        event = _upsert_open_error_event(payload)
    except Exception as db_exc:  # pragma: no cover - defensive; observability cannot break error handling
        logger.debug("error event write failed: %s", db_exc)
        event = None

    logger.exception(
        "application_error",
        extra={
            "request_id": payload["request_id"],
            "tenant_slug": getattr(payload["tenant"], "slug", ""),
            "source": source,
            "severity": severity,
            "exception_class": exception_class,
            "path": path,
            "fingerprint": fingerprint,
        },
    )
    return event


def record_background_job_metric(
    *,
    task_name: str,
    task_id: str = "",
    status: str = BackgroundJobMetric.Status.UNKNOWN,
    duration_ms: float | None = None,
    tenant=None,
    queue: str = "",
    started_at=None,
    finished_at=None,
    error: BaseException | None = None,
    context: dict[str, Any] | None = None,
) -> BackgroundJobMetric | None:
    payload = {
        "tenant": tenant or _tenant_from_context(context or {}),
        "task_id": _truncate(task_id, 160),
        "task_name": _truncate(task_name, 255),
        "queue": _truncate(queue, 120),
        "status": status,
        "duration_ms": round(float(duration_ms), 3) if duration_ms is not None else None,
        "started_at": started_at,
        "finished_at": finished_at,
        "error_class": _truncate(error.__class__.__name__, 160) if error else "",
        "error_message": _truncate(str(error), 2000) if error else "",
        "context": _json_safe(context or {}),
    }
    try:
        return BackgroundJobMetric.objects.create(**payload)
    except Exception as exc:  # pragma: no cover
        logger.debug("background job metric write failed: %s", exc)
        return None


def tenant_health_report(tenant) -> dict[str, Any]:
    now = timezone.now()
    checks = {
        "api_latency": api_latency_payload(tenant),
        "errors": error_tracking_payload(tenant),
        "background_jobs": background_job_payload(tenant),
        "storage": storage_usage_payload(tenant),
        "public_analytics": public_analytics_health_payload(tenant),
        "alerts": alert_payload(tenant),
        "audit": audit_activity_payload(tenant),
    }
    status = _overall_status(checks.values())
    score = _health_score(checks.values())
    return {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name, "status": tenant.status},
        "status": status,
        "score": score,
        "checks": checks,
        "blockers": _issue_rows(checks.values(), severity="critical"),
        "warnings": _issue_rows(checks.values(), severity="warning"),
        "generated_at": now.isoformat(),
    }


def platform_tenant_health_overview(*, limit: int = 50) -> dict[str, Any]:
    from apps.tenants.models import Tenant

    tenants = Tenant.objects.filter(status=Tenant.Status.ACTIVE).order_by("name")[:limit]
    rows = [tenant_health_report(tenant) for tenant in tenants]
    status_counts = Counter(row["status"] for row in rows)
    return {
        "summary": {
            "tenant_count": len(rows),
            "ready": status_counts.get("ready", 0),
            "warning": status_counts.get("warning", 0),
            "blocked": status_counts.get("blocked", 0),
        },
        "tenants": rows,
        "generated_at": timezone.now().isoformat(),
    }


def api_latency_payload(tenant, *, since=None) -> dict[str, Any]:
    since = since or timezone.now() - timedelta(hours=_setting_int("OBSERVABILITY_API_WINDOW_HOURS", 24))
    queryset = RequestMetric.objects.filter(tenant=tenant, created_at__gte=since)
    total = queryset.count()
    durations = list(queryset.values_list("duration_ms", flat=True))
    error_count = queryset.filter(is_error=True).count()
    slow_ms = _setting_int("OBSERVABILITY_SLOW_REQUEST_MS", 1000)
    p95 = _percentile(durations, 95)
    avg = round(sum(durations) / len(durations), 2) if durations else 0
    error_rate = round((error_count / total) * 100, 2) if total else 0
    by_status = [
        {"status_code": row["status_code"], "count": row["count"]}
        for row in queryset.values("status_code").annotate(count=Count("id")).order_by("status_code")
    ]
    slowest = [
        {
            "path": row.path,
            "method": row.method,
            "status_code": row.status_code,
            "duration_ms": round(row.duration_ms, 2),
            "created_at": row.created_at.isoformat(),
        }
        for row in queryset.order_by("-duration_ms")[:5]
    ]
    issues = []
    if total and error_rate >= _setting_float("OBSERVABILITY_ERROR_RATE_BLOCK_PERCENT", 10.0):
        issues.append(_issue("critical", "api_error_rate", f"API error rate is {error_rate}% in the current window."))
    elif total and error_rate >= _setting_float("OBSERVABILITY_ERROR_RATE_WARN_PERCENT", 2.0):
        issues.append(_issue("warning", "api_error_rate", f"API error rate is {error_rate}% in the current window."))
    if p95 >= slow_ms:
        issues.append(_issue("warning", "api_latency_p95", f"API p95 latency is {p95} ms; threshold is {slow_ms} ms."))
    return {
        "key": "api_latency",
        "label": "API latency",
        "status": _status_from_issues(issues),
        "window_hours": _setting_int("OBSERVABILITY_API_WINDOW_HOURS", 24),
        "total_requests": total,
        "error_count": error_count,
        "error_rate_percent": error_rate,
        "average_ms": avg,
        "p95_ms": p95,
        "slow_request_threshold_ms": slow_ms,
        "by_status": by_status,
        "slowest_requests": slowest,
        "issues": issues,
    }


def error_tracking_payload(tenant, *, since=None) -> dict[str, Any]:
    since = since or timezone.now() - timedelta(days=_setting_int("OBSERVABILITY_ERROR_WINDOW_DAYS", 7))
    queryset = ErrorEvent.objects.filter(tenant=tenant, last_seen_at__gte=since)
    open_errors = queryset.filter(status=ErrorEvent.Status.OPEN)
    critical = open_errors.filter(severity=ErrorEvent.Severity.CRITICAL).count()
    error = open_errors.filter(severity=ErrorEvent.Severity.ERROR).count()
    issues = []
    if critical:
        issues.append(_issue("critical", "open_critical_errors", f"{critical} open critical error event(s) need review."))
    elif error:
        issues.append(_issue("warning", "open_errors", f"{error} open error event(s) need review."))
    by_class = [
        {"exception_class": row["exception_class"], "count": row["count"]}
        for row in open_errors.values("exception_class").annotate(count=Count("id")).order_by("-count")[:8]
    ]
    recent = [_error_event_row(row) for row in open_errors.order_by("-last_seen_at")[:8]]
    return {
        "key": "errors",
        "label": "Error tracking",
        "status": _status_from_issues(issues),
        "window_days": _setting_int("OBSERVABILITY_ERROR_WINDOW_DAYS", 7),
        "total_events": queryset.count(),
        "open_events": open_errors.count(),
        "open_critical": critical,
        "open_error": error,
        "by_exception_class": by_class,
        "recent_events": recent,
        "issues": issues,
    }


def background_job_payload(tenant, *, since=None) -> dict[str, Any]:
    since = since or timezone.now() - timedelta(hours=_setting_int("OBSERVABILITY_JOB_WINDOW_HOURS", 24))
    metrics = BackgroundJobMetric.objects.filter(Q(tenant=tenant) | Q(tenant__isnull=True), created_at__gte=since)
    failed_metrics = metrics.filter(status=BackgroundJobMetric.Status.FAILED).count()

    media_jobs_payload = _media_job_counts(tenant, since)
    failed_media_jobs = media_jobs_payload["failed"]
    queued_media_jobs = media_jobs_payload["queued"]
    issues = []
    if failed_metrics or failed_media_jobs:
        issues.append(_issue("warning", "failed_background_jobs", f"{failed_metrics + failed_media_jobs} failed background job(s) are visible."))
    stuck_hours = _setting_int("OBSERVABILITY_STUCK_JOB_HOURS", 2)
    if queued_media_jobs:
        issues.append(_issue("warning", "queued_media_jobs", f"{queued_media_jobs} media job(s) are queued; review if older than {stuck_hours} hours."))
    by_status = [
        {"status": row["status"], "count": row["count"]}
        for row in metrics.values("status").annotate(count=Count("id")).order_by("status")
    ]
    recent_failures = [
        {
            "id": str(row.id),
            "task_name": row.task_name,
            "task_id": row.task_id,
            "error_class": row.error_class,
            "error_message": row.error_message,
            "created_at": row.created_at.isoformat(),
        }
        for row in metrics.filter(status=BackgroundJobMetric.Status.FAILED).order_by("-created_at")[:5]
    ]
    return {
        "key": "background_jobs",
        "label": "Background jobs",
        "status": _status_from_issues(issues),
        "window_hours": _setting_int("OBSERVABILITY_JOB_WINDOW_HOURS", 24),
        "observed_job_metrics": metrics.count(),
        "by_status": by_status,
        "media_jobs": media_jobs_payload,
        "recent_failures": recent_failures,
        "issues": issues,
    }


def storage_usage_payload(tenant) -> dict[str, Any]:
    from apps.documents.models import FileAsset, TenantMediaQuota

    queryset = FileAsset.objects.filter(tenant=tenant, physical_deleted_at__isnull=True)
    total_bytes = queryset.aggregate(total=Sum("size_bytes"))["total"] or 0
    public_bytes = queryset.filter(visibility=FileAsset.Visibility.PUBLIC).aggregate(total=Sum("size_bytes"))["total"] or 0
    private_bytes = queryset.exclude(visibility=FileAsset.Visibility.PUBLIC).aggregate(total=Sum("size_bytes"))["total"] or 0
    file_count = queryset.count()
    quota = TenantMediaQuota.objects.filter(tenant=tenant).first()
    max_bytes = quota.max_storage_bytes if quota and quota.max_storage_bytes else _setting_int("MEDIA_TENANT_STORAGE_QUOTA_BYTES", 0)
    warning_threshold = quota.warning_threshold_percent if quota else _setting_int("MEDIA_QUOTA_WARNING_THRESHOLD_PERCENT", 80)
    usage_percent = round((total_bytes / max_bytes) * 100, 2) if max_bytes else 0
    issues = []
    if max_bytes and usage_percent >= 100:
        issues.append(_issue("critical", "storage_quota_exceeded", f"Storage usage is {usage_percent}% of configured quota."))
    elif max_bytes and usage_percent >= warning_threshold:
        issues.append(_issue("warning", "storage_quota_warning", f"Storage usage is {usage_percent}% of configured quota."))
    return {
        "key": "storage",
        "label": "Storage usage",
        "status": _status_from_issues(issues),
        "total_bytes": int(total_bytes),
        "public_bytes": int(public_bytes),
        "private_bytes": int(private_bytes),
        "file_count": file_count,
        "quota_bytes": int(max_bytes),
        "usage_percent": usage_percent,
        "warning_threshold_percent": warning_threshold,
        "issues": issues,
    }


def alert_payload(tenant) -> dict[str, Any]:
    queryset = AlertEvent.objects.filter(tenant=tenant).exclude(status=AlertEvent.Status.RESOLVED)
    critical = queryset.filter(severity=AlertEvent.Severity.CRITICAL).count()
    high = queryset.filter(severity=AlertEvent.Severity.HIGH).count()
    warning = queryset.filter(severity=AlertEvent.Severity.WARNING).count()
    issues = []
    if critical:
        issues.append(_issue("critical", "critical_alerts", f"{critical} critical alert(s) are open."))
    elif high or warning:
        issues.append(_issue("warning", "open_alerts", f"{high + warning} high/warning alert(s) are open."))
    recent = [
        {
            "id": str(row.id),
            "alert_type": row.alert_type,
            "severity": row.severity,
            "status": row.status,
            "title": row.title,
            "triggered_at": row.triggered_at.isoformat(),
        }
        for row in queryset.order_by("-triggered_at")[:8]
    ]
    return {
        "key": "alerts",
        "label": "Alerts",
        "status": _status_from_issues(issues),
        "open_total": queryset.count(),
        "open_critical": critical,
        "open_high": high,
        "open_warning": warning,
        "recent_alerts": recent,
        "issues": issues,
    }


def audit_activity_payload(tenant) -> dict[str, Any]:
    from apps.audit.models import AuditLog
    from apps.audit.services import audit_risk_for_action

    since = timezone.now() - timedelta(days=7)
    queryset = AuditLog.objects.filter(tenant=tenant, created_at__gte=since)
    critical_recent = 0
    for action in queryset.values_list("action", flat=True):
        if audit_risk_for_action(action) == "critical":
            critical_recent += 1
    return {
        "key": "audit",
        "label": "Audit activity",
        "status": "ready",
        "window_days": 7,
        "total_logs": queryset.count(),
        "critical_activity": critical_recent,
        "issues": [],
    }


def recent_error_events_payload(tenant, *, limit: int = 25, status: str = "open") -> dict[str, Any]:
    queryset = ErrorEvent.objects.filter(tenant=tenant).select_related("tenant", "actor_user")
    if status:
        queryset = queryset.filter(status=status)
    rows = [_error_event_row(row, include_context=True) for row in queryset.order_by("-last_seen_at")[:limit]]
    return {"count": queryset.count(), "results": rows}


def alerts_payload(tenant, *, limit: int = 25, status: str = "open") -> dict[str, Any]:
    queryset = AlertEvent.objects.filter(tenant=tenant)
    if status:
        queryset = queryset.filter(status=status)
    rows = [_alert_event_row(row, include_context=True) for row in queryset.order_by("-triggered_at")[:limit]]
    return {"count": queryset.count(), "results": rows}


def update_error_event_status(*, tenant, event_id, actor, status: str, note: str = "", request=None) -> ErrorEvent:
    event = ErrorEvent.objects.filter(id=event_id, tenant=tenant).select_related("tenant", "actor_user", "resolved_by").first()
    if event is None:
        raise ValueError("Error event was not found.")

    next_status = _choice_value(status, ErrorEvent.Status, event.status)
    before = _error_event_row(event, include_context=True)
    now = timezone.now()
    if next_status in {ErrorEvent.Status.RESOLVED, ErrorEvent.Status.IGNORED}:
        event.resolved_at = now
        event.resolved_by = actor if getattr(actor, "is_authenticated", False) else event.resolved_by
    elif next_status == ErrorEvent.Status.OPEN:
        event.resolved_at = None
        event.resolved_by = None

    event.status = next_status
    event.context = _append_lifecycle_note(
        event.context,
        action=f"error.{next_status}",
        actor=actor,
        note=note,
        at=now,
    )
    event.save(update_fields=["status", "resolved_at", "resolved_by", "context", "updated_at"])
    after = _error_event_row(event, include_context=True)
    _audit_observability_action(f"observability.error.{next_status}", tenant=tenant, actor=actor, obj=event, before=before, after=after, request=request)
    return event


def update_alert_event_status(*, tenant, alert_id, actor, status: str, note: str = "", request=None) -> AlertEvent:
    alert = AlertEvent.objects.filter(id=alert_id, tenant=tenant).select_related("tenant", "acknowledged_by", "resolved_by").first()
    if alert is None:
        raise ValueError("Alert event was not found.")

    next_status = _choice_value(status, AlertEvent.Status, alert.status)
    before = _alert_event_row(alert, include_context=True)
    now = timezone.now()
    if next_status == AlertEvent.Status.ACKNOWLEDGED:
        alert.acknowledged_at = alert.acknowledged_at or now
        alert.acknowledged_by = actor if getattr(actor, "is_authenticated", False) else alert.acknowledged_by
    elif next_status == AlertEvent.Status.RESOLVED:
        alert.resolved_at = alert.resolved_at or now
        alert.resolved_by = actor if getattr(actor, "is_authenticated", False) else alert.resolved_by
        if alert.acknowledged_at is None:
            alert.acknowledged_at = now
            alert.acknowledged_by = actor if getattr(actor, "is_authenticated", False) else alert.acknowledged_by
    elif next_status == AlertEvent.Status.OPEN:
        alert.acknowledged_at = None
        alert.acknowledged_by = None
        alert.resolved_at = None
        alert.resolved_by = None

    alert.status = next_status
    alert.context = _append_lifecycle_note(
        alert.context,
        action=f"alert.{next_status}",
        actor=actor,
        note=note,
        at=now,
    )
    alert.save(update_fields=["status", "acknowledged_at", "acknowledged_by", "resolved_at", "resolved_by", "context", "updated_at"])
    after = _alert_event_row(alert, include_context=True)
    _audit_observability_action(f"observability.alert.{next_status}", tenant=tenant, actor=actor, obj=alert, before=before, after=after, request=request)
    return alert


def evaluate_health_alerts_for_tenant(*, tenant, actor=None, request=None) -> dict[str, Any]:
    """Materialise tenant-health issues into actionable alert events.

    This keeps the health report as the source of truth while creating a durable
    alert lifecycle surface. Alerts created by this evaluator are auto-resolved
    when the underlying health issue disappears. Manually-created alerts are not
    touched.
    """

    checks = [
        api_latency_payload(tenant),
        error_tracking_payload(tenant),
        background_job_payload(tenant),
        storage_usage_payload(tenant),
        public_analytics_health_payload(tenant),
        audit_activity_payload(tenant),
    ]
    active_keys: set[str] = set()
    created = 0
    updated = 0
    unchanged = 0
    rows: list[dict[str, Any]] = []

    for check in checks:
        check_key = check.get("key") or "health"
        check_label = check.get("label") or check_key.replace("_", " ").title()
        for issue in check.get("issues", []) or []:
            issue_code = issue.get("code") or "issue"
            object_key = f"{check_key}:{issue_code}"
            active_keys.add(object_key)
            severity = _alert_severity_from_issue(issue.get("severity"))
            alert_type = f"health.{issue_code}"[:100]
            title = _truncate(f"{check_label}: {issue_code.replace('_', ' ')}", 255)
            message = issue.get("message") or title
            context = {
                "check": check_key,
                "issue": issue,
                "source": "health_evaluator",
                "evaluated_at": timezone.now().isoformat(),
            }
            alert = AlertEvent.objects.filter(
                tenant=tenant,
                source="p9_health_rule",
                object_key=object_key,
            ).exclude(status=AlertEvent.Status.RESOLVED).order_by("-triggered_at").first()
            if alert is None:
                alert = AlertEvent.objects.create(
                    tenant=tenant,
                    alert_type=alert_type,
                    severity=severity,
                    status=AlertEvent.Status.OPEN,
                    source="p9_health_rule",
                    object_key=object_key,
                    title=title,
                    message=message,
                    context=context,
                )
                created += 1
                _audit_observability_action("observability.alert.created", tenant=tenant, actor=actor, obj=alert, after=_alert_event_row(alert, include_context=True), request=request)
            else:
                changed = False
                for field, value in {"severity": severity, "alert_type": alert_type, "title": title, "message": message}.items():
                    if getattr(alert, field) != value:
                        setattr(alert, field, value)
                        changed = True
                if changed:
                    alert.context = _json_safe({**(alert.context or {}), **context})
                    alert.save(update_fields=["severity", "alert_type", "title", "message", "context", "updated_at"])
                    updated += 1
                else:
                    unchanged += 1
            rows.append(_alert_event_row(alert, include_context=True))

    resolved_rows = []
    stale_alerts = AlertEvent.objects.filter(tenant=tenant, source="p9_health_rule").exclude(status=AlertEvent.Status.RESOLVED)
    if active_keys:
        stale_alerts = stale_alerts.exclude(object_key__in=active_keys)
    for alert in stale_alerts:
        before = _alert_event_row(alert, include_context=True)
        alert.status = AlertEvent.Status.RESOLVED
        alert.resolved_at = timezone.now()
        alert.resolved_by = actor if getattr(actor, "is_authenticated", False) else alert.resolved_by
        alert.context = _append_lifecycle_note(alert.context, action="alert.auto_resolved", actor=actor, note="Underlying health issue is no longer active.", at=alert.resolved_at)
        alert.save(update_fields=["status", "resolved_at", "resolved_by", "context", "updated_at"])
        after = _alert_event_row(alert, include_context=True)
        resolved_rows.append(after)
        _audit_observability_action("observability.alert.auto_resolved", tenant=tenant, actor=actor, obj=alert, before=before, after=after, request=request)

    return {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name},
        "summary": {"created": created, "updated": updated, "unchanged": unchanged, "auto_resolved": len(resolved_rows)},
        "active_alerts": rows,
        "auto_resolved_alerts": resolved_rows,
        "generated_at": timezone.now().isoformat(),
    }



def record_public_analytics_event(
    *,
    tenant,
    event_type: str,
    request=None,
    path: str = "",
    canonical_url: str = "",
    source_type: str = "",
    source_id=None,
    source_slug: str = "",
    title: str = "",
    search_query: str = "",
    search_source_type: str = "",
    result_count: int = 0,
    metadata: dict[str, Any] | None = None,
) -> PublicAnalyticsEvent | None:
    """Persist one public analytics event without storing raw visitor IP data."""

    if tenant is None or not getattr(settings, "PUBLIC_ANALYTICS_ENABLED", True):
        return None

    cleaned_type = str(event_type or "").strip()
    valid_types = {choice[0] for choice in PublicAnalyticsEvent.EventType.choices}
    if cleaned_type not in valid_types:
        cleaned_type = PublicAnalyticsEvent.EventType.CUSTOM

    payload = {
        "tenant": tenant,
        "event_type": cleaned_type,
        "request_id": _request_id(request) if request is not None else "",
        "session_key": _analytics_session_key(request),
        "path": _truncate(path or _safe_path(request), 512),
        "host": _safe_host(request) if request is not None else "",
        "canonical_url": _truncate(canonical_url, 1024),
        "referrer": _truncate(_referrer(request), 1024),
        "user_agent": _user_agent(request),
        "ip_hash": _analytics_ip_hash(request),
        "source_type": _truncate(source_type, 64),
        "source_id": _coerce_uuid(source_id),
        "source_slug": _truncate(source_slug, 160),
        "title": _truncate(title, 255),
        "search_query": _truncate(_normalize_query(search_query), 160),
        "search_source_type": _truncate(search_source_type, 64),
        "result_count": _positive_int(result_count),
        "metadata": _json_safe(metadata or {}),
    }
    try:
        return PublicAnalyticsEvent.objects.create(**payload)
    except Exception as exc:  # pragma: no cover - analytics cannot break public traffic
        logger.debug("public analytics event write failed: %s", exc)
        return None


def public_analytics_overview(tenant, *, days: int | None = None) -> dict[str, Any]:
    days = _safe_window_days(days, default=_setting_int("PUBLIC_ANALYTICS_DEFAULT_DAYS", 30), maximum=365)
    since = timezone.now() - timedelta(days=days)
    events = PublicAnalyticsEvent.objects.filter(tenant=tenant, occurred_at__gte=since)
    page_views = events.filter(event_type__in=[
        PublicAnalyticsEvent.EventType.PAGE_VIEW,
        PublicAnalyticsEvent.EventType.NOTICE_VIEW,
        PublicAnalyticsEvent.EventType.DOCUMENT_VIEW,
        PublicAnalyticsEvent.EventType.DISCLOSURE_VIEW,
        PublicAnalyticsEvent.EventType.GALLERY_VIEW,
        PublicAnalyticsEvent.EventType.CONTACT_VIEW,
    ])
    downloads = events.filter(event_type=PublicAnalyticsEvent.EventType.DOCUMENT_DOWNLOAD)
    searches = events.filter(event_type=PublicAnalyticsEvent.EventType.SEARCH)

    by_day: dict[str, Counter[str]] = {}
    for event in events.only("event_type", "occurred_at"):
        day = event.occurred_at.date().isoformat()
        by_day.setdefault(day, Counter())[event.event_type] += 1

    search_terms = _search_term_rows(searches)
    no_result_searches = _search_term_rows(searches.filter(result_count=0))

    return {
        "tenant": {"slug": tenant.slug, "name": tenant.name},
        "period": {"days": days, "since": since.isoformat()},
        "summary": {
            "total_events": events.count(),
            "page_views": page_views.count(),
            "document_downloads": downloads.count(),
            "searches": searches.count(),
            "no_result_searches": searches.filter(result_count=0).count(),
            "unique_visitor_hashes": events.exclude(ip_hash="").values("ip_hash").distinct().count(),
        },
        "by_day": [
            {
                "date": day,
                "page_views": counts.get(PublicAnalyticsEvent.EventType.PAGE_VIEW, 0)
                + counts.get(PublicAnalyticsEvent.EventType.NOTICE_VIEW, 0)
                + counts.get(PublicAnalyticsEvent.EventType.DOCUMENT_VIEW, 0)
                + counts.get(PublicAnalyticsEvent.EventType.DISCLOSURE_VIEW, 0)
                + counts.get(PublicAnalyticsEvent.EventType.GALLERY_VIEW, 0)
                + counts.get(PublicAnalyticsEvent.EventType.CONTACT_VIEW, 0),
                "document_downloads": counts.get(PublicAnalyticsEvent.EventType.DOCUMENT_DOWNLOAD, 0),
                "searches": counts.get(PublicAnalyticsEvent.EventType.SEARCH, 0),
            }
            for day, counts in sorted(by_day.items())
        ],
        "most_visited_pages": _top_event_rows(page_views, group_fields=["path", "title", "source_type", "source_slug"], limit=10),
        "top_downloads": _top_event_rows(downloads, group_fields=["source_id", "title", "source_type"], limit=10),
        "search_terms": search_terms,
        "no_result_searches": no_result_searches,
        "content_insights": public_content_insights(tenant, page_views=page_views),
        "generated_at": timezone.now().isoformat(),
    }



def public_analytics_health_payload(tenant) -> dict[str, Any]:
    overview = public_analytics_overview(tenant, days=_setting_int("PUBLIC_ANALYTICS_HEALTH_WINDOW_DAYS", 30))
    insights = overview.get("content_insights") or {}
    issues = []
    low_content_count = len(insights.get("low_content_pages") or [])
    no_result_count = overview.get("summary", {}).get("no_result_searches", 0)
    if low_content_count:
        issues.append(_issue("warning", "low_content_public_pages", f"{low_content_count} published public page(s) have low content depth."))
    if no_result_count >= _setting_int("PUBLIC_ANALYTICS_NO_RESULT_SEARCH_WARN_COUNT", 5):
        issues.append(_issue("warning", "no_result_searches", f"{no_result_count} public searches returned no results in the current window."))
    if insights.get("stale_public_documents"):
        issues.append(_issue("warning", "stale_public_documents", f"{len(insights.get('stale_public_documents') or [])} public document(s) need lifecycle review."))
    return {
        "key": "public_analytics",
        "label": "Public analytics",
        "status": _status_from_issues(issues),
        "window_days": overview["period"]["days"],
        "summary": overview["summary"],
        "most_visited_pages": overview["most_visited_pages"][:5],
        "top_downloads": overview["top_downloads"][:5],
        "search_terms": overview["search_terms"][:5],
        "content_insights": insights,
        "issues": issues,
    }

def public_content_insights(tenant, *, page_views=None) -> dict[str, Any]:
    from apps.documents.models import FileAsset
    from apps.public_site.models import ContentStatus, Notice, PublicPage

    page_views = page_views if page_views is not None else PublicAnalyticsEvent.objects.filter(
        tenant=tenant,
        event_type__in=[PublicAnalyticsEvent.EventType.PAGE_VIEW, PublicAnalyticsEvent.EventType.NOTICE_VIEW],
    )
    views_by_slug = Counter(
        event.source_slug
        for event in page_views.filter(source_type="public_page").only("source_slug")
        if event.source_slug
    )

    low_content_threshold = _setting_int("PUBLIC_ANALYTICS_LOW_CONTENT_MIN_CHARS", 250)
    low_content_pages = []
    for page in PublicPage.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED).order_by("slug"):
        content = " ".join([page.title or "", page.summary or "", page.content_body or ""])
        text_length = len(" ".join(content.split()))
        if text_length < low_content_threshold:
            low_content_pages.append({
                "id": str(page.id),
                "slug": page.slug,
                "title": page.title,
                "content_length": text_length,
                "threshold": low_content_threshold,
                "views": views_by_slug.get(page.slug, 0),
            })

    zero_view_pages = []
    for page in PublicPage.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED).order_by("slug"):
        if views_by_slug.get(page.slug, 0) == 0:
            zero_view_pages.append({"id": str(page.id), "slug": page.slug, "title": page.title})

    stale_public_documents = [
        {
            "id": str(asset.id),
            "title": _asset_title(asset),
            "lifecycle_status": asset.lifecycle_status,
            "review_due_at": asset.review_due_at.isoformat() if asset.review_due_at else None,
            "expires_at": asset.expires_at.isoformat() if asset.expires_at else None,
        }
        for asset in FileAsset.objects.filter(
            tenant=tenant,
            visibility=FileAsset.Visibility.PUBLIC,
            lifecycle_status__in=[FileAsset.LifecycleStatus.REVIEW_DUE, FileAsset.LifecycleStatus.EXPIRED],
        ).order_by("expires_at", "review_due_at")[:20]
    ]

    unpublished_notices = Notice.objects.for_tenant(tenant).exclude(status=ContentStatus.PUBLISHED).count()
    return {
        "low_content_pages": low_content_pages[:20],
        "zero_view_pages": zero_view_pages[:20],
        "stale_public_documents": stale_public_documents,
        "unpublished_notices": unpublished_notices,
    }


def recent_public_analytics_events_payload(tenant, *, limit: int = 50, event_type: str = "") -> dict[str, Any]:
    queryset = PublicAnalyticsEvent.objects.filter(tenant=tenant).order_by("-occurred_at")
    if event_type:
        queryset = queryset.filter(event_type=event_type)
    rows = [_public_analytics_event_row(row) for row in queryset[:limit]]
    return {"count": queryset.count(), "results": rows}


def _public_analytics_event_row(row: PublicAnalyticsEvent) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "event_type": row.event_type,
        "path": row.path,
        "host": row.host,
        "canonical_url": row.canonical_url,
        "source_type": row.source_type,
        "source_id": str(row.source_id) if row.source_id else None,
        "source_slug": row.source_slug,
        "title": row.title,
        "search_query": row.search_query,
        "search_source_type": row.search_source_type,
        "result_count": row.result_count,
        "metadata": row.metadata,
        "occurred_at": row.occurred_at.isoformat(),
    }


def _top_event_rows(queryset, *, group_fields: list[str], limit: int) -> list[dict[str, Any]]:
    rows = queryset.values(*group_fields).annotate(count=Count("id")).order_by("-count", *group_fields)[:limit]
    return [{**{field: row.get(field) for field in group_fields}, "count": row["count"]} for row in rows]


def _search_term_rows(queryset) -> list[dict[str, Any]]:
    rows = (
        queryset.exclude(search_query="")
        .values("search_query", "search_source_type")
        .annotate(count=Count("id"))
        .order_by("-count", "search_query")[:10]
    )
    return [
        {"query": row["search_query"], "source_type": row.get("search_source_type") or "all", "count": row["count"]}
        for row in rows
    ]


def _analytics_session_key(request) -> str:
    if request is None:
        return ""
    raw = request.META.get("HTTP_X_ANALYTICS_SESSION", "") or request.COOKIES.get("hei_public_session", "")
    return _truncate(str(raw), 96)


def _analytics_ip_hash(request) -> str:
    ip = _client_ip(request)
    if not ip:
        return ""
    salt = str(getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", settings.SECRET_KEY))
    return _hash_text(f"{salt}:{ip}")


def _referrer(request) -> str:
    if request is None:
        return ""
    return request.META.get("HTTP_REFERER", "") or request.META.get("HTTP_REFERRER", "") or ""


def _normalize_query(value) -> str:
    return " ".join(str(value or "").split()).lower()


def _positive_int(value) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def _safe_window_days(value, *, default: int, maximum: int) -> int:
    try:
        days = int(value or default)
    except (TypeError, ValueError):
        days = default
    return max(1, min(days, maximum))


def _coerce_uuid(value):
    if value in {None, ""}:
        return None
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None


def _asset_title(asset) -> str:
    metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
    return metadata.get("title") or asset.original_filename


def platform_support_overview(*, limit: int = 50) -> dict[str, Any]:
    """Platform support overview across institutions.

    This is intentionally read-only except for support notes/access-grant
    endpoints. It gives support staff a single place to triage tenant health,
    admin activity, storage pressure and recent operational failures.
    """

    from apps.tenants.models import Tenant

    queryset = Tenant.objects.order_by("name")[: max(1, min(int(limit or 50), 200))]
    rows = [support_tenant_summary(row) for row in queryset]
    status_counts = Counter(row["health_status"] for row in rows)
    return {
        "summary": {
            "tenant_count": len(rows),
            "ready": status_counts.get("ready", 0),
            "warning": status_counts.get("warning", 0),
            "blocked": status_counts.get("blocked", 0),
            "open_support_notes": sum(row["support_notes"]["open"] for row in rows),
            "open_critical_notes": sum(row["support_notes"]["critical_open"] for row in rows),
        },
        "tenants": rows,
        "generated_at": timezone.now().isoformat(),
    }


def support_tenant_detail(tenant) -> dict[str, Any]:
    health = tenant_health_report(tenant)
    notes = support_notes_payload(tenant, limit=10, status="")
    access = support_access_grants_payload(tenant, limit=10, status="")
    return {
        "tenant": _tenant_support_identity(tenant),
        "summary": support_tenant_summary(tenant, health=health),
        "health": health,
        "recent_support_notes": notes["results"],
        "support_access_grants": access["results"],
        "generated_at": timezone.now().isoformat(),
    }


def support_tenant_summary(tenant, *, health: dict[str, Any] | None = None) -> dict[str, Any]:
    health = health or tenant_health_report(tenant)
    admin_payload = _tenant_admin_activity_payload(tenant)
    note_payload = _support_note_counts(tenant)
    access_payload = _support_access_counts(tenant)
    primary_domain = _primary_domain_payload(tenant)
    storage = health.get("checks", {}).get("storage", {})
    errors = health.get("checks", {}).get("errors", {})
    return {
        "tenant": _tenant_support_identity(tenant),
        "health_status": health.get("status", "ready"),
        "health_score": health.get("score", 100),
        "blocker_count": len(health.get("blockers", []) or []),
        "warning_count": len(health.get("warnings", []) or []),
        "primary_domain": primary_domain,
        "admins": admin_payload,
        "storage": {
            "total_bytes": int(storage.get("total_bytes") or 0),
            "quota_bytes": int(storage.get("quota_bytes") or 0),
            "usage_percent": float(storage.get("usage_percent") or 0),
            "file_count": int(storage.get("file_count") or 0),
        },
        "recent_errors": {
            "open_events": int(errors.get("open_events") or 0),
            "open_critical": int(errors.get("open_critical") or 0),
            "open_error": int(errors.get("open_error") or 0),
        },
        "support_notes": note_payload,
        "support_access": access_payload,
        "last_checked_at": timezone.now().isoformat(),
    }


def support_notes_payload(tenant, *, limit: int = 25, status: str = "open") -> dict[str, Any]:
    queryset = SupportNote.objects.filter(tenant=tenant).select_related("tenant", "author_user")
    if status:
        queryset = queryset.filter(status=status)
    rows = [_support_note_row(row) for row in queryset.order_by("-is_pinned", "-created_at")[: max(1, min(limit, 100))]]
    return {"count": queryset.count(), "results": rows}


def create_support_note(*, tenant, actor, data: dict[str, Any], request=None) -> SupportNote:
    title = _truncate(str(data.get("title") or "").strip(), 255)
    if not title:
        raise ValueError("Support note title is required.")
    note = SupportNote.objects.create(
        tenant=tenant,
        author_user=actor if getattr(actor, "is_authenticated", False) else None,
        note_type=_choice_value(data.get("note_type"), SupportNote.NoteType, SupportNote.NoteType.GENERAL),
        priority=_choice_value(data.get("priority"), SupportNote.Priority, SupportNote.Priority.INFO),
        status=_choice_value(data.get("status"), SupportNote.Status, SupportNote.Status.OPEN),
        title=title,
        body=str(data.get("body") or ""),
        is_pinned=bool(data.get("is_pinned", False)),
        follow_up_at=_parse_datetime_or_none(data.get("follow_up_at")),
        metadata=_json_safe(data.get("metadata") if isinstance(data.get("metadata"), dict) else {}),
    )
    _audit_support_action("support.note.created", tenant=tenant, actor=actor, obj=note, after=_support_note_row(note), request=request)
    return note


def update_support_note(*, note: SupportNote, actor, data: dict[str, Any], request=None) -> SupportNote:
    before = _support_note_row(note)
    if "title" in data:
        title = _truncate(str(data.get("title") or "").strip(), 255)
        if title:
            note.title = title
    if "body" in data:
        note.body = str(data.get("body") or "")
    if "note_type" in data:
        note.note_type = _choice_value(data.get("note_type"), SupportNote.NoteType, note.note_type)
    if "priority" in data:
        note.priority = _choice_value(data.get("priority"), SupportNote.Priority, note.priority)
    if "status" in data:
        note.status = _choice_value(data.get("status"), SupportNote.Status, note.status)
        if note.status == SupportNote.Status.CLOSED and note.closed_at is None:
            note.closed_at = timezone.now()
        elif note.status != SupportNote.Status.CLOSED:
            note.closed_at = None
    if "is_pinned" in data:
        note.is_pinned = bool(data.get("is_pinned"))
    if "follow_up_at" in data:
        note.follow_up_at = _parse_datetime_or_none(data.get("follow_up_at"))
    if isinstance(data.get("metadata"), dict):
        note.metadata = _json_safe(data["metadata"])
    note.save()
    after = _support_note_row(note)
    _audit_support_action("support.note.updated", tenant=note.tenant, actor=actor, obj=note, before=before, after=after, request=request)
    return note


def support_access_grants_payload(tenant, *, limit: int = 25, status: str = "") -> dict[str, Any]:
    queryset = SupportAccessGrant.objects.filter(tenant=tenant).select_related("tenant", "requested_by", "approved_by", "revoked_by")
    if status:
        queryset = queryset.filter(status=status)
    rows = [_support_access_grant_row(row) for row in queryset.order_by("-created_at")[: max(1, min(limit, 100))]]
    return {"count": queryset.count(), "results": rows}


def create_support_access_grant(*, tenant, actor, data: dict[str, Any], request=None) -> SupportAccessGrant:
    reason = str(data.get("reason") or "").strip()
    if not reason:
        raise ValueError("Support access reason is required.")
    duration_hours = _safe_duration_hours(data.get("duration_hours"))
    starts_at = _parse_datetime_or_none(data.get("starts_at")) or timezone.now()
    status = _choice_value(data.get("status"), SupportAccessGrant.Status, SupportAccessGrant.Status.REQUESTED)
    grant = SupportAccessGrant.objects.create(
        tenant=tenant,
        requested_by=actor if getattr(actor, "is_authenticated", False) else None,
        approved_by=actor if status == SupportAccessGrant.Status.APPROVED and getattr(actor, "is_authenticated", False) else None,
        status=status,
        scope=_truncate(str(data.get("scope") or "read_only_support"), 120),
        reason=reason,
        starts_at=starts_at,
        expires_at=starts_at + timedelta(hours=duration_hours),
        approved_at=timezone.now() if status == SupportAccessGrant.Status.APPROVED else None,
        metadata=_json_safe(data.get("metadata") if isinstance(data.get("metadata"), dict) else {}),
    )
    _audit_support_action("support.access_grant.created", tenant=tenant, actor=actor, obj=grant, after=_support_access_grant_row(grant), request=request)
    return grant


def update_support_access_grant(*, grant: SupportAccessGrant, actor, data: dict[str, Any], request=None) -> SupportAccessGrant:
    before = _support_access_grant_row(grant)
    next_status = data.get("status")
    if next_status is not None:
        next_status = _choice_value(next_status, SupportAccessGrant.Status, grant.status)
        grant.status = next_status
        if next_status == SupportAccessGrant.Status.APPROVED:
            grant.approved_by = actor if getattr(actor, "is_authenticated", False) else grant.approved_by
            grant.approved_at = grant.approved_at or timezone.now()
        if next_status in {SupportAccessGrant.Status.REVOKED, SupportAccessGrant.Status.DECLINED}:
            grant.revoked_by = actor if getattr(actor, "is_authenticated", False) else grant.revoked_by
            grant.revoked_at = grant.revoked_at or timezone.now()
    if "scope" in data:
        grant.scope = _truncate(str(data.get("scope") or grant.scope), 120)
    if "reason" in data and str(data.get("reason") or "").strip():
        grant.reason = str(data.get("reason") or "").strip()
    if "duration_hours" in data:
        grant.expires_at = grant.starts_at + timedelta(hours=_safe_duration_hours(data.get("duration_hours")))
    if isinstance(data.get("metadata"), dict):
        grant.metadata = _json_safe(data["metadata"])
    grant.save()
    after = _support_access_grant_row(grant)
    _audit_support_action("support.access_grant.updated", tenant=grant.tenant, actor=actor, obj=grant, before=before, after=after, request=request)
    return grant


def _tenant_support_identity(tenant) -> dict[str, Any]:
    return {
        "id": str(tenant.id),
        "slug": tenant.slug,
        "name": tenant.name,
        "status": tenant.status,
        "institution_type": tenant.institution_type,
        "primary_email": tenant.primary_email,
        "primary_phone": tenant.primary_phone,
        "city": tenant.city,
        "state": tenant.state,
    }


def _tenant_admin_activity_payload(tenant) -> dict[str, Any]:
    from django.db.models import Max
    from apps.accounts.models import TenantUserMembership

    memberships = TenantUserMembership.objects.filter(tenant=tenant, status=TenantUserMembership.Status.ACTIVE).select_related("user")
    admin_memberships = memberships.filter(Q(membership_type=TenantUserMembership.MembershipType.ADMIN) | Q(membership_roles__role__code="TENANT_ADMIN")).distinct()
    latest_login = admin_memberships.aggregate(last_login=Max("user__last_login"))["last_login"]
    recent = [
        {
            "email": row.user.email,
            "full_name": row.user.full_name,
            "membership_type": row.membership_type,
            "last_login": row.user.last_login.isoformat() if row.user.last_login else None,
        }
        for row in admin_memberships.order_by("-user__last_login", "user__email")[:5]
    ]
    return {
        "active_memberships": memberships.count(),
        "active_admins": admin_memberships.count(),
        "last_admin_login": latest_login.isoformat() if latest_login else None,
        "recent_admins": recent,
    }


def _support_note_counts(tenant) -> dict[str, int]:
    queryset = SupportNote.objects.filter(tenant=tenant)
    return {
        "total": queryset.count(),
        "open": queryset.exclude(status=SupportNote.Status.CLOSED).count(),
        "critical_open": queryset.exclude(status=SupportNote.Status.CLOSED).filter(priority=SupportNote.Priority.CRITICAL).count(),
        "pinned": queryset.filter(is_pinned=True).count(),
    }


def _support_access_counts(tenant) -> dict[str, int]:
    now = timezone.now()
    queryset = SupportAccessGrant.objects.filter(tenant=tenant)
    return {
        "total": queryset.count(),
        "requested": queryset.filter(status=SupportAccessGrant.Status.REQUESTED).count(),
        "approved": queryset.filter(status=SupportAccessGrant.Status.APPROVED).count(),
        "active_now": queryset.filter(status=SupportAccessGrant.Status.APPROVED, starts_at__lte=now, expires_at__gte=now).count(),
    }


def _primary_domain_payload(tenant) -> dict[str, Any] | None:
    try:
        domain = tenant.domains.filter(is_primary=True).first() or tenant.domains.order_by("domain_type", "domain").first()
    except Exception:
        domain = None
    if not domain:
        return None
    return {
        "domain": domain.domain,
        "domain_type": domain.domain_type,
        "is_primary": domain.is_primary,
        "verification_status": domain.verification_status,
        "ssl_status": domain.ssl_status,
    }


def _support_note_row(row: SupportNote) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "tenant": _tenant_support_identity(row.tenant) if getattr(row, "tenant", None) else None,
        "author": _user_summary(row.author_user),
        "note_type": row.note_type,
        "priority": row.priority,
        "status": row.status,
        "title": row.title,
        "body": row.body,
        "is_pinned": row.is_pinned,
        "follow_up_at": row.follow_up_at.isoformat() if row.follow_up_at else None,
        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
        "metadata": row.metadata,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


def _support_access_grant_row(row: SupportAccessGrant) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "tenant": _tenant_support_identity(row.tenant) if getattr(row, "tenant", None) else None,
        "requested_by": _user_summary(row.requested_by),
        "approved_by": _user_summary(row.approved_by),
        "revoked_by": _user_summary(row.revoked_by),
        "status": row.status,
        "scope": row.scope,
        "reason": row.reason,
        "starts_at": row.starts_at.isoformat() if row.starts_at else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "is_currently_active": row.is_currently_active,
        "metadata": row.metadata,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


def _user_summary(user) -> dict[str, Any] | None:
    if user is None:
        return None
    return {"id": str(user.id), "email": user.email, "full_name": user.full_name}


def _choice_value(value, choices_cls, default):
    raw = str(value or "").strip()
    valid = {choice[0] for choice in choices_cls.choices}
    return raw if raw in valid else default


def _parse_datetime_or_none(value):
    if not value:
        return None
    if hasattr(value, "isoformat"):
        return value
    try:
        from django.utils.dateparse import parse_datetime

        parsed = parse_datetime(str(value))
        if parsed is not None and timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
        return parsed
    except Exception:
        return None


def _safe_duration_hours(value) -> int:
    try:
        hours = int(value or _setting_int("SUPPORT_ACCESS_DEFAULT_HOURS", 4))
    except (TypeError, ValueError):
        hours = _setting_int("SUPPORT_ACCESS_DEFAULT_HOURS", 4)
    return max(1, min(hours, _setting_int("SUPPORT_ACCESS_MAX_HOURS", 24)))


def _audit_support_action(action: str, *, tenant, actor, obj, before=None, after=None, request=None) -> None:
    try:
        from apps.audit.services import record

        record(action, tenant=tenant, actor=actor, obj=obj, before=before, after=after, request=request)
    except Exception as exc:  # pragma: no cover - support logging must not break support workflow
        logger.debug("support audit record failed: %s", exc)

def _upsert_open_error_event(payload: dict[str, Any]) -> ErrorEvent:
    existing = (
        ErrorEvent.objects.filter(
            tenant=payload.get("tenant"),
            fingerprint=payload.get("fingerprint", ""),
            status=ErrorEvent.Status.OPEN,
        )
        .order_by("-last_seen_at")
        .first()
    )
    if existing is None:
        return ErrorEvent.objects.create(**payload)

    context = dict(existing.context or {})
    if payload.get("context"):
        context["last_context"] = payload["context"]
    existing.last_seen_at = payload.get("last_seen_at") or timezone.now()
    existing.occurrence_count = int(existing.occurrence_count or 0) + 1
    existing.request_id = payload.get("request_id", existing.request_id)
    existing.method = payload.get("method", existing.method)
    existing.path = payload.get("path", existing.path)
    existing.status_code = payload.get("status_code", existing.status_code)
    existing.message = payload.get("message", existing.message)
    existing.actor_user = payload.get("actor_user") or existing.actor_user
    existing.context = _json_safe(context)
    existing.save(
        update_fields=[
            "last_seen_at",
            "occurrence_count",
            "request_id",
            "method",
            "path",
            "status_code",
            "message",
            "actor_user",
            "context",
            "updated_at",
        ]
    )
    return existing


def _alert_event_row(row: AlertEvent, *, include_context: bool = False) -> dict[str, Any]:
    payload = {
        "id": str(row.id),
        "alert_type": row.alert_type,
        "severity": row.severity,
        "status": row.status,
        "source": row.source,
        "object_key": row.object_key,
        "title": row.title,
        "message": row.message,
        "triggered_at": row.triggered_at.isoformat() if row.triggered_at else None,
        "acknowledged_at": row.acknowledged_at.isoformat() if row.acknowledged_at else None,
        "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
    }
    if include_context:
        payload["context"] = row.context
    return payload


def _append_lifecycle_note(context, *, action: str, actor, note: str, at) -> dict[str, Any]:
    payload = dict(context or {})
    history = list(payload.get("lifecycle", []))
    history.append({
        "action": action,
        "actor": _user_summary(actor) if getattr(actor, "is_authenticated", False) else None,
        "note": _truncate(note, 1000),
        "at": at.isoformat() if hasattr(at, "isoformat") else str(at),
    })
    payload["lifecycle"] = history[-25:]
    return _json_safe(payload)


def _alert_severity_from_issue(severity: str | None) -> str:
    if severity == "critical":
        return AlertEvent.Severity.CRITICAL
    if severity == "warning":
        return AlertEvent.Severity.WARNING
    return AlertEvent.Severity.INFO


def _audit_observability_action(action: str, *, tenant, actor, obj, before=None, after=None, request=None) -> None:
    try:
        from apps.audit.services import record

        record(action, tenant=tenant, actor=actor, obj=obj, before=before, after=after, request=request)
    except Exception as exc:  # pragma: no cover - observability audit must not break lifecycle actions
        logger.debug("observability audit record failed: %s", exc)


def _media_job_counts(tenant, since) -> dict[str, int]:
    try:
        from apps.documents.models import MediaJob
    except Exception:
        return {"total": 0, "queued": 0, "running": 0, "succeeded": 0, "failed": 0, "cancelled": 0}

    queryset = MediaJob.objects.filter(tenant=tenant, created_at__gte=since)
    return {
        "total": queryset.count(),
        "queued": queryset.filter(status=MediaJob.Status.QUEUED).count(),
        "running": queryset.filter(status=MediaJob.Status.RUNNING).count(),
        "succeeded": queryset.filter(status=MediaJob.Status.SUCCEEDED).count(),
        "failed": queryset.filter(status=MediaJob.Status.FAILED).count(),
        "cancelled": queryset.filter(status=MediaJob.Status.CANCELLED).count(),
    }


def _error_event_row(row: ErrorEvent, *, include_context: bool = False) -> dict[str, Any]:
    payload = {
        "id": str(row.id),
        "source": row.source,
        "severity": row.severity,
        "status": row.status,
        "request_id": row.request_id,
        "method": row.method,
        "path": row.path,
        "status_code": row.status_code,
        "exception_class": row.exception_class,
        "message": row.message,
        "fingerprint": row.fingerprint,
        "occurrence_count": row.occurrence_count,
        "first_seen_at": row.first_seen_at.isoformat() if row.first_seen_at else None,
        "last_seen_at": row.last_seen_at.isoformat() if row.last_seen_at else None,
        "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
    }
    if include_context:
        payload["context"] = row.context
    return payload


def _overall_status(checks: Iterable[dict[str, Any]]) -> str:
    statuses = [check.get("status") for check in checks]
    if "blocked" in statuses:
        return "blocked"
    if "warning" in statuses:
        return "warning"
    return "ready"


def _health_score(checks: Iterable[dict[str, Any]]) -> int:
    score = 100
    for check in checks:
        status = check.get("status")
        if status == "blocked":
            score -= 25
        elif status == "warning":
            score -= 10
    return max(0, score)


def _issue_rows(checks: Iterable[dict[str, Any]], *, severity: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for check in checks:
        for issue in check.get("issues", []):
            if issue.get("severity") == severity:
                rows.append({**issue, "check": check.get("key", "")})
    return rows


def _issue(severity: str, code: str, message: str) -> dict[str, str]:
    return {"severity": severity, "code": code, "message": message}


def _status_from_issues(issues: list[dict[str, str]]) -> str:
    if any(issue.get("severity") == "critical" for issue in issues):
        return "blocked"
    if issues:
        return "warning"
    return "ready"


def _percentile(values: list[float], percentile: int) -> float:
    if not values:
        return 0
    ordered = sorted(values)
    index = int(round((len(ordered) - 1) * (percentile / 100)))
    return round(float(ordered[index]), 2)


def _should_record_request(request) -> bool:
    if not getattr(settings, "OBSERVABILITY_ENABLED", True):
        return False
    if not getattr(settings, "OBSERVABILITY_RECORD_API_REQUESTS", True):
        return False
    path = _safe_path(request)
    if not path.startswith("/api/"):
        return False
    excluded = tuple(getattr(settings, "OBSERVABILITY_EXCLUDED_PATH_PREFIXES", ("/api/v1/observability/",)))
    return not any(path.startswith(prefix) for prefix in excluded)


def _authenticated_user(request):
    user = getattr(request, "user", None)
    return user if getattr(user, "is_authenticated", False) else None


def _request_id(request) -> str:
    if request is None:
        return ""
    return str(getattr(request, "request_id", "") or request.META.get("HTTP_X_REQUEST_ID", ""))[:64]


def _safe_path(request) -> str:
    if request is None:
        return ""
    try:
        return request.path[:512]
    except Exception:
        return ""


def _safe_host(request) -> str:
    try:
        return request.get_host()[:255]
    except Exception:
        return ""


def _client_ip(request) -> str:
    if request is None:
        return ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.META.get("REMOTE_ADDR", "") or "")[:64]


def _user_agent(request) -> str:
    if request is None:
        return ""
    return _truncate(request.META.get("HTTP_USER_AGENT", "") or "", 1000)


def _tenant_from_context(context: dict[str, Any]):
    raw = context.get("tenant_id") or context.get("tenant")
    if not raw:
        slug = context.get("tenant_slug")
        if not slug:
            return None
        try:
            from apps.tenants.models import Tenant

            return Tenant.objects.filter(slug=slug).first()
        except (DatabaseError, Exception):
            return None
    try:
        tenant_id = UUID(str(raw))
    except (TypeError, ValueError):
        return None
    try:
        from apps.tenants.models import Tenant

        return Tenant.objects.filter(id=tenant_id).first()
    except (DatabaseError, Exception):
        return None


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def _truncate(value: str, max_length: int) -> str:
    value = str(value or "")
    return value if len(value) <= max_length else value[: max_length - 1] + "…"


def _setting_int(name: str, default: int) -> int:
    try:
        return int(getattr(settings, name, default))
    except (TypeError, ValueError):
        return default


def _setting_float(name: str, default: float) -> float:
    try:
        return float(getattr(settings, name, default))
    except (TypeError, ValueError):
        return default


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)
