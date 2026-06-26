"""Image validation and responsive-metadata scaffolding for media assets.

This module intentionally avoids Pillow/ImageMagick so the local-first project
can validate basic image dimensions without adding native binary dependencies.
Production deployments can replace the derivative planner with a real worker
that writes thumbnails/WebP/AVIF objects to S3/GCS while keeping the same
metadata contract.
"""
from __future__ import annotations

import os
import re
import struct
from fractions import Fraction
from typing import Any

from django.conf import settings
from rest_framework.exceptions import ValidationError

from .models import FileAsset

DEFAULT_MAX_IMAGE_WIDTH = 8000
DEFAULT_MAX_IMAGE_HEIGHT = 8000
DEFAULT_MAX_IMAGE_MEGAPIXELS = 48

RESPONSIVE_WIDTHS = [320, 640, 960, 1280, 1600]
THUMBNAIL_WIDTHS = [160, 320]

RECOMMENDED_DIMENSIONS_BY_ASSET_TYPE: dict[str, dict[str, int]] = {
    "logo": {"min_width": 64, "min_height": 64, "recommended_width": 512, "recommended_height": 512},
    "favicon": {"min_width": 32, "min_height": 32, "recommended_width": 64, "recommended_height": 64},
    "hero_banner": {"min_width": 1200, "min_height": 300, "recommended_width": 1920, "recommended_height": 720},
    "gallery_image": {"min_width": 640, "min_height": 360, "recommended_width": 1280, "recommended_height": 900},
    "faculty_photo": {"min_width": 240, "min_height": 240, "recommended_width": 600, "recommended_height": 600},
    "notice_attachment": {"min_width": 600, "min_height": 600, "recommended_width": 1200, "recommended_height": 1200},
    "disclosure_document": {"min_width": 600, "min_height": 600, "recommended_width": 1200, "recommended_height": 1200},
}


def image_policy_payload() -> dict[str, Any]:
    return {
        "max_width": int(getattr(settings, "MEDIA_MAX_IMAGE_WIDTH", DEFAULT_MAX_IMAGE_WIDTH)),
        "max_height": int(getattr(settings, "MEDIA_MAX_IMAGE_HEIGHT", DEFAULT_MAX_IMAGE_HEIGHT)),
        "max_megapixels": int(getattr(settings, "MEDIA_MAX_IMAGE_MEGAPIXELS", DEFAULT_MAX_IMAGE_MEGAPIXELS)),
        "responsive_widths": RESPONSIVE_WIDTHS,
        "thumbnail_widths": THUMBNAIL_WIDTHS,
        "derivative_worker": getattr(settings, "MEDIA_DERIVATIVE_WORKER_MODE", "in_process_optional_pillow"),
        "recommended_dimensions_by_asset_type": RECOMMENDED_DIMENSIONS_BY_ASSET_TYPE,
    }


def image_metadata_from_upload(upload, *, mime_type: str, asset_type: str | None = None) -> dict[str, Any]:
    """Return image metadata and enforce hard dimension limits when readable.

    Invalid/fake image bytes are not rejected by default because older local
    tests and demo data use lightweight image placeholders. A stricter rollout
    can set MEDIA_REJECT_UNREADABLE_IMAGES=True after the UI uses real uploads.
    """
    mime = (mime_type or "").lower()
    if not mime.startswith("image/"):
        return {}

    sample = _read_upload_sample(upload)
    dimensions = extract_image_dimensions(sample, mime_type=mime, filename=getattr(upload, "name", ""))
    status = "readable" if dimensions else "unreadable"
    warnings: list[str] = []

    if dimensions is None:
        if bool(getattr(settings, "MEDIA_REJECT_UNREADABLE_IMAGES", False)):
            raise ValidationError({"file": "Image dimensions could not be read from the uploaded file."})
        return {
            "image": {
                "status": status,
                "mime_type": mime,
                "width": None,
                "height": None,
                "orientation": None,
                "aspect_ratio": None,
                "warnings": ["Image dimensions could not be detected by the local validator."],
                "policy": image_policy_payload(),
            },
            "responsive": responsive_plan(None, None, mime_type=mime),
        }

    width, height = dimensions
    validate_dimensions(width, height)

    recommendation = RECOMMENDED_DIMENSIONS_BY_ASSET_TYPE.get(asset_type or "", {})
    min_width = recommendation.get("min_width")
    min_height = recommendation.get("min_height")
    if min_width and width < min_width:
        warnings.append(f"Recommended minimum width for this asset type is {min_width}px.")
    if min_height and height < min_height:
        warnings.append(f"Recommended minimum height for this asset type is {min_height}px.")

    return {
        "image": {
            "status": status,
            "mime_type": mime,
            "width": width,
            "height": height,
            "orientation": orientation_for_dimensions(width, height),
            "aspect_ratio": aspect_ratio(width, height),
            "megapixels": round((width * height) / 1_000_000, 3),
            "warnings": warnings,
            "recommended": recommendation,
            "policy": image_policy_payload(),
        },
        "responsive": responsive_plan(width, height, mime_type=mime),
    }


