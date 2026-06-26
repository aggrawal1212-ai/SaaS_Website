"""Document storage helpers.

The project is local-first for now, but the service boundaries below keep the
same call sites usable later when S3/GCS adapters are introduced.
"""
import hashlib
import os
from datetime import timedelta
from pathlib import Path

from django.core.files.base import ContentFile
from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from django.utils.text import get_valid_filename
from rest_framework.exceptions import ValidationError

from .models import DocumentLifecycleEvent, FileAsset, FileAssetVersion


def safe_storage_filename(original_filename: str) -> str:
    """Return a filename safe enough for local/S3 object paths.

    The original display filename remains unchanged on the FileAsset. Only the
    storage object name is normalized so path traversal strings are not used in
    media paths.
    """
    name = Path(original_filename or "upload").name
    cleaned = get_valid_filename(name).strip("._")
    return cleaned or "upload"


def build_storage_path(asset: FileAsset, visibility: str | None = None) -> str:
    visibility = visibility or asset.visibility
    filename = safe_storage_filename(asset.original_filename)
    if asset.tenant_id is None:
        return f"platform/{asset.id}/{filename}"
    scope = "public" if visibility == FileAsset.Visibility.PUBLIC else "private"
    return f"tenants/{asset.tenant_id}/{scope}/{asset.id}/{filename}"


def file_checksum(upload) -> str:
    hasher = hashlib.sha256()
    for chunk in upload.chunks():
        hasher.update(chunk)
    try:
        upload.seek(0)
    except (AttributeError, OSError):
        pass
    return hasher.hexdigest()


def configured_media_storage_backend() -> str:
    backend = str(getattr(settings, "MEDIA_STORAGE_BACKEND", FileAsset.StorageBackend.LOCAL) or FileAsset.StorageBackend.LOCAL).lower()
    valid = {choice for choice, _label in FileAsset.StorageBackend.choices}
    return backend if backend in valid else FileAsset.StorageBackend.LOCAL


