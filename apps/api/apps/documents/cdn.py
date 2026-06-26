"""Provider-backed CDN invalidation boundary for public media.

The invalidation queue is deliberately provider-neutral. Production execution is
controlled by settings and defaults to dry-run to protect local development and
staging environments from accidental cache purges.
"""
from __future__ import annotations

import json
import time
from typing import Any
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.utils import timezone

from .models import CDNInvalidationRequest, DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event


def cdn_invalidation_policy_payload() -> dict[str, Any]:
    provider = (getattr(settings, "MEDIA_CDN_INVALIDATION_PROVIDER", "none") or "none").lower()
    enabled = bool(getattr(settings, "MEDIA_CDN_INVALIDATION_ENABLED", False))
    dry_run = bool(getattr(settings, "MEDIA_CDN_INVALIDATION_DRY_RUN", True))
    provider_payload = _provider_readiness(provider)
    configured = enabled and provider_payload["status"] == "ready"
    return {
        "enabled": enabled,
        "provider": provider,
        "dry_run": dry_run,
        "execution_mode": "dry_run" if dry_run else "provider",
        "status": "ready" if configured else "disabled" if not enabled else provider_payload["status"],
        "blockers": provider_payload.get("blockers") or [],
        "supported_providers": [
            CDNInvalidationRequest.Provider.CLOUDFLARE,
            CDNInvalidationRequest.Provider.AWS_CLOUDFRONT,
            CDNInvalidationRequest.Provider.GCP_CDN,
        ],
        "batch_size": int(getattr(settings, "MEDIA_CDN_INVALIDATION_BATCH_SIZE", 25)),
        "provider_config": provider_payload.get("config", {}),
        "note": "Set MEDIA_CDN_INVALIDATION_DRY_RUN=0 only after provider credentials are configured and tested.",
    }


def paths_for_asset(asset: FileAsset) -> list[str]:
    paths = []
    if asset.storage_path:
        paths.append(asset.storage_path)
        paths.append(f"/{asset.storage_path.lstrip('/')}")
    metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
    responsive = metadata.get("responsive") if isinstance(metadata.get("responsive"), dict) else {}
    for variant in responsive.get("variants") or []:
        if isinstance(variant, dict) and variant.get("storage_path"):
            value = str(variant["storage_path"])
            paths.extend([value, f"/{value.lstrip('/')}"])
    return sorted(set(paths))


def queue_cdn_invalidation_for_asset(asset: FileAsset, *, actor=None, paths: list[str] | None = None, reason: str = "") -> CDNInvalidationRequest | None:
    if asset.visibility != FileAsset.Visibility.PUBLIC:
        return None
    policy = cdn_invalidation_policy_payload()
    provider_choices = {choice for choice, _ in CDNInvalidationRequest.Provider.choices}
    provider = policy["provider"] if policy["provider"] in provider_choices else CDNInvalidationRequest.Provider.NONE
    request = CDNInvalidationRequest.objects.create(
        tenant=asset.tenant,
        asset=asset,
        requested_by=actor if getattr(actor, "is_authenticated", False) else None,
        provider=provider,
        status=CDNInvalidationRequest.Status.PENDING if policy["enabled"] else CDNInvalidationRequest.Status.SKIPPED,
        paths=paths or paths_for_asset(asset),
        reason=reason[:160],
        execution_mode=policy.get("execution_mode") or "dry_run",
        result={"policy": policy},
    )
    create_lifecycle_event(
        asset,
        DocumentLifecycleEvent.EventType.CDN_INVALIDATION_QUEUED,
        actor=actor,
        after={"request_id": str(request.id), "status": request.status, "provider": request.provider, "paths": request.paths, "execution_mode": request.execution_mode},
        note=reason or "CDN invalidation queued for public media.",
    )
    return request


def cdn_invalidation_queryset(*, tenant=None):
    qs = CDNInvalidationRequest.objects.select_related("tenant", "asset", "requested_by").order_by("-created_at")
    if tenant is not None:
        qs = qs.filter(tenant=tenant)
    return qs