def finalize_asset_image_metadata(asset: FileAsset) -> bool:
    """Attach planned derivative paths after storage_path is known.

    Returns True when asset.metadata was changed. It does not save the model.
    """
    if not (asset.mime_type or "").lower().startswith("image/"):
        return False
    metadata = dict(asset.metadata if isinstance(asset.metadata, dict) else {})
    responsive = dict(metadata.get("responsive") or {})
    variants = []
    for variant in responsive.get("variants") or []:
        variant = dict(variant)
        width = variant.get("width")
        kind = variant.get("kind") or "responsive"
        fmt = variant.get("format") or "original"
        variant.setdefault("status", "planned")
        variant["storage_path"] = planned_derivative_path(asset.storage_path, width=width, kind=kind, fmt=fmt)
        variant["url"] = public_derivative_url(asset, variant["storage_path"])
        variants.append(variant)
    if variants:
        responsive["variants"] = variants
        responsive["status"] = "planned"
        responsive["source_storage_path"] = asset.storage_path
        metadata["responsive"] = responsive
    if metadata == asset.metadata:
        return False
    asset.metadata = metadata
    return True


def extract_image_dimensions(sample: bytes, *, mime_type: str, filename: str = "") -> tuple[int, int] | None:
    mime = (mime_type or "").lower()
    extension = os.path.splitext((filename or "").lower())[1]
    if mime == "image/png" or extension == ".png":
        return _png_dimensions(sample)
    if mime in {"image/jpeg", "image/jpg"} or extension in {".jpg", ".jpeg"}:
        return _jpeg_dimensions(sample)
    if mime == "image/webp" or extension == ".webp":
        return _webp_dimensions(sample)
    if mime == "image/svg+xml" or extension == ".svg":
        return _svg_dimensions(sample)
    if mime == "image/x-icon" or extension == ".ico":
        return _ico_dimensions(sample)
    return None


def validate_dimensions(width: int, height: int) -> None:
    if width <= 0 or height <= 0:
        raise ValidationError({"file": "Image dimensions are invalid."})
    max_width = int(getattr(settings, "MEDIA_MAX_IMAGE_WIDTH", DEFAULT_MAX_IMAGE_WIDTH))
    max_height = int(getattr(settings, "MEDIA_MAX_IMAGE_HEIGHT", DEFAULT_MAX_IMAGE_HEIGHT))
    max_megapixels = int(getattr(settings, "MEDIA_MAX_IMAGE_MEGAPIXELS", DEFAULT_MAX_IMAGE_MEGAPIXELS))
    if width > max_width:
        raise ValidationError({"file": f"Image width exceeds the configured limit of {max_width}px."})
    if height > max_height:
        raise ValidationError({"file": f"Image height exceeds the configured limit of {max_height}px."})
    if (width * height) > max_megapixels * 1_000_000:
        raise ValidationError({"file": f"Image area exceeds the configured limit of {max_megapixels} megapixels."})


def responsive_plan(width: int | None, height: int | None, *, mime_type: str) -> dict[str, Any]:
    variants = []
    candidate_widths = THUMBNAIL_WIDTHS + RESPONSIVE_WIDTHS
    for candidate in candidate_widths:
        if width and candidate > width:
            continue
        variant_height = int(round(candidate * height / width)) if width and height else None
        variants.append({
            "kind": "thumbnail" if candidate in THUMBNAIL_WIDTHS else "responsive",
            "width": candidate,
            "height": variant_height,
            "format": getattr(settings, "MEDIA_DERIVATIVE_DEFAULT_FORMAT", "original"),
            "status": "planned",
        })
    if not variants:
        variants = [
            {"kind": "thumbnail", "width": 160, "height": None, "format": getattr(settings, "MEDIA_DERIVATIVE_DEFAULT_FORMAT", "original"), "status": "planned"},
            {"kind": "responsive", "width": 640, "height": None, "format": getattr(settings, "MEDIA_DERIVATIVE_DEFAULT_FORMAT", "original"), "status": "planned"},
        ]
    return {
        "status": "planned",
        "source_mime_type": mime_type,
        "derivative_worker": getattr(settings, "MEDIA_DERIVATIVE_WORKER_MODE", "in_process_optional_pillow"),
        "variants": variants,
    }