def storage_write_policy_payload() -> dict:
    backend = configured_media_storage_backend()
    return {
        "configured_backend": backend,
        "default_storage_class": default_storage.__class__.__name__,
        "writes_use_django_default_storage": True,
        "s3_bucket_configured": bool(getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")),
        "gcs_bucket_configured": bool(getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")),
        "status": "ready" if backend == FileAsset.StorageBackend.LOCAL else "adapter_configured_requires_storage_backend",
        "note": "Uploads write through Django default_storage. Set MEDIA_STORAGE_BACKEND plus the matching storage class/bucket for S3 or GCS.",
    }


def save_upload_for_asset(asset: FileAsset, upload) -> str:
    """Save an uploaded file and return the storage path.

    P7 Part 06 keeps the write boundary provider-aware while still relying on
    Django's configured default_storage object. This avoids hard-coding local
    filesystem assumptions at upload call sites and lets production switch to
    S3/GCS storage classes without changing views.
    """
    asset.storage_backend = configured_media_storage_backend()
    return default_storage.save(build_storage_path(asset), upload)


def change_asset_visibility(asset: FileAsset, visibility: str) -> FileAsset:
    """Change asset visibility and move the local object path when needed."""
    valid_values = {choice for choice, _ in FileAsset.Visibility.choices}
    if visibility not in valid_values:
        raise ValidationError({"visibility": "Invalid document visibility."})

    old_path = asset.storage_path
    new_path = build_storage_path(asset, visibility)

    if old_path and old_path != new_path and default_storage.exists(old_path):
        with default_storage.open(old_path, "rb") as old_file:
            content = ContentFile(old_file.read())
            saved_path = default_storage.save(new_path, content)
        try:
            default_storage.delete(old_path)
        except Exception:
            # Metadata consistency is more important than failing the visibility
            # change because an old local file could not be removed.
            pass
        asset.storage_path = saved_path
    elif not asset.storage_path:
        asset.storage_path = new_path

    asset.visibility = visibility
    if old_path and old_path != asset.storage_path:
        from .derivatives import cleanup_asset_derivatives
        from .image_processing import finalize_asset_image_metadata

        cleanup_asset_derivatives(asset, save=False, reason="visibility_change")
        finalize_asset_image_metadata(asset)

    asset.save(update_fields=["visibility", "storage_path", "metadata", "updated_at"])
    return asset


def delete_asset_file(asset: FileAsset) -> None:
    from .derivatives import cleanup_asset_derivatives

    cleanup_asset_derivatives(asset, save=False, reason="delete")
    if asset.storage_path and default_storage.exists(asset.storage_path):
        default_storage.delete(asset.storage_path)
    asset.physical_deleted_at = timezone.now()


def archive_retention_until():
    days = int(getattr(settings, "MEDIA_ARCHIVE_RETENTION_DAYS", 90))
    return timezone.now() + timedelta(days=max(0, days))


def apply_archive_retention(asset: FileAsset) -> FileAsset:
    now = timezone.now()
    asset.lifecycle_status = FileAsset.LifecycleStatus.ARCHIVED
    asset.archived_at = asset.archived_at or now
    asset.archive_retention_until = asset.archive_retention_until or archive_retention_until()
    return asset


def physical_delete_archived_asset_file(asset: FileAsset, *, actor=None, force: bool = False) -> dict:
    if asset.lifecycle_status != FileAsset.LifecycleStatus.ARCHIVED:
        return {"purged": False, "reason": "not_archived"}
    if asset.physical_deleted_at:
        return {"purged": False, "reason": "already_deleted", "physical_deleted_at": asset.physical_deleted_at.isoformat()}
    if asset.archive_retention_until and asset.archive_retention_until > timezone.now() and not force:
        return {
            "purged": False,
            "reason": "retention_active",
            "archive_retention_until": asset.archive_retention_until.isoformat(),
        }

    from .derivatives import cleanup_asset_derivatives

    before = {"storage_path": asset.storage_path, "archive_retention_until": asset.archive_retention_until.isoformat() if asset.archive_retention_until else None}
    cleanup_asset_derivatives(asset, actor=actor, save=False, reason="archive_purge")
    deleted = False
    if asset.storage_path and default_storage.exists(asset.storage_path):
        default_storage.delete(asset.storage_path)
        deleted = True
    asset.physical_deleted_at = timezone.now()
    asset.save(update_fields=["metadata", "physical_deleted_at", "updated_at"])
    create_lifecycle_event(
        asset,
        DocumentLifecycleEvent.EventType.ARCHIVE_PURGED,
        actor=actor,
        before=before,
        after={"physical_deleted_at": asset.physical_deleted_at.isoformat(), "deleted": deleted},
        note="Archived source file physically purged after retention policy.",
    )
    return {"purged": True, "deleted_source_file": deleted, "physical_deleted_at": asset.physical_deleted_at.isoformat()}


def purge_archived_asset_files(*, tenant=None, actor=None, force: bool = False, limit: int | None = None) -> dict:
    queryset = FileAsset.objects.filter(
        lifecycle_status=FileAsset.LifecycleStatus.ARCHIVED,
        physical_deleted_at__isnull=True,
    )
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    if not force:
        queryset = queryset.filter(archive_retention_until__lte=timezone.now())
    if limit:
        queryset = queryset[: int(limit)]
    checked = 0
    purged = 0
    skipped = 0
    for asset in queryset.iterator():
        checked += 1
        result = physical_delete_archived_asset_file(asset, actor=actor, force=force)
        if result.get("purged"):
            purged += 1
        else:
            skipped += 1
    return {"checked": checked, "purged": purged, "skipped": skipped}


def create_lifecycle_event(
    asset: FileAsset,
    event_type: str,
    *,
    actor=None,
    before: dict | None = None,
    after: dict | None = None,
    note: str = "",
) -> DocumentLifecycleEvent:
    return DocumentLifecycleEvent.objects.create(
        tenant=asset.tenant,
        asset=asset,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        event_type=event_type,
        before_data=before or {},
        after_data=after or {},
        note=note[:255],
    )


def preserve_existing_storage_path(asset: FileAsset, upload) -> str:
    """Replace the binary object while keeping the same storage path."""
    path = asset.storage_path or build_storage_path(asset)
    if path and default_storage.exists(path):
        default_storage.delete(path)
    saved_path = default_storage.save(path, upload)
    return saved_path


def replace_asset_file(
    asset: FileAsset,
    upload,
    *,
    actor=None,
    metadata: dict | None = None,
    lifecycle_metadata: dict | None = None,
    preserve_public_url: bool = True,
    change_reason: str = "",
) -> tuple[FileAsset, FileAssetVersion]:
    """Replace an asset's binary file and snapshot the previous version.

    The FileAsset row remains the canonical public/document record. When the
    existing URL can safely be preserved, the old storage path is reused so
    pages and navigation records that point to the asset do not break.
    """
    from .lifecycle import asset_snapshot, normalize_public_asset_metadata

    old_extension = os.path.splitext(asset.original_filename.lower())[1]
    new_extension = os.path.splitext((getattr(upload, "name", "") or "upload").lower())[1]
    if preserve_public_url and asset.storage_path and old_extension and new_extension and old_extension != new_extension:
        from rest_framework.exceptions import ValidationError

        raise ValidationError({
            "file": "Cannot preserve the current public URL when the replacement file extension changes."
        })

    with transaction.atomic():
        before = asset_snapshot(asset)
        previous_version = FileAssetVersion.objects.create(
            tenant=asset.tenant,
            asset=asset,
            version_number=asset.version_number,
            original_filename=asset.original_filename,
            mime_type=asset.mime_type,
            size_bytes=asset.size_bytes,
            storage_backend=asset.storage_backend,
            storage_path=asset.storage_path,
            checksum=asset.checksum,
            metadata=asset.metadata if isinstance(asset.metadata, dict) else {},
            uploaded_by=asset.uploaded_by,
            replaced_by=actor if getattr(actor, "is_authenticated", False) else None,
            change_reason=(change_reason or "")[:255],
            preserved_public_url=bool(preserve_public_url and asset.storage_path),
        )

        incoming_metadata = dict(asset.metadata if isinstance(asset.metadata, dict) else {})
        if metadata is not None:
            incoming_metadata.update(metadata)
        if lifecycle_metadata:
            incoming_metadata.update(lifecycle_metadata)

        from .derivatives import cleanup_asset_derivatives
        cleanup_asset_derivatives(asset, actor=actor, save=False, reason="replacement")

        asset.original_filename = getattr(upload, "name", "") or asset.original_filename
        asset.mime_type = getattr(upload, "content_type", "") or asset.mime_type
        asset.size_bytes = int(getattr(upload, "size", 0) or 0)
        asset.checksum = file_checksum(upload)
        asset.version_number = (asset.version_number or 1) + 1
        asset.is_current_version = True
        asset.metadata = normalize_public_asset_metadata(
            incoming_metadata,
            original_filename=asset.original_filename,
            mime_type=asset.mime_type,
            visibility=asset.visibility,
            purpose_label="replacement document",
        )

        if preserve_public_url and asset.storage_path:
            asset.storage_backend = configured_media_storage_backend()
            asset.storage_path = preserve_existing_storage_path(asset, upload)
        else:
            if asset.storage_path and default_storage.exists(asset.storage_path):
                default_storage.delete(asset.storage_path)
            asset.storage_path = save_upload_for_asset(asset, upload)

        from .image_processing import finalize_asset_image_metadata

        finalize_asset_image_metadata(asset)
        asset.save(update_fields=[
            "original_filename", "mime_type", "size_bytes", "checksum", "version_number",
            "is_current_version", "metadata", "storage_path", "storage_backend", "updated_at",
        ])
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.FILE_REPLACED,
            actor=actor,
            before=before,
            after=asset_snapshot(asset),
            note=change_reason,
        )
    return asset, previous_version