def process_cdn_invalidation_requests(*, tenant=None, limit: int | None = None) -> dict[str, Any]:
    policy = cdn_invalidation_policy_payload()
    qs = CDNInvalidationRequest.objects.filter(status=CDNInvalidationRequest.Status.PENDING)
    if tenant is not None:
        qs = qs.filter(tenant=tenant)
    if limit:
        qs = qs[: int(limit)]
    checked = sent = failed = unsupported = dry_run = 0
    for row in qs:
        checked += 1
        try:
            if not policy["enabled"] or row.provider == CDNInvalidationRequest.Provider.NONE:
                row.status = CDNInvalidationRequest.Status.UNSUPPORTED
                row.error_message = "CDN invalidation provider is not enabled/configured."
                unsupported += 1
            elif policy.get("dry_run"):
                row.status = CDNInvalidationRequest.Status.SENT
                row.sent_at = timezone.now()
                row.completed_at = row.sent_at
                row.execution_mode = "dry_run"
                row.result = {**(row.result or {}), "dry_run": True, "paths": row.paths, "policy": policy}
                dry_run += 1
                sent += 1
            elif policy["status"] != "ready":
                row.status = CDNInvalidationRequest.Status.UNSUPPORTED
                row.error_message = "; ".join(policy.get("blockers") or ["provider_not_ready"])
                unsupported += 1
            else:
                response = _execute_provider_invalidation(row)
                row.status = CDNInvalidationRequest.Status.SENT
                row.sent_at = timezone.now()
                row.completed_at = row.sent_at if response.get("completed") else None
                row.execution_mode = "provider"
                row.provider_reference = str(response.get("reference") or "")[:200]
                row.result = {**(row.result or {}), "provider_response": response, "policy": policy}
                sent += 1
            row.save(update_fields=["status", "sent_at", "completed_at", "execution_mode", "provider_reference", "result", "error_message", "updated_at"])
            if row.asset_id:
                create_lifecycle_event(
                    row.asset,
                    DocumentLifecycleEvent.EventType.CDN_INVALIDATION_EXECUTED if row.status == CDNInvalidationRequest.Status.SENT else DocumentLifecycleEvent.EventType.CDN_INVALIDATION_COMPLETED,
                    actor=row.requested_by,
                    after={"request_id": str(row.id), "status": row.status, "provider": row.provider, "paths": row.paths, "execution_mode": row.execution_mode, "reference": row.provider_reference},
                    note="CDN invalidation request processed.",
                )
        except Exception as exc:  # pragma: no cover - provider dependent
            row.status = CDNInvalidationRequest.Status.FAILED
            row.error_message = str(exc)[:2000]
            row.result = {**(row.result or {}), "policy": policy, "exception": str(exc)[:2000]}
            row.save(update_fields=["status", "result", "error_message", "updated_at"])
            if row.asset_id:
                create_lifecycle_event(
                    row.asset,
                    DocumentLifecycleEvent.EventType.CDN_INVALIDATION_FAILED,
                    actor=row.requested_by,
                    after={"request_id": str(row.id), "status": row.status, "provider": row.provider, "error": row.error_message},
                    note="CDN invalidation request failed.",
                )
            failed += 1
    return {"checked": checked, "sent": sent, "unsupported": unsupported, "failed": failed, "dry_run": dry_run, "policy": policy}


def _provider_readiness(provider: str) -> dict[str, Any]:
    if provider == CDNInvalidationRequest.Provider.CLOUDFLARE:
        zone_id = getattr(settings, "MEDIA_CLOUDFLARE_ZONE_ID", "")
        token = getattr(settings, "MEDIA_CLOUDFLARE_API_TOKEN", "")
        blockers = []
        if not zone_id:
            blockers.append("cloudflare_zone_id_missing")
        if not token:
            blockers.append("cloudflare_api_token_missing")
        return {"status": "ready" if not blockers else "credentials_missing", "blockers": blockers, "config": {"zone_id_configured": bool(zone_id), "api_token_configured": bool(token)}}
    if provider == CDNInvalidationRequest.Provider.AWS_CLOUDFRONT:
        distribution_id = getattr(settings, "MEDIA_CLOUDFRONT_DISTRIBUTION_ID", "")
        blockers = []
        if not distribution_id:
            blockers.append("cloudfront_distribution_id_missing")
        try:
            import boto3  # noqa: F401
        except Exception:
            blockers.append("boto3_missing")
        return {"status": "ready" if not blockers else "credentials_missing", "blockers": blockers, "config": {"distribution_id_configured": bool(distribution_id)}}
    if provider == CDNInvalidationRequest.Provider.GCP_CDN:
        project = getattr(settings, "MEDIA_GCP_PROJECT", "")
        url_map = getattr(settings, "MEDIA_GCP_CDN_URL_MAP", "")
        blockers = []
        if not project:
            blockers.append("gcp_project_missing")
        if not url_map:
            blockers.append("gcp_cdn_url_map_missing")
        try:
            import googleapiclient.discovery  # noqa: F401
        except Exception:
            blockers.append("google_api_client_missing")
        return {"status": "ready" if not blockers else "credentials_missing", "blockers": blockers, "config": {"project_configured": bool(project), "url_map_configured": bool(url_map)}}
    if provider in {"", CDNInvalidationRequest.Provider.NONE}:
        return {"status": "not_configured", "blockers": ["provider_none"], "config": {}}
    return {"status": "unsupported_provider", "blockers": ["unsupported_provider"], "config": {"provider": provider}}


