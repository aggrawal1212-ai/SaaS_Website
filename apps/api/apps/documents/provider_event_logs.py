"""Replayable direct-upload provider event logging."""
from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .direct_upload_events import _compact_payload, _normalise_provider_event, process_direct_upload_provider_event
from .models import DirectUploadProviderEventLog, DirectUploadSession, FileAsset


def provider_event_logs_policy_payload() -> dict[str, Any]:
    return {
        "retention_days": int(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_LOG_RETENTION_DAYS", 90)),
        "replay_enabled": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED", True)),
        "list_limit_max": 500,
    }


def provider_event_logs_queryset(*, tenant=None, status: str = ""):
    qs = DirectUploadProviderEventLog.objects.select_related("tenant", "session", "asset", "last_replayed_by").order_by("-created_at")
    if tenant is not None:
        qs = qs.filter(tenant=tenant)
    if status:
        qs = qs.filter(status=status)
    return qs


def process_and_log_provider_event(*, payload: dict[str, Any], actor=None, secret: str | None = None, signature_result: dict[str, Any] | None = None) -> dict[str, Any]:
    log = DirectUploadProviderEventLog.objects.create(
        provider=_provider_from_payload(payload),
        payload=_compact_payload(payload),
        signature_status=(signature_result or {}).get("status", "not_checked"),
        signature_detail=_signature_detail(signature_result or {}),
        status=DirectUploadProviderEventLog.Status.RECEIVED,
    )
    _try_attach_normalised_metadata(log, payload)
    try:
        result = process_direct_upload_provider_event(payload=payload, actor=actor, secret=secret)
    except Exception as exc:
        log.status = DirectUploadProviderEventLog.Status.FAILED
        log.error_message = str(exc)[:4000]
        log.result = {"error": str(exc)[:1000]}
        _try_attach_normalised_metadata(log, payload)
        log.save(update_fields=["status", "error_message", "result", "provider", "shape", "event_reference", "storage_path", "tenant", "session", "asset", "updated_at"])
        raise
    _attach_from_result(log, result)
    log.status = DirectUploadProviderEventLog.Status.PROCESSED
    log.result = result
    log.error_message = ""
    log.save(update_fields=["status", "result", "error_message", "provider", "shape", "event_reference", "storage_path", "tenant", "session", "asset", "updated_at"])
    return {**result, "event_log_id": str(log.id), "signature": signature_result or {}}


def replay_provider_event_log(*, log: DirectUploadProviderEventLog, actor=None) -> dict[str, Any]:
    if not bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED", True)):
        raise ValidationError({"detail": "Direct-upload provider event replay is disabled."})
    secret = getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET", "") or None
    try:
        result = process_direct_upload_provider_event(payload=log.payload, actor=actor, secret=secret)
    except Exception as exc:
        log.status = DirectUploadProviderEventLog.Status.FAILED
        log.error_message = str(exc)[:4000]
        log.replay_count += 1
        log.last_replayed_at = timezone.now()
        log.last_replayed_by = actor
        log.result = {"replay_error": str(exc)[:1000], "previous_result": log.result}
        log.save(update_fields=["status", "error_message", "replay_count", "last_replayed_at", "last_replayed_by", "result", "updated_at"])
        raise
    _attach_from_result(log, result)
    log.status = DirectUploadProviderEventLog.Status.REPLAYED
    log.error_message = ""
    log.replay_count += 1
    log.last_replayed_at = timezone.now()
    log.last_replayed_by = actor
    log.result = result
    log.save(update_fields=["status", "error_message", "replay_count", "last_replayed_at", "last_replayed_by", "result", "provider", "shape", "event_reference", "storage_path", "tenant", "session", "asset", "updated_at"])
    return {**result, "event_log_id": str(log.id), "replayed": True}


def _try_attach_normalised_metadata(log: DirectUploadProviderEventLog, payload: dict[str, Any]) -> None:
    try:
        event = _normalise_provider_event(payload)
    except Exception:
        return
    log.provider = _provider_from_shape(event.get("shape", ""))
    log.shape = event.get("shape", "")[:64]
    log.event_reference = event.get("reference", "")[:200]
    log.storage_path = event.get("storage_path", "")[:512]
    session_id = event.get("session_id")
    session = None
    if session_id:
        session = DirectUploadSession.objects.select_related("tenant", "asset").filter(id=session_id).first()
    elif log.storage_path:
        session = DirectUploadSession.objects.select_related("tenant", "asset").filter(storage_path=log.storage_path).order_by("-created_at").first()
    if session is not None:
        log.session = session
        log.tenant = session.tenant
        if session.asset_id:
            log.asset = session.asset


def _attach_from_result(log: DirectUploadProviderEventLog, result: dict[str, Any]) -> None:
    event = result.get("event") if isinstance(result.get("event"), dict) else {}
    if event:
        log.provider = _provider_from_shape(event.get("shape", ""))
        log.shape = event.get("shape", "")[:64]
        log.event_reference = event.get("reference", "")[:200]
        log.storage_path = event.get("storage_path", "")[:512]
    session_id = result.get("session_id")
    if session_id:
        session = DirectUploadSession.objects.select_related("tenant", "asset").filter(id=session_id).first()
        if session is not None:
            log.session = session
            log.tenant = session.tenant
            if session.asset_id:
                log.asset = session.asset
    asset_id = result.get("asset_id")
    if asset_id and not log.asset_id:
        asset = FileAsset.objects.select_related("tenant").filter(id=asset_id).first()
        if asset is not None:
            log.asset = asset
            log.tenant = asset.tenant


def _provider_from_payload(payload: dict[str, Any]) -> str:
    if not isinstance(payload, dict):
        return "unknown"
    if payload.get("Message") or payload.get("TopicArn") or payload.get("Records") or payload.get("detail-type"):
        return "s3"
    if payload.get("message") or payload.get("subscription") or payload.get("source") or payload.get("type"):
        return "gcs"
    return "explicit"


def _provider_from_shape(shape: str) -> str:
    if str(shape).startswith("aws"):
        return "s3"
    if str(shape).startswith("gcs"):
        return "gcs"
    return "explicit" if shape == "explicit" else "unknown"


def _signature_detail(signature: dict[str, Any]) -> str:
    checks = signature.get("checks") if isinstance(signature.get("checks"), list) else []
    if not checks:
        return ""
    return "; ".join(f"{item.get('name')}={item.get('status')}" for item in checks)[:255]
