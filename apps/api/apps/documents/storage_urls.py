"""Storage URL abstraction for local, S3 and GCS-backed document delivery."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from urllib.parse import quote

from django.conf import settings
from django.utils import timezone

from .models import FileAsset

DEFAULT_SIGNED_URL_TTL_SECONDS = 15 * 60
DEFAULT_PUBLIC_CACHE_SECONDS = 60 * 60 * 24 * 30
DEFAULT_PRIVATE_CACHE_CONTROL = "no-store"


def storage_url_policy_payload() -> dict[str, Any]:
    return {
        "supported_backends": [choice for choice, _label in FileAsset.StorageBackend.choices],
        "default_backend": getattr(settings, "MEDIA_STORAGE_BACKEND", FileAsset.StorageBackend.LOCAL),
        "signed_url_ttl_seconds": int(getattr(settings, "MEDIA_SIGNED_URL_TTL_SECONDS", DEFAULT_SIGNED_URL_TTL_SECONDS)),
        "local_signed_urls": False,
        "cloud_signed_urls_ready": True,
        "cdn_base_url_configured": bool(getattr(settings, "MEDIA_CDN_BASE_URL", "")),
        "cache_control": cache_control_policy_payload(),
        "provider_settings": {
            "s3_bucket_configured": bool(getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")),
            "gcs_bucket_configured": bool(getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")),
        },
        "write_storage": _write_storage_policy(),
    }


def _write_storage_policy() -> dict[str, Any]:
    try:
        from .services import storage_write_policy_payload

        return storage_write_policy_payload()
    except Exception as exc:  # pragma: no cover - defensive policy payload
        return {"status": "unavailable", "error": str(exc)[:160]}


def cache_control_policy_payload() -> dict[str, Any]:
    public_seconds = int(getattr(settings, "MEDIA_PUBLIC_CACHE_SECONDS", DEFAULT_PUBLIC_CACHE_SECONDS))
    derivative_seconds = int(getattr(settings, "MEDIA_DERIVATIVE_CACHE_SECONDS", public_seconds))
    return {
        "public_cache_seconds": public_seconds,
        "derivative_cache_seconds": derivative_seconds,
        "public_cache_control": f"public, max-age={public_seconds}",
        "public_derivative_cache_control": f"public, max-age={derivative_seconds}, immutable",
        "private_cache_control": getattr(settings, "MEDIA_PRIVATE_CACHE_CONTROL", DEFAULT_PRIVATE_CACHE_CONTROL),
    }


def public_delivery_url_for_path(path: str) -> str | None:
    if not path:
        return None
    cdn_base = (getattr(settings, "MEDIA_CDN_BASE_URL", "") or "").rstrip("/")
    if cdn_base:
        return f"{cdn_base}/{quote(path)}"
    return settings.MEDIA_URL + path


def asset_access_url_payload(asset: FileAsset, *, request=None, disposition: str = "inline") -> dict[str, Any]:
    """Return a stable authorised download payload for the API boundary.

    Local storage cannot generate enforceable signed URLs. For S3/GCS this
    function uses optional SDKs when configured; otherwise it reports a concrete
    provider_status instead of fabricating a URL.
    """
    ttl = int(getattr(settings, "MEDIA_SIGNED_URL_TTL_SECONDS", DEFAULT_SIGNED_URL_TTL_SECONDS))
    expires_at = timezone.now() + timedelta(seconds=ttl)
    cache_policy = cache_control_policy_payload()
    cache_control = cache_policy["public_cache_control"] if asset.visibility == FileAsset.Visibility.PUBLIC else cache_policy["private_cache_control"]

    if asset.visibility == FileAsset.Visibility.PUBLIC and getattr(settings, "MEDIA_CDN_BASE_URL", ""):
        url = public_delivery_url_for_path(asset.storage_path)
        return {
            "url": url,
            "direct_url": settings.MEDIA_URL + asset.storage_path if asset.storage_path else None,
            "signed": False,
            "expires_at": None,
            "expires_in_seconds": None,
            "storage_backend": asset.storage_backend,
            "disposition": disposition,
            "provider_status": "cdn_public_url",
            "cache_control": cache_control,
            "cdn_enabled": True,
            "object_path": asset.storage_path,
        }

    if asset.storage_backend == FileAsset.StorageBackend.LOCAL:
        url = public_delivery_url_for_path(asset.storage_path) if asset.visibility == FileAsset.Visibility.PUBLIC else asset.local_admin_url
        direct_url = settings.MEDIA_URL + asset.storage_path if asset.storage_path else None
        if url and request is not None and url.startswith("/"):
            url = request.build_absolute_uri(url)
        if direct_url and request is not None and direct_url.startswith("/"):
            direct_url = request.build_absolute_uri(direct_url)
        return {
            "url": url,
            "direct_url": direct_url,
            "signed": False,
            "expires_at": None,
            "expires_in_seconds": None,
            "storage_backend": asset.storage_backend,
            "disposition": disposition,
            "provider_status": "local_direct_url" if url else "unavailable",
            "cache_control": cache_control,
            "cdn_enabled": bool(getattr(settings, "MEDIA_CDN_BASE_URL", "") and asset.visibility == FileAsset.Visibility.PUBLIC),
            "object_path": asset.storage_path,
        }

    if asset.storage_backend == FileAsset.StorageBackend.S3:
        payload = _s3_signed_url_payload(asset, ttl=ttl, disposition=disposition, cache_control=cache_control)
    elif asset.storage_backend == FileAsset.StorageBackend.GCS:
        payload = _gcs_signed_url_payload(asset, ttl=ttl, disposition=disposition, cache_control=cache_control)
    else:
        payload = {"url": None, "signed": False, "provider_status": "unsupported_backend"}

    payload.setdefault("expires_at", expires_at.isoformat())
    payload.setdefault("expires_in_seconds", ttl)
    payload.setdefault("storage_backend", asset.storage_backend)
    payload.setdefault("disposition", disposition)
    payload.setdefault("cache_control", cache_control)
    payload.setdefault("cdn_enabled", False)
    payload.setdefault("object_path", asset.storage_path)
    return payload


def _s3_signed_url_payload(asset: FileAsset, *, ttl: int, disposition: str, cache_control: str) -> dict[str, Any]:
    bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
    if not bucket:
        return {"url": None, "signed": False, "provider_status": "s3_bucket_not_configured"}
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except Exception:
        return {"url": None, "signed": False, "provider_status": "s3_sdk_missing"}

    try:
        client_kwargs: dict[str, Any] = {}
        region = getattr(settings, "MEDIA_S3_REGION", "") or getattr(settings, "AWS_S3_REGION_NAME", "")
        if region:
            client_kwargs["region_name"] = region
        client = boto3.client("s3", **client_kwargs)
        params = {
            "Bucket": bucket,
            "Key": asset.storage_path,
            "ResponseContentDisposition": _content_disposition(disposition, asset.original_filename),
            "ResponseCacheControl": cache_control,
        }
        url = client.generate_presigned_url("get_object", Params=params, ExpiresIn=ttl)
    except (BotoCoreError, ClientError, Exception) as exc:  # pragma: no cover - depends on optional SDK/config
        return {"url": None, "signed": False, "provider_status": "s3_signing_failed", "provider_error": str(exc)[:160]}
    return {"url": url, "signed": True, "provider_status": "s3_signed_url"}


def _gcs_signed_url_payload(asset: FileAsset, *, ttl: int, disposition: str, cache_control: str) -> dict[str, Any]:
    bucket_name = getattr(settings, "MEDIA_GCS_BUCKET", "") or getattr(settings, "GS_BUCKET_NAME", "")
    if not bucket_name:
        return {"url": None, "signed": False, "provider_status": "gcs_bucket_not_configured"}
    try:
        from google.cloud import storage
    except Exception:
        return {"url": None, "signed": False, "provider_status": "gcs_sdk_missing"}

    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(asset.storage_path)
        url = blob.generate_signed_url(
            version="v4",
            expiration=timedelta(seconds=ttl),
            method="GET",
            response_disposition=_content_disposition(disposition, asset.original_filename),
            response_type=asset.mime_type or None,
        )
    except Exception as exc:  # pragma: no cover - depends on optional SDK/config
        return {"url": None, "signed": False, "provider_status": "gcs_signing_failed", "provider_error": str(exc)[:160]}
    return {"url": url, "signed": True, "provider_status": "gcs_signed_url"}


def _content_disposition(disposition: str, filename: str) -> str:
    safe_disposition = "attachment" if disposition == "attachment" else "inline"
    safe_name = quote(filename or "download")
    return f"{safe_disposition}; filename*=UTF-8''{safe_name}"