def orientation_for_dimensions(width: int, height: int) -> str:
    if width == height:
        return "square"
    return "landscape" if width > height else "portrait"


def aspect_ratio(width: int, height: int) -> str:
    fraction = Fraction(width, height).limit_denominator(100)
    return f"{fraction.numerator}:{fraction.denominator}"


def planned_derivative_path(storage_path: str, *, width: int | None, kind: str, fmt: str) -> str:
    if not storage_path:
        return ""
    root, ext = os.path.splitext(storage_path)
    safe_kind = re.sub(r"[^a-z0-9_-]", "", (kind or "responsive").lower()) or "responsive"
    suffix = f"{safe_kind}-{width or 'auto'}"
    if fmt and fmt != "original":
        normalized = "jpg" if fmt.lower() in {"jpeg", "jpg"} else fmt.lower()
        derivative_ext = f".{normalized}"
    else:
        derivative_ext = ext or ".bin"
    return f"{root}__{suffix}{derivative_ext}"


def public_derivative_url(asset: FileAsset, path: str) -> str | None:
    if asset.visibility != FileAsset.Visibility.PUBLIC or not path:
        return None
    from django.conf import settings as django_settings

    return django_settings.MEDIA_URL + path


def _read_upload_sample(upload, *, limit: int = 2 * 1024 * 1024) -> bytes:
    chunks: list[bytes] = []
    total = 0
    for chunk in upload.chunks():
        if not isinstance(chunk, bytes):
            chunk = bytes(chunk)
        chunks.append(chunk)
        total += len(chunk)
        if total >= limit:
            break
    try:
        upload.seek(0)
    except (AttributeError, OSError):
        pass
    return b"".join(chunks)


def _png_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def _jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    offset = 2
    length = len(data)
    sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while offset + 4 <= length:
        if data[offset] != 0xFF:
            offset += 1
            continue
        marker = data[offset + 1]
        offset += 2
        if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > length:
            return None
        segment_length = struct.unpack(">H", data[offset:offset + 2])[0]
        if segment_length < 2 or offset + segment_length > length:
            return None
        if marker in sof_markers and segment_length >= 7:
            height = struct.unpack(">H", data[offset + 3:offset + 5])[0]
            width = struct.unpack(">H", data[offset + 5:offset + 7])[0]
            return int(width), int(height)
        offset += segment_length
    return None


def _webp_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
        return width, height
    if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
        bits = int.from_bytes(data[21:25], "little")
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
        return width, height
    if chunk == b"VP8 " and len(data) >= 30:
        # Lossy VP8 stores width/height after start code 9d 01 2a.
        start = data.find(b"\x9d\x01\x2a", 20)
        if start != -1 and start + 7 <= len(data):
            width = struct.unpack("<H", data[start + 3:start + 5])[0] & 0x3FFF
            height = struct.unpack("<H", data[start + 5:start + 7])[0] & 0x3FFF
            return width, height
    return None


def _svg_dimensions(data: bytes) -> tuple[int, int] | None:
    text = data[:100_000].decode("utf-8", errors="ignore")
    view_box = re.search(r"viewBox\s*=\s*['\"]\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)", text, re.IGNORECASE)
    if view_box:
        return int(float(view_box.group(1))), int(float(view_box.group(2)))
    width = _svg_length(text, "width")
    height = _svg_length(text, "height")
    if width and height:
        return width, height
    return None


def _svg_length(text: str, attr: str) -> int | None:
    match = re.search(rf"\b{attr}\s*=\s*['\"]\s*([\d.]+)", text, re.IGNORECASE)
    if not match:
        return None
    return int(float(match.group(1)))


def _ico_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 8 or data[:4] != b"\x00\x00\x01\x00":
        return None
    width = data[6] or 256
    height = data[7] or 256
    return width, height
