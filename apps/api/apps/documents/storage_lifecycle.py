"""Cloud object-storage lifecycle policy builder/applier for media files."""
from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils import timezone

from .models import DocumentLifecycleEvent, FileAsset
from .services import configured_media_storage_backend, create_lifecycle_event


def storage_lifecycle_policy_payload() -> dict[str, Any]:
    backend = configured_media_storage_backend()
    archive_days = int(getattr(settings, "MEDIA_ARCHIVE_RETENTION_DAYS", 90))
    abort_days = int(getattr(settings, "MEDIA_DIRECT_UPLOAD_ABORT_DAYS", 7))
    prefix = getattr(settings, "MEDIA_STORAGE_LIFECYCLE_PREFIX", "tenants/") or "tenants/"
    dry_run = bool(getattr(settings, "MEDIA_STORAGE_LIFECYCLE_DRY_RUN", True))
    return {
        "generated_at": timezone.now().isoformat(),
        "backend": backend,
        "dry_run": dry_run,
        "prefix": prefix,
        "archive_retention_days": archive_days,
        "direct_upload_abort_days": abort_days,
        "supported_backends": [FileAsset.StorageBackend.S3, FileAsset.StorageBackend.GCS],
        "status": _policy_status(backend),
        "s3_lifecycle_configuration": _s3_lifecycle_configuration(prefix=prefix, archive_days=archive_days, abort_days=abort_days),
        "gcs_lifecycle_rules": _gcs_lifecycle_rules(prefix=prefix, archive_days=archive_days, abort_days=abort_days),
        "note": "Local storage is governed by purge_archived_media; cloud storage lifecycle rules must be applied by credentials with bucket-admin rights.",
    }


def apply_storage_lifecycle_policy(*, force: bool = False, actor=None) -> dict[str, Any]:
    policy = storage_lifecycle_policy_payload()
    backend = policy["backend"]
    if policy["dry_run"] and not force:
        return {"applied": False, "dry_run": True, "policy": policy}
    if backend == FileAsset.StorageBackend.S3:
        result = _apply_s3_policy(policy)
    elif backend == FileAsset.StorageBackend.GCS:
        result = _apply_gcs_policy(policy)
    else:
        result = {"applied": False, "status": "unsupported_for_local_storage", "policy": policy}
    # Store an event on recent public/private media so tenant audit trails show
    # this operations change without needing a separate global audit table.
    for asset in FileAsset.objects.exclude(tenant__isnull=True).order_by("-updated_at")[:20]:
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.STORAGE_LIFECYCLE_APPLIED,
            actor=actor,
            after={"backend": backend, "applied": result.get("applied"), "dry_run": result.get("dry_run", False)},
            note="Cloud media storage lifecycle policy checked/applied.",
        )
    return result


def _policy_status(backend: str) -> str:
    if backend == FileAsset.StorageBackend.LOCAL:
        return "local_command_only"
    if backend == FileAsset.StorageBackend.S3:
        bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
        return "ready" if bucket else "bucket_missing"
    if backend == FileAsset.StorageBackend.GCS:
        bucket = getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")
        return "ready" if bucket else "bucket_missing"
    return "unsupported_backend"


def _s3_lifecycle_configuration(*, prefix: str, archive_days: int, abort_days: int) -> dict[str, Any]:
    return {
        "Rules": [
            {
                "ID": "media-archived-delete-after-retention",
                "Status": "Enabled",
                "Filter": {"Prefix": prefix},
                "Expiration": {"Days": max(1, archive_days)},
                "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": max(1, abort_days)},
            }
        ]
    }


def _gcs_lifecycle_rules(*, prefix: str, archive_days: int, abort_days: int) -> list[dict[str, Any]]:
    return [
        {
            "action": {"type": "Delete"},
            "condition": {"age": max(1, archive_days), "matchesPrefix": [prefix]},
        },
        {
            "action": {"type": "AbortIncompleteMultipartUpload"},
            "condition": {"age": max(1, abort_days), "matchesPrefix": [prefix]},
        },
    ]


def _apply_s3_policy(policy: dict[str, Any]) -> dict[str, Any]:
    bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
    if not bucket:
        return {"applied": False, "status": "bucket_missing", "policy": policy}
    try:
        import boto3
    except Exception:
        return {"applied": False, "status": "boto3_missing", "policy": policy}
    client_kwargs: dict[str, Any] = {}
    region = getattr(settings, "MEDIA_S3_REGION", "") or getattr(settings, "AWS_S3_REGION_NAME", "")
    if region:
        client_kwargs["region_name"] = region
    client = boto3.client("s3", **client_kwargs)
    response = client.put_bucket_lifecycle_configuration(
        Bucket=bucket,
        LifecycleConfiguration=policy["s3_lifecycle_configuration"],
    )
    return {"applied": True, "backend": FileAsset.StorageBackend.S3, "bucket": bucket, "response": response, "policy": policy}


def _apply_gcs_policy(policy: dict[str, Any]) -> dict[str, Any]:
    bucket_name = getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")
    if not bucket_name:
        return {"applied": False, "status": "bucket_missing", "policy": policy}
    try:
        from google.cloud import storage
    except Exception:
        return {"applied": False, "status": "google_cloud_storage_missing", "policy": policy}
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    bucket.reload()
    existing = list(bucket.lifecycle_rules or [])
    # The JSON API accepts lifecycle rules as dictionaries. Merge rather than
    # replacing unrelated manually-managed rules.
    for rule in policy["gcs_lifecycle_rules"]:
        if rule not in existing:
            existing.append(rule)
    bucket.lifecycle_rules = existing
    bucket.patch()
    return {"applied": True, "backend": FileAsset.StorageBackend.GCS, "bucket": bucket_name, "rule_count": len(existing), "policy": policy}
