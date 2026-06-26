"""Direct-to-cloud upload preparation and completion boundary."""
from __future__ import annotations

import os
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .lifecycle import DANGEROUS_EXTENSIONS, DANGEROUS_MIME_TYPES, GENERIC_ALLOWED_MIME_TYPES, max_upload_bytes, normalize_public_asset_metadata, upload_policy_payload
from .models import DirectUploadSession, DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event, safe_storage_filename, configured_media_storage_backend
from .storage_health import media_storage_health_payload, direct_upload_policy_payload
from .quotas import check_upload_quota


def direct_upload_sessions_queryset(*, tenant):
    return DirectUploadSession.objects.filter(tenant=tenant).select_related("asset", "requested_by", "category").order_by("-created_at")


def prepare_direct_upload_session(
    *,
    tenant,
    actor,
    original_filename: str,
    mime_type: str,
    size_bytes: int,
    visibility: str,
    category=None,
    metadata: dict[str, Any] | None = None,
) -> DirectUploadSession:
    provider = configured_media_storage_backend()
    policy = direct_upload_policy_payload()
    ttl = int(getattr(settings, "MEDIA_DIRECT_UPLOAD_TTL_SECONDS", 900))
    expires_at = timezone.now() + timedelta(seconds=ttl)
    metadata = normalize_public_asset_metadata(
        metadata or {},
        original_filename=original_filename,
        mime_type=mime_type,
        visibility=visibility,
        purpose_label="direct upload document",
    )
    validation = validate_direct_upload_request(
        original_filename=original_filename,
        mime_type=mime_type,
        size_bytes=size_bytes,
        visibility=visibility,
    )
    metadata.update(validation)
    check_upload_quota(tenant=tenant, size_bytes=size_bytes, visibility=visibility, category=category, actor=actor)
    session = DirectUploadSession(
        tenant=tenant,
        requested_by=actor if getattr(actor, "is_authenticated", False) else None,
        provider=provider,
        status=DirectUploadSession.Status.PREPARED,
        original_filename=original_filename,
        mime_type=mime_type,
        size_bytes=size_bytes,
        visibility=visibility,
        category=category,
        metadata=metadata,
        policy=policy,
        expires_at=expires_at,
    )
    session.storage_path = _direct_upload_storage_path(session)
    if not policy.get("enabled"):
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "Direct uploads are disabled. Use the normal multipart upload endpoint."
    elif provider == FileAsset.StorageBackend.LOCAL:
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "Direct uploads are not supported for local storage. Use the normal multipart upload endpoint."
    elif provider == FileAsset.StorageBackend.S3:
        _prepare_s3_upload(session)
    elif provider == FileAsset.StorageBackend.GCS:
        _prepare_gcs_upload(session)
    else:
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "Direct uploads are not supported for the configured storage provider."
    session.save()
    return session


def validate_direct_upload_request(*, original_filename: str, mime_type: str, size_bytes: int, visibility: str) -> dict[str, Any]:
    filename = original_filename or "upload"
    extension = os.path.splitext(filename.lower())[1]
    mime = (mime_type or "").lower()
    size = int(size_bytes or 0)
    if visibility not in {choice for choice, _label in FileAsset.Visibility.choices}:
        raise ValidationError({"visibility": "Invalid document visibility."})
    if not filename.strip():
        raise ValidationError({"original_filename": "A filename is required."})
    if size <= 0:
        raise ValidationError({"size_bytes": "The file size must be greater than zero."})
    if size > int(getattr(settings, "MEDIA_DIRECT_UPLOAD_MAX_BYTES", 100 * 1024 * 1024)):
        raise ValidationError({"size_bytes": "The file exceeds the direct-upload size limit."})
    if size > max_upload_bytes(mime_type=mime):
        raise ValidationError({"size_bytes": "The file exceeds the configured media policy limit."})
    if extension in DANGEROUS_EXTENSIONS:
        raise ValidationError({"original_filename": "This file extension is not allowed for website media/documents."})
    if mime in DANGEROUS_MIME_TYPES:
        raise ValidationError({"mime_type": "This file type is not allowed for website media/documents."})
    if mime and mime not in GENERIC_ALLOWED_MIME_TYPES:
        if not (mime == "application/octet-stream" and extension == ".pdf"):
            raise ValidationError({"mime_type": "This file type is not allowed by the current upload policy."})
    return {
        "upload_policy": {
            **upload_policy_payload(mime_type=mime),
            "validated_mime_type": mime,
            "validated_extension": extension,
            "direct_upload": True,
        },
        "security_scan": {
            "status": "pending_provider_scan",
            "engine": "object_storage_upload_boundary",
            "message": "Provider-side malware scanning must run before publication in production.",
        },
    }


