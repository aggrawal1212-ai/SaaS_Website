"""Media/document lifecycle guardrails for P7 production hardening.

The current project still uses local storage in tests and local demos, but the
policy functions below keep upload safety, public accessibility metadata, and
future storage-provider behaviour behind one service boundary.
"""
from __future__ import annotations

import os
from typing import Any

from django.utils import timezone

from django.conf import settings
from rest_framework.exceptions import ValidationError

from .models import FileAsset
from .image_processing import image_metadata_from_upload, image_policy_payload

MiB = 1024 * 1024

DEFAULT_MAX_UPLOAD_BYTES = 25 * MiB
DEFAULT_MAX_IMAGE_UPLOAD_BYTES = 8 * MiB
DEFAULT_MAX_SPREADSHEET_UPLOAD_BYTES = 15 * MiB

DANGEROUS_EXTENSIONS = {
    ".app",
    ".bat",
    ".cmd",
    ".com",
    ".cpl",
    ".dll",
    ".dmg",
    ".exe",
    ".hta",
    ".jar",
    ".js",
    ".jse",
    ".msi",
    ".ps1",
    ".scr",
    ".sh",
    ".sys",
    ".vbe",
    ".vbs",
    ".wsf",
}

DANGEROUS_MIME_TYPES = {
    "application/javascript",
    "application/x-bat",
    "application/x-dosexec",
    "application/x-executable",
    "application/x-msdownload",
    "application/x-msdos-program",
    "application/x-sh",
    "application/x-ms-installer",
    "text/html",
    "text/javascript",
}

