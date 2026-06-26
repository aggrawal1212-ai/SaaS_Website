"""Provider health checks for media storage and delivery.

These checks deliberately avoid making network calls unless the optional SDKs
are available and credentials are configured. The payload is still concrete
and actionable for deployment readiness screens and smoke tests.
"""
from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone

from .models import FileAsset
from .services import configured_media_storage_backend, storage_write_policy_payload
from .storage_urls import storage_url_policy_payload
from .cdn import cdn_invalidation_policy_payload
from .storage_lifecycle import storage_lifecycle_policy_payload
from .billing import billing_policy_payload


def media_storage_health_payload() -> dict[str, Any]:
    backend = configured_media_storage_backend()
    provider_checks = {
        FileAsset.StorageBackend.LOCAL: _local_health(),
        FileAsset.StorageBackend.S3: _s3_health(),
        FileAsset.StorageBackend.GCS: _gcs_health(),
    }
    selected = provider_checks.get(backend, provider_checks[FileAsset.StorageBackend.LOCAL])
    blockers = []
    warnings = []
    if selected["status"] != "ready":
        blockers.extend(selected.get("blockers") or [])
    for key, payload in provider_checks.items():
        if key != backend and payload.get("status") not in {"ready", "not_configured"}:
            warnings.append({"provider": key, "status": payload.get("status"), "blockers": payload.get("blockers") or []})
    return {
        "generated_at": timezone.now().isoformat(),
        "configured_backend": backend,
        "status": "ready" if not blockers else "blocked",
        "blockers": blockers,
        "warnings": warnings,
        "write_storage": storage_write_policy_payload(),
        "delivery": storage_url_policy_payload(),
        "providers": provider_checks,
        "direct_uploads": direct_upload_policy_payload(),
        "cdn_invalidation": cdn_invalidation_policy_payload(),
        "storage_lifecycle": storage_lifecycle_policy_payload(),
        "billing_hooks": billing_policy_payload(),
    }


def direct_upload_policy_payload() -> dict[str, Any]:
    provider = configured_media_storage_backend()
    enabled = bool(getattr(settings, "MEDIA_DIRECT_UPLOADS_ENABLED", False))
    max_size = int(getattr(settings, "MEDIA_DIRECT_UPLOAD_MAX_BYTES", 100 * 1024 * 1024))
    return {
        "enabled": enabled,
        "configured_provider": provider,
        "supported_providers": [FileAsset.StorageBackend.S3, FileAsset.StorageBackend.GCS],
        "local_supported": False,
        "max_size_bytes": max_size,
        "ttl_seconds": int(getattr(settings, "MEDIA_DIRECT_UPLOAD_TTL_SECONDS", 900)),
        "require_object_exists": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS", True)),
        "require_clean_scan": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN", False)),
        "scan_callback_configured": bool(getattr(settings, "MEDIA_SCAN_CALLBACK_SHARED_SECRET", "")),
        "status": _direct_upload_status(enabled=enabled, provider=provider),
    }


def _direct_upload_status(*, enabled: bool, provider: str) -> str:
    if not enabled:
        return "disabled"
    if provider == FileAsset.StorageBackend.LOCAL:
        return "unsupported_for_local_storage"
    if provider == FileAsset.StorageBackend.S3:
        return _s3_health().get("direct_upload_status", "not_ready")
    if provider == FileAsset.StorageBackend.GCS:
        return _gcs_health().get("direct_upload_status", "not_ready")
    return "unsupported_provider"


def _local_health() -> dict[str, Any]:
    writable = False
    error = ""
    probe_path = "health/media_storage_probe.txt"
    try:
        saved = default_storage.save(probe_path, _Content(b"ok"))
        writable = default_storage.exists(saved)
        try:
            default_storage.delete(saved)
        except Exception:
            pass
    except Exception as exc:  # pragma: no cover - storage backend dependent
        error = str(exc)[:200]
    blockers = [] if writable else ["default_storage_write_failed"]
    return {
        "provider": FileAsset.StorageBackend.LOCAL,
        "status": "ready" if writable else "blocked",
        "default_storage_class": default_storage.__class__.__name__,
        "writable": writable,
        "blockers": blockers,
        "error": error,
        "direct_upload_status": "unsupported_for_local_storage",
    }


def _s3_health() -> dict[str, Any]:
    bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
    region = getattr(settings, "MEDIA_S3_REGION", "") or getattr(settings, "AWS_S3_REGION_NAME", "")
    if not bucket:
        return {"provider": FileAsset.StorageBackend.S3, "status": "not_configured", "bucket_configured": False, "region": region, "blockers": ["bucket_missing"], "direct_upload_status": "bucket_missing"}
    try:
        import boto3  # noqa: F401
    except Exception:
        return {"provider": FileAsset.StorageBackend.S3, "status": "sdk_missing", "bucket_configured": True, "bucket": bucket, "region": region, "blockers": ["boto3_missing"], "direct_upload_status": "sdk_missing"}
    return {"provider": FileAsset.StorageBackend.S3, "status": "ready", "bucket_configured": True, "bucket": bucket, "region": region, "blockers": [], "direct_upload_status": "ready"}


def _gcs_health() -> dict[str, Any]:
    bucket = getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")
    if not bucket:
        return {"provider": FileAsset.StorageBackend.GCS, "status": "not_configured", "bucket_configured": False, "blockers": ["bucket_missing"], "direct_upload_status": "bucket_missing"}
    try:
        import google.cloud.storage  # noqa: F401
    except Exception:
        return {"provider": FileAsset.StorageBackend.GCS, "status": "sdk_missing", "bucket_configured": True, "bucket": bucket, "blockers": ["google_cloud_storage_missing"], "direct_upload_status": "sdk_missing"}
    return {"provider": FileAsset.StorageBackend.GCS, "status": "ready", "bucket_configured": True, "bucket": bucket, "blockers": [], "direct_upload_status": "ready"}


class _Content:
    def __init__(self, data: bytes):
        self.data = data

    def chunks(self):
        yield self.data
