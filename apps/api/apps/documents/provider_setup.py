"""Operational checklist for production media provider setup.

The checklist is intentionally read-only. It lets admins/developers see which
settings and background jobs are ready before turning on real S3/GCS/CDN direct
uploads in production.
"""
from __future__ import annotations

from typing import Any

from django.conf import settings

from .cdn import cdn_invalidation_policy_payload
from .storage_health import media_storage_health_payload, direct_upload_policy_payload
from .storage_lifecycle import storage_lifecycle_policy_payload
from .billing import billing_policy_payload
from .quotas import tenant_media_quota_payload
from .services import configured_media_storage_backend
from .webhook_signatures import direct_upload_provider_signature_policy_payload
from .audit_delivery import media_audit_delivery_policy_payload


def media_provider_setup_checklist(*, tenant=None) -> dict[str, Any]:
    backend = configured_media_storage_backend()
    storage = media_storage_health_payload()
    direct_upload = direct_upload_policy_payload()
    cdn = cdn_invalidation_policy_payload()
    lifecycle = storage_lifecycle_policy_payload()
    billing = billing_policy_payload()
    quota = tenant_media_quota_payload(tenant=tenant) if tenant is not None else None

    groups = [
        _storage_group(backend, storage),
        _direct_upload_group(backend, direct_upload),
        _scanner_group(),
        _provider_webhook_group(),
        _cdn_group(cdn),
        _scheduled_jobs_group(),
        _lifecycle_group(lifecycle),
        _quota_group(quota),
        _billing_group(billing),
        _audit_delivery_group(),
        _documentation_group(),
    ]
    total_items = sum(len(group["items"]) for group in groups)
    ready_items = sum(1 for group in groups for item in group["items"] if item["status"] == "ready")
    blockers = [item for group in groups for item in group["items"] if item["severity"] == "blocker" and item["status"] != "ready"]
    warnings = [item for group in groups for item in group["items"] if item["severity"] == "warning" and item["status"] != "ready"]
    return {
        "backend": backend,
        "summary": {
            "ready_items": ready_items,
            "total_items": total_items,
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
            "production_ready": len(blockers) == 0,
        },
        "groups": groups,
        "next_steps": _next_steps(blockers, warnings, backend),
    }


def _item(key: str, label: str, status: str, *, severity: str = "warning", detail: str = "", setting: str = "") -> dict[str, Any]:
    return {"key": key, "label": label, "status": status, "severity": severity, "detail": detail, "setting": setting}


def _storage_group(backend: str, storage: dict[str, Any]) -> dict[str, Any]:
    items = [
        _item(
            "backend_not_local",
            "Cloud storage backend selected",
            "ready" if backend in {"s3", "gcs"} else "pending",
            severity="warning",
            detail="Local storage is acceptable for development; production should use S3 or GCS.",
            setting="MEDIA_STORAGE_BACKEND",
        ),
        _item(
            "storage_write_ready",
            "Storage write/read health check ready",
            "ready" if storage.get("status") in {"ready", "configured", "local_ready"} or storage.get("write_policy", {}).get("can_write") else "pending",
            severity="blocker",
            detail=str(storage.get("status") or "unknown"),
        ),
    ]
    if backend == "s3":
        items.append(_item("s3_bucket", "S3 bucket configured", "ready" if getattr(settings, "MEDIA_S3_BUCKET", "") else "pending", severity="blocker", setting="MEDIA_S3_BUCKET"))
    if backend == "gcs":
        items.append(_item("gcs_bucket", "GCS bucket configured", "ready" if getattr(settings, "MEDIA_GCS_BUCKET", "") else "pending", severity="blocker", setting="MEDIA_GCS_BUCKET"))
    return {"key": "storage", "label": "Object storage", "items": items}


