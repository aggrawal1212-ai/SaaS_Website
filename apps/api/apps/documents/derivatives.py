"""Derivative generation and cleanup boundary for responsive media.

The local-first build can run without Pillow. When Pillow is installed, this
module can create real resized image files through Django storage; otherwise it
keeps the queue metadata explicit and reports why generation could not run.
"""
from __future__ import annotations

import io
import os
from typing import Any

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from .models import DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event

SUPPORTED_PILLOW_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
DEFAULT_DERIVATIVE_QUALITY = 82


def _pillow_available() -> bool:
    try:
        import PIL  # noqa: F401
    except Exception:
        return False
    return True


def derivative_worker_policy() -> dict[str, Any]:
    mode = getattr(settings, "MEDIA_DERIVATIVE_WORKER_MODE", "in_process_optional_pillow")
    return {
        "mode": mode,
        "supports_background_jobs": False,
        "generates_files_in_process": _pillow_available(),
        "pillow_available": _pillow_available(),
        "supported_formats": ["original", "webp"],
        "supported_mime_types": sorted(SUPPORTED_PILLOW_MIME_TYPES),
        "default_output_format": getattr(settings, "MEDIA_DERIVATIVE_DEFAULT_FORMAT", "original"),
        "quality": int(getattr(settings, "MEDIA_DERIVATIVE_QUALITY", DEFAULT_DERIVATIVE_QUALITY)),
        "description": "Optional Pillow-based local derivative generator with the same metadata contract future Celery/S3/GCS workers will use.",
    }


def queue_asset_derivatives(asset: FileAsset, *, actor=None, force: bool = False) -> dict[str, Any]:
    metadata = dict(asset.metadata if isinstance(asset.metadata, dict) else {})
    responsive = dict(metadata.get("responsive") or {})
    variants = [dict(variant) for variant in responsive.get("variants") or []]

    if not (asset.mime_type or "").lower().startswith("image/"):
        return {"queued": False, "reason": "not_image", "variant_count": 0, "policy": derivative_worker_policy()}
    if not variants:
        return {"queued": False, "reason": "no_variants_planned", "variant_count": 0, "policy": derivative_worker_policy()}

    queued_count = 0
    for variant in variants:
        if force or variant.get("status") in {None, "planned", "failed", "cleaned", "missing"}:
            variant["status"] = "queued"
            variant["worker_mode"] = derivative_worker_policy()["mode"]
            variant.pop("error", None)
            queued_count += 1

    responsive["variants"] = variants
    responsive["status"] = "queued" if queued_count else (responsive.get("status") or "planned")
    responsive["derivative_worker"] = derivative_worker_policy()["mode"]
    responsive["queued_at"] = timezone.now().isoformat() if queued_count else responsive.get("queued_at")
    metadata["responsive"] = responsive
    asset.metadata = metadata
    asset.save(update_fields=["metadata", "updated_at"])

    result = {
        "queued": bool(queued_count),
        "variant_count": queued_count,
        "total_variants": len(variants),
        "status": responsive["status"],
        "policy": derivative_worker_policy(),
    }
    if queued_count:
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.DERIVATIVES_QUEUED,
            actor=actor,
            after={"responsive": responsive, "result": result},
            note="Responsive media derivatives queued for worker processing.",
        )
    return result


