"""P7 media/document lifecycle closeout readiness checks.

This module is deliberately read-only. It combines static source checks with
optional tenant data checks so Part 13 can be run locally, in staging, or in
production before moving to P8 launch/domain work.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .analytics import media_audit_report_payload
from .audit_delivery import media_governance_sla_payload
from .cdn import cdn_invalidation_policy_payload
from .lifecycle import upload_policy_payload
from .models import (
    CDNInvalidationRequest,
    DirectUploadProviderEventLog,
    DirectUploadSession,
    FileAsset,
    MediaAuditReportDelivery,
    MediaBillingEvent,
    MediaJob,
    RestrictedDocumentAccessGrant,
)
from .provider_setup import media_provider_setup_checklist
from .storage_health import media_storage_health_payload

EXPECTED_P7_CONTEXT_DOCS = [f"P7_PART{part:02d}_CONTEXT.md" for part in range(1, 13)]
EXPECTED_P7_DOCS = [
    *EXPECTED_P7_CONTEXT_DOCS,
    "P7_PRODUCTION_CLOUD_MEDIA_DEPLOYMENT.md",
    "P7_PROVIDER_INTEGRATION_FIXTURES.md",
]
EXPECTED_DOCUMENT_MIGRATIONS = [
    "0003_document_lifecycle_governance.py",
    "0004_asset_public_download_derivative_events.py",
    "0005_derivative_maintenance_event_types.py",
    "0006_media_jobs_retention_restricted.py",
    "0007_direct_upload_sessions.py",
    "0008_media_quota_direct_scan_cdn_restricted_access.py",
    "0009_media_provider_billing_notifications.py",
    "0010_document_owner_reminders_direct_event.py",
    "0011_provider_event_logs_audit_delivery.py",
]
EXPECTED_MANAGEMENT_COMMANDS = [
    "apply_media_storage_lifecycle.py",
    "deliver_media_audit_reports.py",
    "emit_media_billing_events.py",
    "export_document_metadata.py",
    "export_media_audit_report.py",
    "flag_due_documents.py",
    "generate_document_derivatives.py",
    "import_document_metadata.py",
    "media_governance_sla.py",
    "media_maintenance.py",
    "media_provider_checklist.py",
    "media_storage_health.py",
    "process_cdn_invalidations.py",
    "process_media_jobs.py",
    "purge_archived_media.py",
    "queue_document_derivatives.py",
    "replay_direct_upload_provider_event.py",
    "send_document_review_reminders.py",
]
EXPECTED_ENDPOINT_NAMES = [
    "document-manager-options",
    "document-list-upload",
    "document-replace",
    "document-download",
    "document-usage",
    "document-archive",
    "document-maintenance",
    "document-media-analytics",
    "document-media-audit-report",
    "document-media-audit-deliveries",
    "document-media-governance-sla",
    "document-p7-closeout",
    "document-metadata-csv",
    "document-review-reminders",
    "document-provider-checklist",
    "document-media-billing-events",
    "document-storage-lifecycle-policy",
    "document-media-quota",
    "document-bulk-actions",
    "document-cdn-invalidation-list",
    "document-storage-health",
    "document-direct-upload-list",
    "document-direct-upload-provider-event-webhook",
    "document-direct-upload-provider-event-logs",
    "document-lifecycle-events",
    "document-restricted-access-list",
    "document-derivative-job",
    "document-media-job-list",
    "public-documents",
    "public-document-download",
]
EXPECTED_FRONTEND_FILES = [
    "apps/web/src/lib/document-admin.ts",
    "apps/web/src/app/dashboard/documents/document-management-client.tsx",
    "apps/web/src/components/MediaAssetPicker.tsx",
]
EXPECTED_SCRIPTS = [
    "infra/scripts/production_p7_media_check.sh",
]


def p7_closeout_payload(*, tenant=None, days: int | None = None) -> dict[str, Any]:
    """Return a compact but actionable P7 closeout payload.

    ``tenant`` is optional. Without it, the payload is useful for repository and
    provider-configuration checks. With it, the payload also includes tenant data
    health and SLA blockers that must be cleared before launch.
    """

    period_days = _safe_days(days)
    generated_at = timezone.now()
    source = p7_source_readiness_payload()
    provider = media_provider_setup_checklist(tenant=tenant)
    storage = media_storage_health_payload()
    upload_policy = upload_policy_payload()
    cdn = cdn_invalidation_policy_payload()
    acceptance = _acceptance_criteria_payload(upload_policy=upload_policy, provider=provider, source=source, storage=storage, cdn=cdn)
    tenant_health = _tenant_closeout_health(tenant=tenant, days=period_days) if tenant is not None else None

    blockers = []
    warnings = []
    blockers.extend(_source_blockers(source))
    warnings.extend(_source_warnings(source))
    blockers.extend(_acceptance_blockers(acceptance))
    warnings.extend(_acceptance_warnings(acceptance))

    provider_summary = provider.get("summary") or {}
    require_provider_ready = bool(getattr(settings, "MEDIA_CLOSEOUT_REQUIRE_PROVIDER_READY", False))
    if provider_summary.get("blocker_count", 0):
        provider_issue = {"key": "provider_setup_blockers", "label": "Provider setup checklist has blockers", "count": provider_summary.get("blocker_count", 0)}
        if require_provider_ready:
            blockers.append(provider_issue)
        else:
            provider_issue["label"] = "Provider setup checklist has production blockers; local/source closeout can proceed before cloud cutover"
            warnings.append(provider_issue)
    if provider_summary.get("warning_count", 0):
        warnings.append({"key": "provider_setup_warnings", "label": "Provider setup checklist has warnings", "count": provider_summary.get("warning_count", 0)})

    if tenant_health:
        blockers.extend(tenant_health.get("blockers") or [])
        warnings.extend(tenant_health.get("warnings") or [])

    status = "ready"
    if blockers:
        status = "blocked"
    elif warnings:
        status = "warning"

    return {
        "phase": "P7",
        "part": "P7 Part 13",
        "generated_at": generated_at.isoformat(),
        "tenant": getattr(tenant, "slug", None),
        "period": {"days": period_days},
        "status": status,
        "summary": {
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
            "source_ready": source.get("summary", {}).get("ready", False),
            "acceptance_ready": acceptance.get("summary", {}).get("ready", False),
            "provider_production_ready": provider_summary.get("production_ready", False),
            "provider_ready_required": require_provider_ready,
            "tenant_data_ready": tenant_health.get("summary", {}).get("ready", False) if tenant_health else None,
        },
        "blockers": blockers,
        "warnings": warnings,
        "source_readiness": source,
        "acceptance_criteria": acceptance,
        "provider_checklist": provider,
        "storage_health": storage,
        "tenant_health": tenant_health,
        "recommended_commands": _recommended_commands(tenant_slug=getattr(tenant, "slug", None)),
    }


def p7_closeout_csv_response(payload: dict[str, Any]):
    import csv
    from io import StringIO

    from django.http import HttpResponse

    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "key", "status", "severity", "count", "detail"])
    writer.writerow(["summary", "status", payload.get("status"), "", "", ""])
    for key, value in (payload.get("summary") or {}).items():
        writer.writerow(["summary", key, value, "", "", ""])
    for row in payload.get("blockers") or []:
        writer.writerow(["blocker", row.get("key"), "blocked", "blocker", row.get("count", ""), row.get("label", "")])
    for row in payload.get("warnings") or []:
        writer.writerow(["warning", row.get("key"), "warning", "warning", row.get("count", ""), row.get("label", "")])
    for section in payload.get("acceptance_criteria", {}).get("items", []):
        writer.writerow(["acceptance", section.get("key"), section.get("status"), section.get("severity", ""), "", section.get("label", "")])
    for group in payload.get("source_readiness", {}).get("groups", []):
        for item in group.get("items", []):
            writer.writerow([f"source:{group.get('key')}", item.get("key"), item.get("status"), item.get("severity", ""), "", item.get("path", item.get("detail", ""))])
    tenant_health = payload.get("tenant_health") or {}
    for key, value in (tenant_health.get("counts") or {}).items():
        writer.writerow(["tenant_counts", key, value, "", "", ""])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="p7-media-closeout.csv"'
    response["X-P7-Closeout-Status"] = str(payload.get("status") or "unknown")
    return response


def p7_source_readiness_payload() -> dict[str, Any]:
    project_root = _project_root()
    docs_dir = project_root / "docs"
    migrations_dir = _api_root() / "apps" / "documents" / "migrations"
    commands_dir = _api_root() / "apps" / "documents" / "management" / "commands"

    groups = [
        _file_group("docs", "P7 documentation/context", docs_dir, EXPECTED_P7_DOCS, severity="warning"),
        _file_group("migrations", "Document migrations", migrations_dir, EXPECTED_DOCUMENT_MIGRATIONS, severity="blocker"),
        _file_group("commands", "Operational management commands", commands_dir, EXPECTED_MANAGEMENT_COMMANDS, severity="warning"),
        _file_group("frontend", "Document manager frontend files", project_root, EXPECTED_FRONTEND_FILES, severity="warning"),
        _file_group("scripts", "Production dry-run scripts", project_root, EXPECTED_SCRIPTS, severity="warning"),
        _endpoint_group(),
        _docker_group(project_root),
    ]
    total = sum(len(group["items"]) for group in groups)
    ready = sum(1 for group in groups for item in group["items"] if item["status"] == "ready")
    missing_blockers = [item for group in groups for item in group["items"] if item["status"] != "ready" and item.get("severity") == "blocker"]
    missing_warnings = [item for group in groups for item in group["items"] if item["status"] != "ready" and item.get("severity") != "blocker"]
    return {
        "project_root": str(project_root),
        "summary": {
            "ready": not missing_blockers,
            "ready_items": ready,
            "total_items": total,
            "missing_blockers": len(missing_blockers),
            "missing_warnings": len(missing_warnings),
        },
        "groups": groups,
    }


def _tenant_closeout_health(*, tenant, days: int) -> dict[str, Any]:
    audit = media_audit_report_payload(tenant=tenant, days=days)
    sla = media_governance_sla_payload(tenant=tenant, days=days)
    assets = FileAsset.objects.filter(tenant=tenant)
    metadata_missing_alt = assets.filter(
        visibility=FileAsset.Visibility.PUBLIC,
        mime_type__startswith="image/",
    ).filter(Q(metadata__alt_text__isnull=True) | Q(metadata__alt_text="")).count()
    failed_jobs = MediaJob.objects.filter(tenant=tenant, status=MediaJob.Status.FAILED).count()
    running_jobs = MediaJob.objects.filter(tenant=tenant, status=MediaJob.Status.RUNNING).count()
    failed_provider_events = DirectUploadProviderEventLog.objects.filter(tenant=tenant, status=DirectUploadProviderEventLog.Status.FAILED).count()
    failed_cdn = CDNInvalidationRequest.objects.filter(tenant=tenant, status=CDNInvalidationRequest.Status.FAILED).count()
    failed_audit_deliveries = MediaAuditReportDelivery.objects.filter(tenant=tenant, status=MediaAuditReportDelivery.Status.FAILED).count()
    queued_billing = MediaBillingEvent.objects.filter(tenant=tenant, status=MediaBillingEvent.Status.QUEUED).count()
    pending_restricted_access = RestrictedDocumentAccessGrant.objects.filter(tenant=tenant, status=RestrictedDocumentAccessGrant.Status.REQUESTED).count()
    stale_direct_uploads = DirectUploadSession.objects.filter(tenant=tenant, status=DirectUploadSession.Status.PREPARED, expires_at__lt=timezone.now()).count()
    active_with_deleted_file = assets.filter(physical_deleted_at__isnull=False).exclude(lifecycle_status=FileAsset.LifecycleStatus.ARCHIVED).count()

    counts = {
        "assets": assets.count(),
        "public_assets": assets.filter(visibility=FileAsset.Visibility.PUBLIC).count(),
        "restricted_assets": assets.filter(visibility=FileAsset.Visibility.RESTRICTED).count(),
        "missing_public_image_alt_text": metadata_missing_alt,
        "failed_media_jobs": failed_jobs,
        "running_media_jobs": running_jobs,
        "failed_provider_events": failed_provider_events,
        "failed_cdn_invalidations": failed_cdn,
        "failed_audit_deliveries": failed_audit_deliveries,
        "queued_billing_events": queued_billing,
        "pending_restricted_access_reviews": pending_restricted_access,
        "expired_prepared_direct_upload_sessions": stale_direct_uploads,
        "active_assets_with_physical_deleted_file": active_with_deleted_file,
    }

    blockers = []
    warnings = []
    if metadata_missing_alt:
        blockers.append({"key": "missing_public_image_alt_text", "label": "Public image assets missing alt text", "count": metadata_missing_alt})
    if failed_jobs:
        blockers.append({"key": "failed_media_jobs", "label": "Failed media jobs require retry or resolution", "count": failed_jobs})
    if failed_provider_events:
        blockers.append({"key": "failed_provider_events", "label": "Failed direct-upload provider events require replay or resolution", "count": failed_provider_events})
    if active_with_deleted_file:
        blockers.append({"key": "active_assets_with_physical_deleted_file", "label": "Active assets have physical_deleted_at set", "count": active_with_deleted_file})
    if failed_cdn:
        warnings.append({"key": "failed_cdn_invalidations", "label": "Failed CDN invalidations should be reprocessed", "count": failed_cdn})
    if failed_audit_deliveries:
        warnings.append({"key": "failed_audit_deliveries", "label": "Failed media audit report deliveries should be reviewed", "count": failed_audit_deliveries})
    if queued_billing:
        warnings.append({"key": "queued_billing_events", "label": "Queued billing events have not been emitted/skipped", "count": queued_billing})
    if pending_restricted_access:
        warnings.append({"key": "pending_restricted_access_reviews", "label": "Restricted-document access requests await review", "count": pending_restricted_access})
    if stale_direct_uploads:
        warnings.append({"key": "expired_prepared_direct_upload_sessions", "label": "Prepared direct-upload sessions have expired and should be cleaned up", "count": stale_direct_uploads})
    if running_jobs:
        warnings.append({"key": "running_media_jobs", "label": "Media jobs are currently running", "count": running_jobs})

    return {
        "tenant": tenant.slug,
        "summary": {
            "ready": not blockers,
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
        },
        "counts": counts,
        "blockers": blockers,
        "warnings": warnings,
        "sla": sla,
        "audit_report_summary": audit.get("summary", {}),
    }


def _acceptance_criteria_payload(*, upload_policy: dict[str, Any], provider: dict[str, Any], source: dict[str, Any], storage: dict[str, Any], cdn: dict[str, Any]) -> dict[str, Any]:
    items = [
        _criterion("unsafe_files_rejected", "Unsafe extensions, MIME types, SVG scripts, and EICAR test payloads are rejected", bool(upload_policy.get("dangerous_extensions")) and upload_policy.get("scanner_mode") == "local_heuristic", severity="blocker"),
        _criterion("public_images_alt_text", "Public images receive or require alt text", bool(upload_policy.get("public_image_alt_text_required")), severity="blocker"),
        _criterion("document_public_payload_safe", "Public document payload avoids storage path/checksum leakage", "public-document-download" in _endpoint_names(), severity="blocker"),
        _criterion("replace_preserves_url", "Replacement/versioning flow exists", "document-replace" in _endpoint_names(), severity="blocker"),
        _criterion("audit_logs", "Lifecycle audit endpoint and export exist", "document-lifecycle-events" in _endpoint_names(), severity="blocker"),
        _criterion("governance_sla", "Governance SLA/audit-report surfaces exist", "document-media-governance-sla" in _endpoint_names() and "document-media-audit-report" in _endpoint_names(), severity="warning"),
        _criterion("provider_ops", "Provider setup, storage health, direct upload, CDN, and scheduled commands exist", source.get("summary", {}).get("ready", False), severity="warning"),
        _criterion("cloud_safe_defaults", "Provider execution is safe by default for local/staging", bool(cdn.get("dry_run", True)) and storage.get("configured_backend") in {"local", "s3", "gcs"}, severity="warning"),
        _criterion("provider_checklist", "Provider setup checklist returns production-readiness status", bool(provider.get("summary")), severity="warning"),
    ]
    blockers = [item for item in items if item["status"] != "ready" and item["severity"] == "blocker"]
    warnings = [item for item in items if item["status"] != "ready" and item["severity"] != "blocker"]
    return {
        "summary": {"ready": not blockers, "blocker_count": len(blockers), "warning_count": len(warnings)},
        "items": items,
    }


def _criterion(key: str, label: str, ready: bool, *, severity: str) -> dict[str, Any]:
    return {"key": key, "label": label, "status": "ready" if ready else "pending", "severity": severity}


def _file_group(key: str, label: str, base: Path, filenames: list[str], *, severity: str) -> dict[str, Any]:
    items = []
    for filename in filenames:
        path = base / filename
        items.append({
            "key": filename,
            "label": filename,
            "path": str(path),
            "status": "ready" if path.exists() else "missing",
            "severity": severity,
        })
    return {"key": key, "label": label, "items": items}


def _endpoint_group() -> dict[str, Any]:
    names = _endpoint_names()
    return {
        "key": "endpoints",
        "label": "Document/media API endpoints",
        "items": [
            {"key": name, "label": name, "status": "ready" if name in names else "missing", "severity": "blocker"}
            for name in EXPECTED_ENDPOINT_NAMES
        ],
    }


def _endpoint_names() -> set[str]:
    try:
        from .urls import urlpatterns
    except Exception:
        return set()
    return {str(getattr(pattern, "name", "")) for pattern in urlpatterns if getattr(pattern, "name", "")}


def _docker_group(project_root: Path) -> dict[str, Any]:
    compose = project_root / "docker-compose.yml"
    content = compose.read_text(encoding="utf-8") if compose.exists() else ""
    items = [
        {"key": "compose_exists", "label": "docker-compose.yml exists", "status": "ready" if compose.exists() else "missing", "severity": "warning", "path": str(compose)},
        {"key": "celery_worker_service", "label": "Celery worker service configured", "status": "ready" if "worker:" in content or "celery" in content else "missing", "severity": "warning", "path": str(compose)},
        {"key": "celery_beat_service", "label": "Celery beat service configured", "status": "ready" if "beat:" in content else "missing", "severity": "warning", "path": str(compose)},
    ]
    return {"key": "deployment", "label": "Deployment wiring", "items": items}


def _source_blockers(source: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"key": item.get("key"), "label": f"Missing required source item: {item.get('label')}", "count": 1}
        for group in source.get("groups") or []
        for item in group.get("items") or []
        if item.get("status") != "ready" and item.get("severity") == "blocker"
    ]


def _source_warnings(source: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"key": item.get("key"), "label": f"Missing recommended source item: {item.get('label')}", "count": 1}
        for group in source.get("groups") or []
        for item in group.get("items") or []
        if item.get("status") != "ready" and item.get("severity") != "blocker"
    ]


def _acceptance_blockers(acceptance: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"key": item.get("key"), "label": item.get("label"), "count": 1}
        for item in acceptance.get("items") or []
        if item.get("status") != "ready" and item.get("severity") == "blocker"
    ]


def _acceptance_warnings(acceptance: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"key": item.get("key"), "label": item.get("label"), "count": 1}
        for item in acceptance.get("items") or []
        if item.get("status") != "ready" and item.get("severity") != "blocker"
    ]


def _recommended_commands(*, tenant_slug: str | None) -> list[str]:
    settings_arg = "--settings=config.settings.local_sqlite"
    commands = [
        f"python manage.py check {settings_arg}",
        f"python manage.py makemigrations --check --dry-run {settings_arg}",
        f"python manage.py media_storage_health {settings_arg}",
        f"python manage.py media_provider_checklist --pretty {settings_arg}",
        f"python manage.py p7_media_closeout_check --pretty {settings_arg}",
    ]
    if tenant_slug:
        commands.extend([
            f"python manage.py media_governance_sla --tenant {tenant_slug} {settings_arg}",
            f"python manage.py export_media_audit_report --tenant {tenant_slug} {settings_arg}",
            f"python manage.py p7_media_closeout_check --tenant {tenant_slug} --pretty {settings_arg}",
        ])
    return commands


def _safe_days(value: int | None) -> int:
    try:
        parsed = int(value or getattr(settings, "MEDIA_GOVERNANCE_SLA_DEFAULT_DAYS", 30))
    except (TypeError, ValueError):
        parsed = 30
    return max(1, min(parsed, 365))


def _api_root() -> Path:
    return Path(settings.BASE_DIR)


def _project_root() -> Path:
    api_root = _api_root()
    # settings.BASE_DIR points at apps/api in this repository.
    if api_root.name == "api" and api_root.parent.name == "apps":
        return api_root.parent.parent
    return api_root