@transaction.atomic
def complete_direct_upload_session(session: DirectUploadSession, *, actor=None, require_exists: bool | None = None, require_clean_scan: bool | None = None) -> FileAsset:
    if session.status == DirectUploadSession.Status.COMPLETED and session.asset_id:
        return session.asset
    if session.expires_at <= timezone.now():
        session.status = DirectUploadSession.Status.EXPIRED
        session.save(update_fields=["status", "updated_at"])
        raise ValidationError({"detail": "This direct-upload session has expired."})
    if session.status != DirectUploadSession.Status.PREPARED:
        raise ValidationError({"detail": "This direct-upload session is not ready to complete.", "status": session.status})

    if require_exists is None:
        require_exists = bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS", True))
    verification = verify_direct_upload_object(session)
    if require_exists and not verification.get("exists"):
        raise ValidationError({"detail": "Uploaded object was not verified in storage.", "verification": verification})

    if require_clean_scan is None:
        require_clean_scan = bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN", False))
    if require_clean_scan and session.scan_status not in {"clean", "skipped"}:
        raise ValidationError({"detail": "Uploaded object has not passed malware scanning.", "scan_status": session.scan_status})

    check_upload_quota(
        tenant=session.tenant,
        size_bytes=session.object_size_bytes or session.size_bytes,
        visibility=session.visibility,
        category=session.category,
        actor=actor,
    )
    asset_metadata = session.metadata if isinstance(session.metadata, dict) else {}
    if session.provider_event_reference or session.provider_event_completed_at:
        asset_metadata = {
            **asset_metadata,
            "direct_upload_event": {
                "reference": session.provider_event_reference,
                "completed_at": session.provider_event_completed_at.isoformat() if session.provider_event_completed_at else None,
            },
        }
    asset = FileAsset.objects.create(
        tenant=session.tenant,
        category=session.category,
        uploaded_by=actor if getattr(actor, "is_authenticated", False) else session.requested_by,
        original_filename=session.original_filename,
        mime_type=session.mime_type,
        size_bytes=session.object_size_bytes or session.size_bytes,
        visibility=session.visibility,
        storage_backend=session.provider,
        storage_path=session.storage_path,
        checksum=session.object_checksum or "",
        metadata=asset_metadata,
    )
    session.asset = asset
    session.status = DirectUploadSession.Status.COMPLETED
    session.completed_at = timezone.now()
    session.save(update_fields=["asset", "status", "completed_at", "updated_at"])
    create_lifecycle_event(
        asset,
        DocumentLifecycleEvent.EventType.UPLOADED,
        actor=actor,
        after={
            "direct_upload_session_id": str(session.id),
            "storage_path": asset.storage_path,
            "provider": asset.storage_backend,
            "object_verified_at": session.object_verified_at.isoformat() if session.object_verified_at else None,
            "scan_status": session.scan_status,
        },
        note="Document metadata completed from direct-upload session.",
    )
    return asset


