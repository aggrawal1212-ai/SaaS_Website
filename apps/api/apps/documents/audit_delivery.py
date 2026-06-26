"""Media governance SLA and audit-report delivery services."""
from __future__ import annotations

import csv
import json
from io import StringIO
from typing import Any
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.tenants.models import Tenant

from .analytics import media_audit_report_payload
from .models import (
    DirectUploadProviderEventLog,
    DirectUploadSession,
    DocumentLifecycleEvent,
    FileAsset,
    MediaAuditReportDelivery,
    MediaJob,
    RestrictedDocumentAccessGrant,
)


def media_governance_sla_payload(*, tenant, days: int | None = None) -> dict[str, Any]:
    """Return a dashboard-friendly SLA view for media/document operations."""

    if days is None:
        days = int(getattr(settings, "MEDIA_GOVERNANCE_SLA_DEFAULT_DAYS", 30))
    days = max(1, min(int(days), 365))
    now = timezone.now()
    today = timezone.localdate()
    since = now - timedelta(days=days)
    assets = FileAsset.objects.filter(tenant=tenant).select_related("category", "document_owner")

    counters = {
        "total_assets": assets.count(),
        "active_assets": assets.filter(lifecycle_status=FileAsset.LifecycleStatus.ACTIVE).count(),
        "review_due": assets.filter(lifecycle_status=FileAsset.LifecycleStatus.REVIEW_DUE).count(),
        "expired": assets.filter(lifecycle_status=FileAsset.LifecycleStatus.EXPIRED).count(),
        "archived": assets.filter(lifecycle_status=FileAsset.LifecycleStatus.ARCHIVED).count(),
        "unowned_current": assets.filter(document_owner__isnull=True).exclude(lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]).count(),
        "public_without_clean_scan": 0,
        "public_images_missing_alt": 0,
        "failed_jobs": MediaJob.objects.filter(tenant=tenant, status=MediaJob.Status.FAILED).count(),
        "queued_jobs": MediaJob.objects.filter(tenant=tenant, status=MediaJob.Status.QUEUED).count(),
        "failed_provider_events": DirectUploadProviderEventLog.objects.filter(tenant=tenant, status=DirectUploadProviderEventLog.Status.FAILED, created_at__gte=since).count(),
        "pending_direct_uploads": DirectUploadSession.objects.filter(tenant=tenant, status=DirectUploadSession.Status.PREPARED, expires_at__gte=now).count(),
        "pending_restricted_access": RestrictedDocumentAccessGrant.objects.filter(tenant=tenant, status=RestrictedDocumentAccessGrant.Status.REQUESTED).count(),
        "failed_audit_deliveries": MediaAuditReportDelivery.objects.filter(tenant=tenant, status=MediaAuditReportDelivery.Status.FAILED, created_at__gte=since).count(),
    }

    risky_assets: list[dict[str, Any]] = []
    for asset in assets.exclude(lifecycle_status=FileAsset.LifecycleStatus.REPLACED).order_by("original_filename"):
        metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        security = metadata.get("security_scan") if isinstance(metadata.get("security_scan"), dict) else {}
        flags = []
        if asset.document_owner_id is None and asset.lifecycle_status not in {FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED}:
            flags.append("missing_owner")
        if asset.review_due_at and asset.review_due_at <= today:
            flags.append("review_due")
        if asset.expires_at and asset.expires_at <= today:
            flags.append("expired")
        if asset.visibility == FileAsset.Visibility.PUBLIC and security.get("status") not in {"clean", "skipped", None, ""}:
            flags.append("public_scan_not_clean")
            counters["public_without_clean_scan"] += 1
        if asset.visibility == FileAsset.Visibility.PUBLIC and asset.mime_type.startswith("image/") and metadata.get("alt_text_required") and not metadata.get("alt_text"):
            flags.append("missing_alt_text")
            counters["public_images_missing_alt"] += 1
        if flags:
            risky_assets.append({
                "asset_id": str(asset.id),
                "filename": asset.original_filename,
                "visibility": asset.visibility,
                "lifecycle_status": asset.lifecycle_status,
                "category": getattr(asset.category, "name", "") or "",
                "owner_email": getattr(asset.document_owner, "email", "") or "",
                "flags": flags,
            })

    blockers = [
        {"key": "expired", "count": counters["expired"], "label": "Expired current documents"},
        {"key": "failed_jobs", "count": counters["failed_jobs"], "label": "Failed media jobs"},
        {"key": "failed_provider_events", "count": counters["failed_provider_events"], "label": "Failed provider upload events"},
        {"key": "public_without_clean_scan", "count": counters["public_without_clean_scan"], "label": "Public assets without clean scan"},
    ]
    warnings = [
        {"key": "review_due", "count": counters["review_due"], "label": "Documents due for owner review"},
        {"key": "unowned_current", "count": counters["unowned_current"], "label": "Current documents without owner"},
        {"key": "pending_restricted_access", "count": counters["pending_restricted_access"], "label": "Restricted-access requests awaiting review"},
        {"key": "failed_audit_deliveries", "count": counters["failed_audit_deliveries"], "label": "Failed audit-report deliveries"},
    ]
    blocker_count = sum(1 for item in blockers if item["count"])
    warning_count = sum(1 for item in warnings if item["count"])
    status = "blocked" if blocker_count else "warning" if warning_count else "healthy"

    events_by_type = dict(
        DocumentLifecycleEvent.objects.filter(tenant=tenant, created_at__gte=since)
        .values_list("event_type")
        .annotate(count=Count("id"))
        .order_by("event_type")
    )
    storage_bytes = assets.aggregate(total=Sum("size_bytes")).get("total") or 0
    return {
        "tenant": tenant.slug,
        "generated_at": now.isoformat(),
        "period": {"days": days, "since": since.isoformat()},
        "status": status,
        "summary": {**counters, "storage_bytes": int(storage_bytes), "blocker_count": blocker_count, "warning_count": warning_count},
        "blockers": blockers,
        "warnings": warnings,
        "events_by_type": events_by_type,
        "risky_assets": risky_assets[:100],
        "recent_failed_events": [
            {
                "id": str(row.id),
                "provider": row.provider,
                "shape": row.shape,
                "storage_path": row.storage_path,
                "error_message": row.error_message[:240],
                "created_at": row.created_at.isoformat(),
            }
            for row in DirectUploadProviderEventLog.objects.filter(tenant=tenant, status=DirectUploadProviderEventLog.Status.FAILED).order_by("-created_at")[:10]
        ],
    }