def generate_asset_derivatives(asset: FileAsset, *, actor=None, force: bool = False) -> dict[str, Any]:
    """Generate responsive derivatives for one image asset.

    Uses Pillow when available. Unsupported image types remain explicit in
    metadata instead of silently pretending generation succeeded.
    """
    metadata = dict(asset.metadata if isinstance(asset.metadata, dict) else {})
    responsive = dict(metadata.get("responsive") or {})
    variants = [dict(variant) for variant in responsive.get("variants") or []]
    policy = derivative_worker_policy()
    mime = (asset.mime_type or "").lower()

    if not mime.startswith("image/"):
        return {"generated": False, "reason": "not_image", "generated_count": 0, "policy": policy}
    if not asset.storage_path or not default_storage.exists(asset.storage_path):
        _mark_variants(variants, "missing", "source_missing")
        _save_responsive(asset, metadata, responsive, variants, status="missing")
        return {"generated": False, "reason": "source_missing", "generated_count": 0, "policy": policy}
    if not variants:
        return {"generated": False, "reason": "no_variants_planned", "generated_count": 0, "policy": policy}
    if mime not in SUPPORTED_PILLOW_MIME_TYPES:
        _mark_variants(variants, "skipped", "unsupported_image_type")
        _save_responsive(asset, metadata, responsive, variants, status="skipped")
        return {"generated": False, "reason": "unsupported_image_type", "generated_count": 0, "policy": policy}
    if not _pillow_available():
        _mark_variants(variants, "blocked", "pillow_not_installed")
        _save_responsive(asset, metadata, responsive, variants, status="blocked")
        return {"generated": False, "reason": "pillow_not_installed", "generated_count": 0, "policy": policy}

    from PIL import Image, ImageOps

    generated_count = 0
    failed_count = 0
    errors: list[str] = []
    with default_storage.open(asset.storage_path, "rb") as source:
        raw = source.read()

    try:
        source_image = Image.open(io.BytesIO(raw))
        source_image = ImageOps.exif_transpose(source_image)
    except Exception as exc:  # pragma: no cover - defensive, depends on Pillow parsers
        _mark_variants(variants, "failed", f"source_open_failed:{exc}")
        _save_responsive(asset, metadata, responsive, variants, status="failed")
        return {"generated": False, "reason": "source_open_failed", "generated_count": 0, "policy": policy}

    source_width, source_height = source_image.size
    for variant in variants:
        status = variant.get("status")
        if not force and status not in {"queued", "planned", "failed", "missing", "blocked"}:
            continue
        target_width = _positive_int(variant.get("width"))
        if not target_width:
            variant["status"] = "failed"
            variant["error"] = "missing_width"
            failed_count += 1
            continue
        if target_width > source_width:
            target_width = source_width
        target_height = max(1, round(source_height * target_width / source_width))
        try:
            output_format = _variant_output_format(asset, variant)
            storage_path = _variant_storage_path(asset, variant, output_format=output_format)
            output = _resize_image_to_content(source_image, target_width, target_height, output_format=output_format)
            if storage_path and default_storage.exists(storage_path):
                default_storage.delete(storage_path)
            saved_path = default_storage.save(storage_path, output)
            variant.update({
                "status": "generated",
                "width": target_width,
                "height": target_height,
                "format": output_format.lower(),
                "storage_path": saved_path,
                "url": _variant_public_url(asset, saved_path),
                "size_bytes": int(getattr(output, "size", 0) or len(output.read()) if hasattr(output, "read") else 0),
                "generated_at": timezone.now().isoformat(),
                "source_checksum": asset.checksum,
                "worker_mode": policy["mode"],
            })
            # ContentFile.read() above may move pointer; not used after save.
            variant.pop("error", None)
            generated_count += 1
        except Exception as exc:  # pragma: no cover - depends on Pillow/storage implementation
            variant["status"] = "failed"
            variant["error"] = str(exc)[:160]
            errors.append(str(exc))
            failed_count += 1

    final_status = "generated" if generated_count and not failed_count else "partial" if generated_count else "failed"
    responsive["last_generated_at"] = timezone.now().isoformat() if generated_count else responsive.get("last_generated_at")
    responsive["generated_count"] = generated_count
    responsive["failed_count"] = failed_count
    _save_responsive(asset, metadata, responsive, variants, status=final_status)

    event_type = DocumentLifecycleEvent.EventType.DERIVATIVES_GENERATED if generated_count else DocumentLifecycleEvent.EventType.DERIVATIVES_FAILED
    result = {
        "generated": bool(generated_count),
        "generated_count": generated_count,
        "failed_count": failed_count,
        "total_variants": len(variants),
        "status": final_status,
        "errors": errors[:5],
        "policy": policy,
    }
    create_lifecycle_event(
        asset,
        event_type,
        actor=actor,
        after={"responsive": responsive, "result": result},
        note="Responsive media derivatives generated." if generated_count else "Responsive media derivative generation failed.",
    )
    return result


def cleanup_asset_derivatives(asset: FileAsset, *, actor=None, save: bool = True, reason: str = "cleanup") -> dict[str, Any]:
    """Delete generated derivative objects referenced by asset metadata."""
    metadata = dict(asset.metadata if isinstance(asset.metadata, dict) else {})
    responsive = dict(metadata.get("responsive") or {})
    variants = [dict(variant) for variant in responsive.get("variants") or []]
    deleted = 0
    missing = 0
    for variant in variants:
        path = variant.get("storage_path")
        if path and path != asset.storage_path:
            if default_storage.exists(path):
                default_storage.delete(path)
                deleted += 1
            else:
                missing += 1
        if variant.get("status") == "generated" or reason in {"replacement", "archive", "delete", "visibility_change"}:
            variant["status"] = "cleaned"
            variant["url"] = None
            variant["cleaned_at"] = timezone.now().isoformat()
            variant["cleanup_reason"] = reason
    if variants:
        responsive["variants"] = variants
        responsive["status"] = "cleaned"
        responsive["last_cleaned_at"] = timezone.now().isoformat()
        metadata["responsive"] = responsive
        asset.metadata = metadata
        if save:
            asset.save(update_fields=["metadata", "updated_at"])
    result = {"deleted_count": deleted, "missing_count": missing, "variant_count": len(variants), "reason": reason}
    if variants and save:
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.DERIVATIVES_CLEANED,
            actor=actor,
            after={"responsive": responsive, "result": result},
            note=f"Responsive media derivatives cleaned during {reason}.",
        )
    return result