def verify_direct_upload_object(session: DirectUploadSession) -> dict[str, Any]:
    """Verify that the object expected from a direct upload exists in storage.

    Local storage uses Django default_storage. S3/GCS use optional SDK head
    calls when available. Failures are recorded on the session rather than
    hidden so completion can make an explicit policy decision.
    """

    payload: dict[str, Any] = {"provider": session.provider, "storage_path": session.storage_path, "exists": False, "status": "unknown"}
    try:
        if session.provider == FileAsset.StorageBackend.LOCAL:
            exists = bool(default_storage.exists(session.storage_path))
            payload.update({"exists": exists, "status": "verified" if exists else "missing"})
            if exists:
                try:
                    payload["size_bytes"] = int(default_storage.size(session.storage_path))
                except Exception:
                    payload["size_bytes"] = session.size_bytes
        elif session.provider == FileAsset.StorageBackend.S3:
            payload.update(_verify_s3_object(session))
        elif session.provider == FileAsset.StorageBackend.GCS:
            payload.update(_verify_gcs_object(session))
        else:
            payload["status"] = "unsupported_provider"
    except Exception as exc:  # pragma: no cover - backend/runtime dependent
        payload.update({"exists": False, "status": "verification_failed", "error": str(exc)[:500]})

    if payload.get("exists"):
        session.object_verified_at = timezone.now()
        session.object_size_bytes = int(payload.get("size_bytes") or session.size_bytes or 0)
        checksum = payload.get("checksum") or payload.get("etag") or ""
        session.object_checksum = str(checksum).strip('"')[:128]
        session.save(update_fields=["object_verified_at", "object_size_bytes", "object_checksum", "updated_at"])
        create_lifecycle_event_for_direct_session(session, DocumentLifecycleEvent.EventType.DIRECT_UPLOAD_VERIFIED, payload, note="Direct-upload object verified in storage.")
    else:
        session.error_message = payload.get("error") or payload.get("status") or "Object verification failed."
        session.save(update_fields=["error_message", "updated_at"])
    return payload


def record_direct_upload_scan_callback(session: DirectUploadSession, *, status: str, engine: str = "", reference: str = "", metadata: dict[str, Any] | None = None) -> DirectUploadSession:
    valid = {"pending", "clean", "suspicious", "infected", "failed", "skipped"}
    scan_status = (status or "").strip().lower()
    if scan_status not in valid:
        raise ValidationError({"scan_status": "Use pending, clean, suspicious, infected, failed, or skipped."})
    session.scan_status = scan_status
    session.scan_engine = (engine or "")[:80]
    session.scan_reference = (reference or "")[:160]
    session.scan_completed_at = timezone.now() if scan_status != "pending" else None
    current = session.metadata if isinstance(session.metadata, dict) else {}
    security = current.get("security_scan") if isinstance(current.get("security_scan"), dict) else {}
    security.update({
        "status": scan_status,
        "engine": session.scan_engine or security.get("engine"),
        "reference": session.scan_reference,
        "completed_at": session.scan_completed_at.isoformat() if session.scan_completed_at else None,
        "callback_metadata": metadata or {},
    })
    current["security_scan"] = security
    session.metadata = current
    if scan_status in {"infected", "suspicious", "failed"}:
        session.error_message = f"Malware scan status: {scan_status}"
    session.save(update_fields=["scan_status", "scan_engine", "scan_reference", "scan_completed_at", "metadata", "error_message", "updated_at"])
    if session.asset_id:
        asset = session.asset
        asset_metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        asset_metadata["security_scan"] = security
        asset.metadata = asset_metadata
        asset.save(update_fields=["metadata", "updated_at"])
    create_lifecycle_event_for_direct_session(session, DocumentLifecycleEvent.EventType.DIRECT_UPLOAD_SCAN, {"scan_status": scan_status, "engine": session.scan_engine, "reference": session.scan_reference, "metadata": metadata or {}}, note="Direct-upload malware scan callback recorded.")
    return session


def create_lifecycle_event_for_direct_session(session: DirectUploadSession, event_type: str, after: dict[str, Any], *, note: str = "") -> None:
    asset = session.asset
    if asset is None:
        # Lifecycle events require a FileAsset. Until completion, keep the same
        # data in the session metadata; completion will copy the scan/verify
        # state into the asset lifecycle event.
        return
    create_lifecycle_event(asset, event_type, actor=session.requested_by, after=after, note=note)