def media_governance_sla_csv_response(payload: dict[str, Any]):
    from django.http import HttpResponse

    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "key", "value", "count", "notes"])
    for key, value in (payload.get("summary") or {}).items():
        writer.writerow(["summary", key, value, "", ""])
    for row in payload.get("blockers") or []:
        writer.writerow(["blocker", row.get("key"), row.get("label"), row.get("count"), ""])
    for row in payload.get("warnings") or []:
        writer.writerow(["warning", row.get("key"), row.get("label"), row.get("count"), ""])
    for key, value in (payload.get("events_by_type") or {}).items():
        writer.writerow(["events_by_type", key, "", value, ""])
    for row in payload.get("risky_assets") or []:
        writer.writerow(["risky_asset", row.get("asset_id"), row.get("filename"), "", "; ".join(row.get("flags") or [])])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="media-governance-sla.csv"'
    return response


def deliver_media_audit_report(*, tenant, period_days: int = 30, recipient_email: str = "", dry_run: bool = False, actor=None) -> MediaAuditReportDelivery:
    """Create one delivery record and optionally send a CSV audit report."""

    recipient_email = recipient_email or getattr(settings, "MEDIA_AUDIT_REPORT_DELIVERY_EMAIL", "") or ""
    payload = media_audit_report_payload(tenant=tenant, days=period_days)
    row = MediaAuditReportDelivery.objects.create(
        tenant=tenant,
        requested_by=actor,
        period_days=max(1, int(period_days or 30)),
        recipient_email=recipient_email,
        dry_run=bool(dry_run),
        report_summary=payload.get("summary") or {},
        delivery_metadata={"generated_at": payload.get("generated_at"), "format": "csv", "period": payload.get("period")},
    )
    if dry_run:
        row.status = MediaAuditReportDelivery.Status.SKIPPED
        row.delivery_metadata = {**row.delivery_metadata, "reason": "dry_run"}
        row.save(update_fields=["status", "delivery_metadata", "updated_at"])
        return row
    if not recipient_email:
        row.status = MediaAuditReportDelivery.Status.SKIPPED
        row.delivery_metadata = {**row.delivery_metadata, "reason": "recipient_not_configured"}
        row.save(update_fields=["status", "delivery_metadata", "updated_at"])
        return row
    if not bool(getattr(settings, "MEDIA_AUDIT_REPORT_EMAIL_ENABLED", False)):
        row.status = MediaAuditReportDelivery.Status.SKIPPED
        row.delivery_metadata = {**row.delivery_metadata, "reason": "email_disabled"}
        row.save(update_fields=["status", "delivery_metadata", "updated_at"])
        return row

    subject = f"Media audit report: {getattr(tenant, 'name', tenant.slug)} ({period_days} days)"
    body = (
        f"Attached is the media audit report for {getattr(tenant, 'name', tenant.slug)}.\n\n"
        f"Assets: {payload.get('summary', {}).get('asset_count', 0)}\n"
        f"Risky assets: {payload.get('summary', {}).get('risky_asset_count', 0)}\n"
        f"Provider blockers: {payload.get('summary', {}).get('provider_blockers', 0)}\n"
    )
    try:
        message = EmailMessage(
            subject=subject,
            body=body,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "webmaster@localhost"),
            to=[recipient_email],
        )
        message.attach("media-audit-report.csv", _audit_payload_to_csv(payload), "text/csv")
        sent = message.send(fail_silently=False)
    except Exception as exc:  # pragma: no cover - depends on configured email backend
        row.status = MediaAuditReportDelivery.Status.FAILED
        row.error_message = str(exc)[:2000]
    else:
        row.status = MediaAuditReportDelivery.Status.SENT if sent else MediaAuditReportDelivery.Status.SKIPPED
        row.sent_at = timezone.now() if sent else None
        row.delivery_metadata = {**row.delivery_metadata, "email_result": sent}
    row.save(update_fields=["status", "sent_at", "error_message", "delivery_metadata", "updated_at"])
    return row