def queue_due_derivatives(*, tenant=None, force: bool = False) -> int:
    queryset = FileAsset.objects.exclude(lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]).filter(mime_type__startswith="image/")
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    count = 0
    for asset in queryset.iterator():
        result = queue_asset_derivatives(asset, force=force)
        count += int(result.get("variant_count") or 0)
    return count


def generate_due_derivatives(*, tenant=None, force: bool = False) -> dict[str, int]:
    queryset = FileAsset.objects.exclude(lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]).filter(mime_type__startswith="image/")
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    assets = 0
    generated = 0
    failed = 0
    blocked = 0
    for asset in queryset.iterator():
        metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        responsive = metadata.get("responsive") if isinstance(metadata.get("responsive"), dict) else {}
        variants = responsive.get("variants") or []
        if not force and not any((variant or {}).get("status") in {"queued", "planned", "failed", "missing", "blocked"} for variant in variants):
            continue
        assets += 1
        result = generate_asset_derivatives(asset, force=force)
        generated += int(result.get("generated_count") or 0)
        reason = result.get("reason")
        if result.get("generated") is False and reason in {"pillow_not_installed", "unsupported_image_type"}:
            blocked += 1
        elif result.get("generated") is False:
            failed += 1
    return {"asset_count": assets, "generated_count": generated, "failed_asset_count": failed, "blocked_asset_count": blocked}


def _save_responsive(asset: FileAsset, metadata: dict[str, Any], responsive: dict[str, Any], variants: list[dict[str, Any]], *, status: str) -> None:
    responsive["variants"] = variants
    responsive["status"] = status
    responsive["derivative_worker"] = derivative_worker_policy()["mode"]
    metadata["responsive"] = responsive
    asset.metadata = metadata
    asset.save(update_fields=["metadata", "updated_at"])


def _mark_variants(variants: list[dict[str, Any]], status: str, error: str) -> None:
    for variant in variants:
        if variant.get("status") in {None, "planned", "queued", "failed", "missing", "blocked"}:
            variant["status"] = status
            variant["error"] = error


def _positive_int(value: Any) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _variant_output_format(asset: FileAsset, variant: dict[str, Any]) -> str:
    requested = (variant.get("format") or getattr(settings, "MEDIA_DERIVATIVE_DEFAULT_FORMAT", "original") or "original").lower()
    if requested == "webp":
        return "WEBP"
    if requested == "jpeg" or requested == "jpg":
        return "JPEG"
    if requested == "png":
        return "PNG"
    ext = os.path.splitext(asset.storage_path or asset.original_filename or "")[1].lower()
    if ext in {".jpg", ".jpeg"}:
        return "JPEG"
    if ext == ".webp":
        return "WEBP"
    return "PNG"


def _variant_storage_path(asset: FileAsset, variant: dict[str, Any], *, output_format: str) -> str:
    path = variant.get("storage_path")
    if path:
        root, _ext = os.path.splitext(path)
        return root + _extension_for_format(output_format)
    from .image_processing import planned_derivative_path

    return planned_derivative_path(asset.storage_path, width=_positive_int(variant.get("width")), kind=variant.get("kind") or "responsive", fmt=output_format.lower())


def _extension_for_format(output_format: str) -> str:
    if output_format == "JPEG":
        return ".jpg"
    if output_format == "WEBP":
        return ".webp"
    return ".png"


def _resize_image_to_content(image, width: int, height: int, *, output_format: str) -> ContentFile:
    resized = image.copy()
    resized.thumbnail((width, height))
    if resized.size != (width, height):
        resized = resized.resize((width, height))
    if output_format in {"JPEG", "WEBP"} and resized.mode not in {"RGB", "L"}:
        resized = resized.convert("RGB")
    buffer = io.BytesIO()
    save_kwargs = {"format": output_format}
    if output_format in {"JPEG", "WEBP"}:
        save_kwargs["quality"] = int(getattr(settings, "MEDIA_DERIVATIVE_QUALITY", DEFAULT_DERIVATIVE_QUALITY))
        save_kwargs["optimize"] = True
    resized.save(buffer, **save_kwargs)
    return ContentFile(buffer.getvalue())


def _variant_public_url(asset: FileAsset, path: str) -> str | None:
    if asset.visibility != FileAsset.Visibility.PUBLIC or not path:
        return None
    from .storage_urls import public_delivery_url_for_path

    return public_delivery_url_for_path(path)