def _verify_s3_object(session: DirectUploadSession) -> dict[str, Any]:
    bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
    if not bucket:
        return {"exists": False, "status": "bucket_missing"}
    try:
        import boto3
    except Exception:
        return {"exists": False, "status": "sdk_missing"}
    client_kwargs: dict[str, Any] = {}
    region = getattr(settings, "MEDIA_S3_REGION", "") or getattr(settings, "AWS_S3_REGION_NAME", "")
    if region:
        client_kwargs["region_name"] = region
    client = boto3.client("s3", **client_kwargs)
    response = client.head_object(Bucket=bucket, Key=session.storage_path)
    return {"exists": True, "status": "verified", "size_bytes": response.get("ContentLength"), "etag": response.get("ETag", "")}


def _verify_gcs_object(session: DirectUploadSession) -> dict[str, Any]:
    bucket_name = getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")
    if not bucket_name:
        return {"exists": False, "status": "bucket_missing"}
    try:
        from google.cloud import storage
    except Exception:
        return {"exists": False, "status": "sdk_missing"}
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(session.storage_path)
    exists = blob.exists()
    if not exists:
        return {"exists": False, "status": "missing"}
    blob.reload()
    return {"exists": True, "status": "verified", "size_bytes": blob.size, "checksum": blob.md5_hash or blob.crc32c or ""}


def _direct_upload_storage_path(session: DirectUploadSession) -> str:
    filename = safe_storage_filename(session.original_filename)
    scope = "public" if session.visibility == FileAsset.Visibility.PUBLIC else "private"
    return f"tenants/{session.tenant_id}/{scope}/direct/{session.id}/{filename}"


def _prepare_s3_upload(session: DirectUploadSession) -> None:
    bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
    if not bucket:
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "MEDIA_S3_BUCKET/AWS_STORAGE_BUCKET_NAME is not configured."
        return
    try:
        import boto3
    except Exception:
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "boto3 is not installed."
        return
    try:
        client_kwargs: dict[str, Any] = {}
        region = getattr(settings, "MEDIA_S3_REGION", "") or getattr(settings, "AWS_S3_REGION_NAME", "")
        if region:
            client_kwargs["region_name"] = region
        client = boto3.client("s3", **client_kwargs)
        fields = {"Content-Type": session.mime_type}
        conditions = [
            {"Content-Type": session.mime_type},
            ["content-length-range", 1, int(session.size_bytes)],
        ]
        post = client.generate_presigned_post(
            Bucket=bucket,
            Key=session.storage_path,
            Fields=fields,
            Conditions=conditions,
            ExpiresIn=int(getattr(settings, "MEDIA_DIRECT_UPLOAD_TTL_SECONDS", 900)),
        )
    except Exception as exc:  # pragma: no cover - provider runtime dependent
        session.status = DirectUploadSession.Status.FAILED
        session.error_message = str(exc)[:2000]
        return
    session.upload_url = post.get("url", "")
    session.upload_fields = post.get("fields", {})


def _prepare_gcs_upload(session: DirectUploadSession) -> None:
    bucket_name = getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")
    if not bucket_name:
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "MEDIA_GCS_BUCKET/GS_BUCKET_NAME is not configured."
        return
    try:
        from google.cloud import storage
    except Exception:
        session.status = DirectUploadSession.Status.UNSUPPORTED
        session.error_message = "google-cloud-storage is not installed."
        return
    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(session.storage_path)
        session.upload_url = blob.generate_signed_url(
            version="v4",
            expiration=int(getattr(settings, "MEDIA_DIRECT_UPLOAD_TTL_SECONDS", 900)),
            method="PUT",
            content_type=session.mime_type or None,
        )
        session.upload_fields = {"method": "PUT", "headers": {"Content-Type": session.mime_type}}
    except Exception as exc:  # pragma: no cover - provider runtime dependent
        session.status = DirectUploadSession.Status.FAILED
        session.error_message = str(exc)[:2000]
