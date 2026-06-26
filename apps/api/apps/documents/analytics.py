"""Media/document analytics aggregations for the admin dashboard."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.http import HttpResponse
from django.db.models import Count, Sum
from django.utils import timezone

from .models import DocumentLifecycleEvent, FileAsset
from .quotas import tenant_media_quota_payload


def media_analytics_payload(*, tenant, days: int | None = None) -> dict[str, Any]:
    days = int(days or getattr(settings, "MEDIA_ANALYTICS_DEFAULT_DAYS", 30) or 30)
    days = max(1, min(days, 365))
    since = timezone.now() - timedelta(days=days)
    assets = FileAsset.objects.filter(tenant=tenant)
    total_bytes = assets.aggregate(total=Sum("size_bytes"))["total"] or 0
    download_events = (
        DocumentLifecycleEvent.objects.filter(
            tenant=tenant,
            event_type=DocumentLifecycleEvent.EventType.PUBLIC_DOWNLOADED,
            created_at__gte=since,
        )
        .select_related("asset", "asset__category")
        .order_by("created_at")
    )
    by_day: dict[str, int] = defaultdict(int)
    by_category: Counter[str] = Counter()
    by_file_type: Counter[str] = Counter()
    top_assets: Counter[str] = Counter()
    top_labels: dict[str, str] = {}
    for event in download_events:
        asset = event.asset
        day = event.created_at.date().isoformat()
        by_day[day] += 1
        category = getattr(getattr(asset, "category", None), "name", None) or "Uncategorised"
        by_category[category] += 1
        file_type = _file_type(asset.mime_type if asset else "")
        by_file_type[file_type] += 1
        if asset:
            key = str(asset.id)
            top_assets[key] += 1
            top_labels[key] = asset.original_filename
    return {
        "tenant": tenant.slug,
        "generated_at": timezone.now().isoformat(),
        "period": {"days": days, "since": since.isoformat()},
        "library": {
            "asset_count": assets.count(),
            "public_count": assets.filter(visibility=FileAsset.Visibility.PUBLIC).count(),
            "restricted_count": assets.filter(visibility=FileAsset.Visibility.RESTRICTED).count(),
            "archived_count": assets.filter(lifecycle_status=FileAsset.LifecycleStatus.ARCHIVED).count(),
            "total_size_bytes": int(total_bytes),
            "lifetime_public_downloads": sum(row.public_download_count or 0 for row in assets.only("public_download_count")),
        },
        "downloads": {
            "period_total": sum(by_day.values()),
            "by_day": [{"date": key, "count": by_day[key]} for key in sorted(by_day)],
            "by_category": _counter_rows(by_category),
            "by_file_type": _counter_rows(by_file_type),
            "top_assets": [
                {"asset_id": asset_id, "filename": top_labels.get(asset_id, asset_id), "count": count}
                for asset_id, count in top_assets.most_common(10)
            ],
        },
        "quota": tenant_media_quota_payload(tenant=tenant),
    }


def _file_type(mime: str) -> str:
    mime = (mime or "").lower()
    if mime.startswith("image/"):
        return "image"
    if mime == "application/pdf":
        return "pdf"
    if "spreadsheet" in mime or mime in {"text/csv", "application/vnd.ms-excel"}:
        return "spreadsheet"
    if "word" in mime or "document" in mime:
        return "document"
    return "file"


def _counter_rows(counter: Counter[str]) -> list[dict[str, Any]]:
    return [{"key": key, "count": count} for key, count in counter.most_common()]


def media_analytics_csv_response(payload: dict[str, Any]) -> HttpResponse:
    import csv
    from io import StringIO

    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "key", "value", "count"])
    library = payload.get("library") or {}
    for key, value in library.items():
        writer.writerow(["library", key, value, ""])
    downloads = payload.get("downloads") or {}
    writer.writerow(["downloads", "period_total", downloads.get("period_total", 0), ""])
    for row in downloads.get("by_day") or []:
        writer.writerow(["downloads_by_day", row.get("date"), "", row.get("count")])
    for row in downloads.get("by_category") or []:
        writer.writerow(["downloads_by_category", row.get("key"), "", row.get("count")])
    for row in downloads.get("by_file_type") or []:
        writer.writerow(["downloads_by_file_type", row.get("key"), "", row.get("count")])
    for row in downloads.get("top_assets") or []:
        writer.writerow(["top_assets", row.get("asset_id"), row.get("filename"), row.get("count")])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="media-analytics.csv"'
    return response


def media_audit_report_payload(*, tenant, days: int | None = None) -> dict[str, Any]:
    """Return a production-oriented media audit report.

    This is intentionally export-friendly: every section is plain JSON and the
    CSV exporter flattens it into rows that can be shared with operations,
    compliance, or vendor teams before cloud cutover.
    """

    from .models import CDNInvalidationRequest, DirectUploadProviderEventLog, DirectUploadSession, MediaAuditReportDelivery, MediaBillingEvent, MediaJob, RestrictedDocumentAccessGrant
    from .provider_setup import media_provider_setup_checklist

    analytics = media_analytics_payload(tenant=tenant, days=days)
    assets = FileAsset.objects.filter(tenant=tenant).select_related("category", "document_owner")
    lifecycle_since = timezone.now() - timedelta(days=analytics["period"]["days"])
    events = DocumentLifecycleEvent.objects.filter(tenant=tenant, created_at__gte=lifecycle_since)
    checklist = media_provider_setup_checklist(tenant=tenant)

    risky_assets = []
    for asset in assets.exclude(lifecycle_status=FileAsset.LifecycleStatus.REPLACED).order_by("original_filename"):
        metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        security = metadata.get("security_scan") if isinstance(metadata.get("security_scan"), dict) else {}
        responsive = metadata.get("responsive") if isinstance(metadata.get("responsive"), dict) else {}
        flags = []
        if asset.lifecycle_status in {FileAsset.LifecycleStatus.REVIEW_DUE, FileAsset.LifecycleStatus.EXPIRED, FileAsset.LifecycleStatus.ARCHIVED}:
            flags.append(asset.lifecycle_status)
        if asset.visibility == FileAsset.Visibility.PUBLIC and security.get("status") not in {"clean", "skipped", None, ""}:
            flags.append(f"scan_{security.get('status')}")
        if metadata.get("alt_text_required") and not metadata.get("alt_text"):
            flags.append("missing_alt_text")
        if responsive.get("status") in {"failed", "queued"}:
            flags.append(f"derivatives_{responsive.get('status')}")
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

    def _status_counts(queryset, field="status"):
        rows = queryset.values(field).annotate(count=Count("id")).order_by(field)
        return {row[field] or "blank": row["count"] for row in rows}

    return {
        "tenant": tenant.slug,
        "generated_at": timezone.now().isoformat(),
        "period": analytics["period"],
        "summary": {
            "asset_count": analytics["library"]["asset_count"],
            "public_count": analytics["library"]["public_count"],
            "restricted_count": analytics["library"]["restricted_count"],
            "archived_count": analytics["library"]["archived_count"],
            "total_size_bytes": analytics["library"]["total_size_bytes"],
            "period_downloads": analytics["downloads"]["period_total"],
            "risky_asset_count": len(risky_assets),
            "provider_blockers": checklist.get("summary", {}).get("blocker_count", 0),
            "provider_warnings": checklist.get("summary", {}).get("warning_count", 0),
        },
        "assets_by_visibility": _status_counts(assets, "visibility"),
        "assets_by_lifecycle": _status_counts(assets, "lifecycle_status"),
        "events_by_type": _status_counts(events, "event_type"),
        "media_jobs_by_status": _status_counts(MediaJob.objects.filter(tenant=tenant), "status"),
        "direct_uploads_by_status": _status_counts(DirectUploadSession.objects.filter(tenant=tenant), "status"),
        "cdn_invalidations_by_status": _status_counts(CDNInvalidationRequest.objects.filter(tenant=tenant), "status"),
        "billing_events_by_status": _status_counts(MediaBillingEvent.objects.filter(tenant=tenant), "status"),
        "restricted_access_by_status": _status_counts(RestrictedDocumentAccessGrant.objects.filter(tenant=tenant), "status"),
        "provider_events_by_status": _status_counts(DirectUploadProviderEventLog.objects.filter(tenant=tenant), "status"),
        "audit_deliveries_by_status": _status_counts(MediaAuditReportDelivery.objects.filter(tenant=tenant), "status"),
        "top_downloads": analytics["downloads"].get("top_assets", []),
        "risky_assets": risky_assets[:200],
        "provider_checklist_summary": checklist.get("summary", {}),
        "provider_next_steps": checklist.get("next_steps", []),
    }


def media_audit_report_csv_response(payload: dict[str, Any]) -> HttpResponse:
    import csv
    from io import StringIO

    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "key", "value", "count", "notes"])
    for key, value in (payload.get("summary") or {}).items():
        writer.writerow(["summary", key, value, "", ""])
    for section in [
        "assets_by_visibility",
        "assets_by_lifecycle",
        "events_by_type",
        "media_jobs_by_status",
        "direct_uploads_by_status",
        "cdn_invalidations_by_status",
        "billing_events_by_status",
        "restricted_access_by_status",
        "provider_events_by_status",
        "audit_deliveries_by_status",
    ]:
        for key, count in (payload.get(section) or {}).items():
            writer.writerow([section, key, "", count, ""])
    for row in payload.get("top_downloads") or []:
        writer.writerow(["top_downloads", row.get("asset_id"), row.get("filename"), row.get("count"), ""])
    for row in payload.get("risky_assets") or []:
        writer.writerow([
            "risky_assets",
            row.get("asset_id"),
            row.get("filename"),
            "",
            "; ".join(row.get("flags") or []),
        ])
    for step in payload.get("provider_next_steps") or []:
        writer.writerow(["provider_next_steps", "step", step, "", ""])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="media-audit-report.csv"'
    response["X-Media-Audit-Tenant"] = payload.get("tenant", "")
    return response