GENERIC_ALLOWED_MIME_TYPES = {
    "application/pdf",
    "text/plain",
    "text/csv",
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/x-icon",
    "image/svg+xml",
    "application/msword",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

OFFICE_MIME_TYPES = {
    "application/msword",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

EICAR_TEST_STRING = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def upload_policy_payload(asset_type: str | None = None, mime_type: str | None = None) -> dict[str, Any]:
    """Return a serializable policy summary for admin UI and tests."""
    return {
        "max_upload_bytes": max_upload_bytes(asset_type=asset_type, mime_type=mime_type),
        "max_image_upload_bytes": int(getattr(settings, "MEDIA_MAX_IMAGE_UPLOAD_BYTES", DEFAULT_MAX_IMAGE_UPLOAD_BYTES)),
        "dangerous_extensions": sorted(DANGEROUS_EXTENSIONS),
        "generic_allowed_mime_types": sorted(GENERIC_ALLOWED_MIME_TYPES),
        "scanner_mode": "local_heuristic",
        "public_image_alt_text_required": True,
        "image_dimension_policy": image_policy_payload(),
    }


def max_upload_bytes(*, asset_type: str | None = None, mime_type: str | None = None) -> int:
    mime = (mime_type or "").lower()
    if mime.startswith("image/"):
        return int(getattr(settings, "MEDIA_MAX_IMAGE_UPLOAD_BYTES", DEFAULT_MAX_IMAGE_UPLOAD_BYTES))
    if mime in OFFICE_MIME_TYPES or mime in {"text/csv", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}:
        return int(getattr(settings, "MEDIA_MAX_SPREADSHEET_UPLOAD_BYTES", DEFAULT_MAX_SPREADSHEET_UPLOAD_BYTES))
    return int(getattr(settings, "MEDIA_MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES))


def validate_upload_guardrails(upload, *, asset_type: str | None = None, allowed_mime_types: set[str] | None = None) -> dict[str, Any]:
    """Validate an upload before it is persisted and return metadata to store.

    This is intentionally dependency-free. A real production deployment should
    wire this same boundary to ClamAV/object-storage malware scanning, but the
    local heuristic still blocks common unsafe payload classes and EICAR tests.
    """
    original_name = getattr(upload, "name", "") or "upload"
    extension = os.path.splitext(original_name.lower())[1]
    mime_type = (getattr(upload, "content_type", "") or "").lower()
    size = int(getattr(upload, "size", 0) or 0)

    if size <= 0:
        raise ValidationError({"file": "The uploaded file is empty."})
    if extension in DANGEROUS_EXTENSIONS:
        raise ValidationError({"file": "This file extension is not allowed for website media/documents."})
    if mime_type in DANGEROUS_MIME_TYPES:
        raise ValidationError({"file": "This file type is not allowed for website media/documents."})

    if allowed_mime_types is None:
        allowed_mime_types = GENERIC_ALLOWED_MIME_TYPES
    if mime_type and mime_type not in allowed_mime_types:
        # Some browsers report PDFs as octet-stream; permit only for PDF-looking filenames.
        if not (mime_type == "application/octet-stream" and extension == ".pdf"):
            raise ValidationError({"file": "This file type is not allowed by the current upload policy."})

    limit = max_upload_bytes(asset_type=asset_type, mime_type=mime_type)
    if size > limit:
        raise ValidationError({"file": f"File size exceeds the configured limit of {limit} bytes."})

    scan = scan_upload_payload(upload, mime_type=mime_type)
    if scan["status"] != "clean":
        raise ValidationError({"file": scan["message"]})

    image_metadata = image_metadata_from_upload(upload, mime_type=mime_type, asset_type=asset_type)

    return {
        "security_scan": scan,
        "upload_policy": {
            "max_upload_bytes": limit,
            "scanner_mode": "local_heuristic",
            "validated_mime_type": mime_type,
            "validated_extension": extension,
        },
        **image_metadata,
    }


def scan_upload_payload(upload, *, mime_type: str | None = None) -> dict[str, Any]:
    chunks: list[bytes] = []
    total = 0
    for chunk in upload.chunks():
        if not isinstance(chunk, bytes):
            chunk = bytes(chunk)
        chunks.append(chunk)
        total += len(chunk)
        if total >= 1024 * 1024:
            break
    _rewind_upload(upload)
    sample = b"".join(chunks)
    lowered = sample.lower()
    mime = (mime_type or "").lower()

    if EICAR_TEST_STRING.lower() in lowered:
        return {
            "status": "blocked",
            "engine": "local_heuristic",
            "message": "Malware test signature detected in uploaded file.",
        }
    if mime == "image/svg+xml" and (b"<script" in lowered or b"javascript:" in lowered):
        return {
            "status": "blocked",
            "engine": "local_heuristic",
            "message": "Unsafe script content detected in SVG upload.",
        }
    return {
        "status": "clean",
        "engine": "local_heuristic",
        "message": "No local heuristic threat detected.",
    }


def normalize_public_asset_metadata(
    metadata: dict[str, Any] | None,
    *,
    original_filename: str,
    mime_type: str,
    visibility: str,
    purpose_label: str | None = None,
) -> dict[str, Any]:
    metadata = dict(metadata or {})
    if visibility == FileAsset.Visibility.PUBLIC and mime_type.lower().startswith("image/"):
        if not str(metadata.get("alt_text") or "").strip():
            metadata["alt_text"] = default_alt_text(
                original_filename=original_filename,
                title=str(metadata.get("title") or ""),
                purpose_label=purpose_label or "website image",
            )
        metadata["alt_text_required"] = True
    return metadata


def default_alt_text(*, original_filename: str, title: str = "", purpose_label: str = "website image") -> str:
    if title.strip():
        return title.strip()
    stem = os.path.splitext(os.path.basename(original_filename or ""))[0]
    normalized = stem.replace("_", " ").replace("-", " ").strip()
    if normalized:
        return normalized[:160]
    return purpose_label[:160]


def asset_review_status(asset: FileAsset) -> str:
    """Return a stable review/expiry label for admin and public payloads."""
    today = timezone.localdate()
    if asset.lifecycle_status in {FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED}:
        return asset.lifecycle_status
    if asset.expires_at and asset.expires_at < today:
        return FileAsset.LifecycleStatus.EXPIRED
    if asset.review_due_at and asset.review_due_at <= today:
        return FileAsset.LifecycleStatus.REVIEW_DUE
    return FileAsset.LifecycleStatus.ACTIVE


def refresh_asset_lifecycle_status(asset: FileAsset, *, save: bool = True) -> bool:
    """Synchronise lifecycle_status from review/expiry dates.

    Manual terminal statuses such as archived/replaced are not overwritten.
    Returns True when the status changed.
    """
    status = asset_review_status(asset)
    if status == asset.lifecycle_status:
        return False
    asset.lifecycle_status = status
    if save:
        asset.save(update_fields=["lifecycle_status", "updated_at"])
    return True


def asset_snapshot(asset: FileAsset) -> dict[str, Any]:
    metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
    return {
        "id": str(asset.id),
        "original_filename": asset.original_filename,
        "mime_type": asset.mime_type,
        "size_bytes": asset.size_bytes,
        "visibility": asset.visibility,
        "lifecycle_status": asset.lifecycle_status,
        "review_due_at": asset.review_due_at.isoformat() if asset.review_due_at else None,
        "expires_at": asset.expires_at.isoformat() if asset.expires_at else None,
        "version_number": asset.version_number,
        "public_download_count": getattr(asset, "public_download_count", 0),
        "last_public_downloaded_at": asset.last_public_downloaded_at.isoformat() if getattr(asset, "last_public_downloaded_at", None) else None,
        "storage_backend": asset.storage_backend,
        "storage_path": asset.storage_path,
        "checksum": asset.checksum,
        "metadata": metadata,
        "document_owner": str(asset.document_owner_id) if asset.document_owner_id else None,
    }


def asset_governance_payload(asset: FileAsset) -> dict[str, Any]:
    metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
    is_image = (asset.mime_type or "").lower().startswith("image/")
    is_public = asset.visibility == FileAsset.Visibility.PUBLIC
    alt_text = str(metadata.get("alt_text") or "").strip()
    review_status = asset_review_status(asset)
    owner = None
    if asset.document_owner_id:
        owner = {
            "id": str(asset.document_owner_id),
            "email": getattr(asset.document_owner, "email", None),
            "name": getattr(asset.document_owner, "full_name", None),
        }
    derivative_status = None
    try:
        from .maintenance import asset_derivative_status
        derivative_status = asset_derivative_status(asset)
    except Exception:
        derivative_status = None

    return {
        "checksum_algorithm": "sha256" if asset.checksum else None,
        "is_publicly_accessible": is_public and bool(asset.storage_path) and asset.lifecycle_status != FileAsset.LifecycleStatus.ARCHIVED,
        "public_url_status": "available" if is_public and asset.storage_path else "not_public",
        "is_image": is_image,
        "alt_text_required": bool(is_public and is_image),
        "has_required_alt_text": bool((not is_public or not is_image) or alt_text),
        "security_scan": metadata.get("security_scan") or {"status": "unknown", "engine": None},
        "upload_policy": metadata.get("upload_policy") or {},
        "image": metadata.get("image") or {},
        "responsive": metadata.get("responsive") or {},
        "image_dimensions_status": (metadata.get("image") or {}).get("status") if isinstance(metadata.get("image"), dict) else None,
        "lifecycle_status": asset.lifecycle_status,
        "review_status": review_status,
        "review_due_at": asset.review_due_at.isoformat() if asset.review_due_at else None,
        "expires_at": asset.expires_at.isoformat() if asset.expires_at else None,
        "archived_at": asset.archived_at.isoformat() if getattr(asset, "archived_at", None) else None,
        "archive_retention_until": asset.archive_retention_until.isoformat() if getattr(asset, "archive_retention_until", None) else None,
        "physical_deleted_at": asset.physical_deleted_at.isoformat() if getattr(asset, "physical_deleted_at", None) else None,
        "archive_purge_status": "purged" if getattr(asset, "physical_deleted_at", None) else ("retained" if asset.lifecycle_status == FileAsset.LifecycleStatus.ARCHIVED else "not_archived"),
        "document_owner": owner,
        "version_number": asset.version_number,
        "is_current_version": asset.is_current_version,
        "public_download_count": getattr(asset, "public_download_count", 0),
        "last_public_downloaded_at": asset.last_public_downloaded_at.isoformat() if getattr(asset, "last_public_downloaded_at", None) else None,
        "derivative_status": derivative_status,
    }


def _rewind_upload(upload) -> None:
    try:
        upload.seek(0)
    except (AttributeError, OSError):
        pass