def _execute_provider_invalidation(row: CDNInvalidationRequest) -> dict[str, Any]:
    paths = _normalise_paths(row.paths)
    if row.provider == CDNInvalidationRequest.Provider.CLOUDFLARE:
        return _execute_cloudflare(paths)
    if row.provider == CDNInvalidationRequest.Provider.AWS_CLOUDFRONT:
        return _execute_cloudfront(paths)
    if row.provider == CDNInvalidationRequest.Provider.GCP_CDN:
        return _execute_gcp_cdn(paths)
    raise RuntimeError("Unsupported CDN invalidation provider.")


def _normalise_paths(paths: list[str]) -> list[str]:
    cleaned = []
    for path in paths or []:
        value = str(path or "").strip()
        if not value:
            continue
        if value.startswith("http://") or value.startswith("https://"):
            cleaned.append(value)
        else:
            cleaned.append(f"/{value.lstrip('/')}")
    return sorted(set(cleaned))


def _execute_cloudflare(paths: list[str]) -> dict[str, Any]:
    zone_id = getattr(settings, "MEDIA_CLOUDFLARE_ZONE_ID", "")
    token = getattr(settings, "MEDIA_CLOUDFLARE_API_TOKEN", "")
    if not zone_id or not token:
        raise RuntimeError("Cloudflare zone/token are not configured.")
    cdn_base = (getattr(settings, "MEDIA_CDN_BASE_URL", "") or "").rstrip("/")
    files = [path if path.startswith("http") else f"{cdn_base}{path}" for path in paths]
    payload = json.dumps({"files": files}).encode("utf-8")
    req = urlrequest.Request(
        f"https://api.cloudflare.com/client/v4/zones/{zone_id}/purge_cache",
        data=payload,
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urlrequest.urlopen(req, timeout=10) as response:  # nosec B310 - controlled provider URL
            body = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:  # pragma: no cover - network dependent
        body = exc.read().decode("utf-8", errors="ignore")[:1000]
        raise RuntimeError(f"Cloudflare invalidation failed: {exc.code} {body}") from exc
    except URLError as exc:  # pragma: no cover - network dependent
        raise RuntimeError(f"Cloudflare invalidation failed: {exc}") from exc
    return {"provider": "cloudflare", "completed": bool(body.get("success")), "reference": body.get("result", {}).get("id", ""), "response": body}


def _execute_cloudfront(paths: list[str]) -> dict[str, Any]:
    distribution_id = getattr(settings, "MEDIA_CLOUDFRONT_DISTRIBUTION_ID", "")
    if not distribution_id:
        raise RuntimeError("MEDIA_CLOUDFRONT_DISTRIBUTION_ID is not configured.")
    import boto3

    client = boto3.client("cloudfront")
    caller_reference = f"media-{int(time.time())}"
    response = client.create_invalidation(
        DistributionId=distribution_id,
        InvalidationBatch={
            "Paths": {"Quantity": len(paths), "Items": paths},
            "CallerReference": caller_reference,
        },
    )
    invalidation = response.get("Invalidation", {})
    return {"provider": "cloudfront", "completed": invalidation.get("Status") == "Completed", "reference": invalidation.get("Id", caller_reference), "response": invalidation}


def _execute_gcp_cdn(paths: list[str]) -> dict[str, Any]:
    project = getattr(settings, "MEDIA_GCP_PROJECT", "")
    url_map = getattr(settings, "MEDIA_GCP_CDN_URL_MAP", "")
    if not project or not url_map:
        raise RuntimeError("MEDIA_GCP_PROJECT/MEDIA_GCP_CDN_URL_MAP are not configured.")
    from googleapiclient import discovery

    service = discovery.build("compute", "v1")
    # Google Cloud CDN invalidates by path pattern. For multiple exact paths we
    # submit one operation per path and return their operation identifiers.
    operations = []
    for path in paths:
        operation = service.urlMaps().invalidateCache(project=project, urlMap=url_map, body={"path": path}).execute()
        operations.append(operation)
    references = [op.get("name") for op in operations if op.get("name")]
    return {"provider": "gcp_cdn", "completed": False, "reference": ",".join(references)[:200], "response": {"operations": operations}}