def scheduled_media_audit_report_delivery(*, tenant_slug: str | None = None, period_days: int | None = None, dry_run: bool = False) -> dict[str, Any]:
    period_days = period_days or int(getattr(settings, "MEDIA_AUDIT_REPORT_DELIVERY_PERIOD_DAYS", 30))
    queryset = Tenant.objects.filter(status=Tenant.Status.ACTIVE)
    if tenant_slug:
        queryset = queryset.filter(slug=tenant_slug)
    rows = []
    for tenant in queryset.iterator():
        delivery = deliver_media_audit_report(tenant=tenant, period_days=period_days, dry_run=dry_run)
        rows.append(_delivery_dict(delivery))
    return {"checked_tenants": queryset.count(), "created": len(rows), "dry_run": dry_run, "rows": rows}


def media_audit_delivery_policy_payload() -> dict[str, Any]:
    return {
        "email_enabled": bool(getattr(settings, "MEDIA_AUDIT_REPORT_EMAIL_ENABLED", False)),
        "recipient_configured": bool(getattr(settings, "MEDIA_AUDIT_REPORT_DELIVERY_EMAIL", "")),
        "default_period_days": int(getattr(settings, "MEDIA_AUDIT_REPORT_DELIVERY_PERIOD_DAYS", 30)),
        "scheduled_interval_seconds": int(getattr(settings, "MEDIA_AUDIT_REPORT_DELIVERY_INTERVAL_SECONDS", 60 * 60 * 24 * 7)),
    }


def _delivery_dict(row: MediaAuditReportDelivery) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "tenant": str(row.tenant_id),
        "tenant_slug": getattr(row.tenant, "slug", None),
        "period_days": row.period_days,
        "recipient_email": row.recipient_email,
        "status": row.status,
        "dry_run": row.dry_run,
        "report_summary": row.report_summary,
        "delivery_metadata": row.delivery_metadata,
        "sent_at": row.sent_at.isoformat() if row.sent_at else None,
        "error_message": row.error_message,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


def _audit_payload_to_csv(payload: dict[str, Any]) -> str:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "key", "value", "count", "notes"])
    for key, value in (payload.get("summary") or {}).items():
        writer.writerow(["summary", key, value, "", ""])
    for row in payload.get("top_downloads") or []:
        writer.writerow(["top_downloads", row.get("asset_id"), row.get("filename"), row.get("count"), ""])
    for row in payload.get("risky_assets") or []:
        writer.writerow(["risky_assets", row.get("asset_id"), row.get("filename"), "", "; ".join(row.get("flags") or [])])
    for step in payload.get("provider_next_steps") or []:
        writer.writerow(["provider_next_steps", "step", step, "", ""])
    return buffer.getvalue()


def media_audit_delivery_list_payload(*, tenant, limit: int = 50) -> dict[str, Any]:
    rows = MediaAuditReportDelivery.objects.filter(tenant=tenant).select_related("tenant").order_by("-created_at")[:limit]
    summary = dict(MediaAuditReportDelivery.objects.filter(tenant=tenant).values_list("status").annotate(count=Count("id")))
    return {"policy": media_audit_delivery_policy_payload(), "summary": summary, "results": [_delivery_dict(row) for row in rows]}