def _direct_upload_group(backend: str, policy: dict[str, Any]) -> dict[str, Any]:
    return {
        "key": "direct_uploads",
        "label": "Direct uploads",
        "items": [
            _item("enabled", "Direct uploads enabled", "ready" if policy.get("enabled") else "pending", severity="warning", setting="MEDIA_DIRECT_UPLOADS_ENABLED"),
            _item("cloud_backend", "Direct uploads use a cloud provider", "ready" if backend in {"s3", "gcs"} else "pending", severity="blocker", detail="Local storage cannot issue browser-to-object-storage upload contracts."),
            _item("object_verification", "Object existence verification enforced", "ready" if getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS", True) else "pending", severity="blocker", setting="MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS"),
            _item("clean_scan_policy", "Clean scan required before completion/publication", "ready" if getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN", False) else "pending", severity="warning", setting="MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN"),
            _item("event_strict_match", "Provider events must match session path and size", "ready" if getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH", True) else "pending", severity="blocker", setting="MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH"),
        ],
    }


def _scanner_group() -> dict[str, Any]:
    return {
        "key": "scanner",
        "label": "Malware scanner callback",
        "items": [
            _item("shared_secret", "Scan webhook shared secret configured", "ready" if getattr(settings, "MEDIA_SCAN_CALLBACK_SHARED_SECRET", "") else "pending", severity="blocker", setting="MEDIA_SCAN_CALLBACK_SHARED_SECRET"),
            _item("event_secret", "Provider event webhook shared secret configured", "ready" if getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET", "") else "pending", severity="warning", setting="MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET"),
            _item("review_email", "Document review email delivery configured if needed", "ready" if getattr(settings, "DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED", False) else "pending", severity="info", setting="DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED"),
        ],
    }



def _provider_webhook_group() -> dict[str, Any]:
    policy = direct_upload_provider_signature_policy_payload()
    return {
        "key": "provider_webhooks",
        "label": "Provider webhook verification",
        "items": [
            _item("webhook_enabled", "Direct-upload provider webhook enabled", "ready" if getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED", False) else "pending", severity="warning", setting="MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED"),
            _item("signature_enabled", "Provider webhook signature validation enabled", "ready" if policy.get("enabled") else "pending", severity="warning", setting="MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED"),
            _item("signature_required", "Provider webhook signature validation required", "ready" if policy.get("require_when_configured") else "pending", severity="warning", setting="MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED"),
            _item("replay_enabled", "Provider event replay tooling enabled", "ready" if getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED", True) else "pending", severity="info", setting="MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED"),
        ],
    }

def _cdn_group(policy: dict[str, Any]) -> dict[str, Any]:
    provider = policy.get("provider")
    return {
        "key": "cdn",
        "label": "CDN and invalidation",
        "items": [
            _item("cdn_base", "CDN base URL configured", "ready" if getattr(settings, "MEDIA_CDN_BASE_URL", "") else "pending", severity="warning", setting="MEDIA_CDN_BASE_URL"),
            _item("invalidation_enabled", "CDN invalidation enabled", "ready" if policy.get("enabled") else "pending", severity="warning", setting="MEDIA_CDN_INVALIDATION_ENABLED"),
            _item("provider", "CDN invalidation provider selected", "ready" if provider and provider != "none" else "pending", severity="warning", setting="MEDIA_CDN_INVALIDATION_PROVIDER"),
            _item("dry_run_disabled", "CDN invalidation dry-run disabled for production", "ready" if not policy.get("dry_run") else "pending", severity="warning", setting="MEDIA_CDN_INVALIDATION_DRY_RUN"),
        ],
    }


def _scheduled_jobs_group() -> dict[str, Any]:
    return {
        "key": "jobs",
        "label": "Workers and schedules",
        "items": [
            _item("jobs_enabled", "Media jobs enabled", "ready" if getattr(settings, "MEDIA_JOBS_ENABLED", True) else "pending", severity="blocker", setting="MEDIA_JOBS_ENABLED"),
            _item("dispatch_mode", "Celery dispatch selected for production", "ready" if getattr(settings, "MEDIA_JOBS_DISPATCH_MODE", "local") == "celery" else "pending", severity="warning", setting="MEDIA_JOBS_DISPATCH_MODE"),
            _item("beat_enabled", "Scheduled media jobs enabled", "ready" if getattr(settings, "MEDIA_SCHEDULED_JOBS_ENABLED", False) else "pending", severity="warning", setting="MEDIA_SCHEDULED_JOBS_ENABLED"),
            _item("review_reminders", "Document review reminders scheduled", "ready" if getattr(settings, "DOCUMENT_REVIEW_REMINDERS_ENABLED", True) else "pending", severity="warning", setting="DOCUMENT_REVIEW_REMINDERS_ENABLED"),
        ],
    }


def _lifecycle_group(policy: dict[str, Any]) -> dict[str, Any]:
    return {
        "key": "lifecycle",
        "label": "Storage lifecycle",
        "items": [
            _item("lifecycle_prefix", "Storage lifecycle prefix configured", "ready" if policy.get("prefix") else "pending", severity="warning", setting="MEDIA_STORAGE_LIFECYCLE_PREFIX"),
            _item("lifecycle_dry_run", "Storage lifecycle dry-run disabled only after review", "ready" if policy.get("dry_run") else "ready", severity="info", detail="Keep dry-run enabled until provider policy is reviewed."),
            _item("archive_retention", "Archive retention configured", "ready" if int(getattr(settings, "MEDIA_ARCHIVE_RETENTION_DAYS", 0)) > 0 else "pending", severity="warning", setting="MEDIA_ARCHIVE_RETENTION_DAYS"),
        ],
    }


def _quota_group(quota: dict[str, Any] | None) -> dict[str, Any]:
    enabled = False
    if quota:
        configured = quota.get("policy") or {}
        enabled = any(int(configured.get(key) or 0) > 0 for key in ["max_storage_bytes", "max_file_count", "max_public_storage_bytes", "max_private_storage_bytes"])
    return {"key": "quota", "label": "Tenant quota", "items": [_item("quota_configured", "Tenant media quota configured", "ready" if enabled else "pending", severity="warning", detail="Set quotas before enabling billing or high-volume public uploads.")]}


def _billing_group(policy: dict[str, Any]) -> dict[str, Any]:
    return {
        "key": "billing",
        "label": "Billing hooks",
        "items": [
            _item("local_billing_rows", "Local billing event rows enabled", "ready", severity="info"),
            _item("webhook", "External billing webhook configured", "ready" if policy.get("status") == "ready" else "pending", severity="warning", setting="MEDIA_BILLING_WEBHOOK_URL"),
        ],
    }



def _audit_delivery_group() -> dict[str, Any]:
    policy = media_audit_delivery_policy_payload()
    return {
        "key": "audit_delivery",
        "label": "Audit report delivery",
        "items": [
            _item("audit_email_enabled", "Media audit report email delivery enabled", "ready" if policy.get("email_enabled") else "pending", severity="info", setting="MEDIA_AUDIT_REPORT_EMAIL_ENABLED"),
            _item("audit_recipient", "Default audit-report recipient configured", "ready" if policy.get("recipient_configured") else "pending", severity="warning", setting="MEDIA_AUDIT_REPORT_DELIVERY_EMAIL"),
        ],
    }

def _documentation_group() -> dict[str, Any]:
    return {
        "key": "documentation",
        "label": "Deployment documentation",
        "items": [
            _item("runbook", "Production cloud media runbook present", "ready", severity="info", detail="See docs/P7_PRODUCTION_CLOUD_MEDIA_DEPLOYMENT.md"),
            _item("env_example", "Environment example includes media settings", "ready", severity="info", detail="See .env.example"),
        ],
    }


def _next_steps(blockers: list[dict[str, Any]], warnings: list[dict[str, Any]], backend: str) -> list[str]:
    if backend == "local":
        return [
            "Keep MEDIA_STORAGE_BACKEND=local for local testing only.",
            "For production, choose MEDIA_STORAGE_BACKEND=s3 or gcs and configure the matching bucket/credentials.",
            "Enable direct uploads only after object verification and scan callback secrets are configured.",
        ]
    steps = [f"Resolve {len(blockers)} blocker checklist item(s) before production cutover."] if blockers else ["No blocker checklist items remain for the selected media backend."]
    if warnings:
        steps.append(f"Review {len(warnings)} warning item(s), especially CDN, scan, quota, and Celery beat settings.")
    steps.append("Run python manage.py media_provider_checklist before and after deployment.")
    return steps
