"""Provider event-driven direct-upload completion.

Supports explicit internal payloads, AWS S3 ObjectCreated records, AWS
EventBridge S3 object events, SNS-wrapped S3 notifications, Google Cloud
Storage finalize payloads, and Pub/Sub/Eventarc envelopes. The parser is
conservative: delete/remove events are rejected, ambiguous multi-object events
must be normalised before calling this API, object metadata is compared with the
prepared upload session, and auto-completion remains opt-in.
"""
from __future__ import annotations

import base64
import json
from typing import Any
from urllib.parse import unquote_plus

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .direct_uploads import complete_direct_upload_session, record_direct_upload_scan_callback, verify_direct_upload_object
from .models import DirectUploadSession, DocumentLifecycleEvent
from .services import create_lifecycle_event


SUPPORTED_EVENT_SHAPES = [
    "explicit",
    "aws_s3_object_created",
    "aws_s3_eventbridge_object_created",
    "aws_sns_wrapped_s3",
    "gcs_object_finalize",
    "gcs_pubsub_finalize",
    "gcs_eventarc_finalize",
]


CREATE_EVENT_NAMES = {
    "objectcreated:put",
    "objectcreated:post",
    "objectcreated:copy",
    "objectcreated:complete_multipart_upload",
    "object created",
    "google.cloud.storage.object.v1.finalized",
    "storage.objects.create",
    "storage#object",
    "finalize",
    "finalized",
}


DELETE_EVENT_MARKERS = ("delete", "removed", "archive", "restore", "metadataupdate", "acl", "tagging")


def direct_upload_event_policy_payload() -> dict[str, Any]:
    return {
        "enabled": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED", False)),
        "shared_secret_configured": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET", "")),
        "auto_complete_on_event": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT", False)),
        "require_object_exists": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS", True)),
        "require_clean_scan": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN", False)),
        "strict_metadata_match": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH", True)),
        "supported_event_shapes": SUPPORTED_EVENT_SHAPES,
    }


def validate_direct_upload_event_secret(provided_secret: str | None) -> None:
    expected = getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET", "")
    if expected and provided_secret != expected:
        raise ValidationError({"detail": "Invalid direct-upload event shared secret."})


def process_direct_upload_provider_event(*, payload: dict[str, Any], actor=None, secret: str | None = None) -> dict[str, Any]:
    validate_direct_upload_event_secret(secret)
    if not isinstance(payload, dict):
        raise ValidationError({"payload": "Provider event payload must be a JSON object."})
    event = _normalise_provider_event(payload)
    session = _session_for_event(event)

    mismatches = _event_session_mismatches(session, event)
    if mismatches and bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH", True)):
        raise ValidationError({"detail": "Direct-upload provider event does not match the prepared session.", "mismatches": mismatches})

    session.provider_event_reference = event.get("reference", "")[:200]
    session.provider_event_payload = _compact_payload(payload)
    session.provider_event_completed_at = timezone.now()
    session.save(update_fields=["provider_event_reference", "provider_event_payload", "provider_event_completed_at", "updated_at"])

    verification = verify_direct_upload_object(session)
    verification_mismatches = _event_verification_mismatches(event, verification)
    if verification_mismatches and bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH", True)):
        session.error_message = "Provider event object metadata did not match storage verification."
        session.save(update_fields=["error_message", "updated_at"])
        raise ValidationError({"detail": "Provider event object metadata did not match storage verification.", "mismatches": verification_mismatches, "verification": verification})

    if event.get("scan_status"):
        record_direct_upload_scan_callback(
            session,
            status=event["scan_status"],
            engine=event.get("scan_engine", "provider_event"),
            reference=event.get("scan_reference", event.get("reference", "")),
            metadata={"provider_event": event},
        )

    auto_complete = bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT", False))
    result: dict[str, Any] = {
        "session_id": str(session.id),
        "asset_id": str(session.asset_id or ""),
        "status": session.status,
        "event": event,
        "verification": verification,
        "mismatches": mismatches + verification_mismatches,
        "auto_complete_attempted": auto_complete,
        "completed": False,
    }
    if auto_complete and session.status == DirectUploadSession.Status.PREPARED:
        asset = complete_direct_upload_session(session, actor=actor or session.requested_by)
        result.update({"completed": True, "asset_id": str(asset.id), "status": DirectUploadSession.Status.COMPLETED})
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.DIRECT_UPLOAD_EVENT_COMPLETED,
            actor=actor or session.requested_by,
            after={"session_id": str(session.id), "event": event, "verification": verification, "mismatches": result["mismatches"]},
            note="Direct upload completed from provider object-created event.",
        )
    return result


def _normalise_provider_event(payload: dict[str, Any]) -> dict[str, Any]:
    payload = _unwrap_event_envelope(payload)

    # Explicit/internal payload. This is easiest for tests and for providers that
    # route through a small webhook adapter before reaching the SaaS API.
    if payload.get("session_id") or payload.get("storage_path"):
        event_name = str(payload.get("event_type") or payload.get("eventName") or payload.get("event") or "ObjectCreated").lower()
        _validate_create_event(event_name)
        return _event(
            shape="explicit",
            session_id=str(payload.get("session_id") or ""),
            storage_path=str(payload.get("storage_path") or ""),
            reference=str(payload.get("event_id") or payload.get("reference") or payload.get("id") or ""),
            size_bytes=payload.get("size_bytes") or payload.get("size"),
            checksum=payload.get("checksum") or payload.get("etag") or payload.get("eTag") or "",
            bucket=str(payload.get("bucket") or ""),
            event_name=event_name,
            scan_status=str(payload.get("scan_status") or "").lower() or "",
            scan_engine=str(payload.get("scan_engine") or ""),
            scan_reference=str(payload.get("scan_reference") or ""),
        )

    # AWS EventBridge S3 object-created event.
    detail = payload.get("detail") if isinstance(payload.get("detail"), dict) else None
    if detail and isinstance(detail.get("object"), dict):
        event_name = str(payload.get("detail-type") or detail.get("reason") or payload.get("source") or "").lower()
        _validate_create_event(event_name)
        obj = detail.get("object") or {}
        bucket = detail.get("bucket") or {}
        return _event(
            shape="aws_s3_eventbridge_object_created",
            session_id="",
            storage_path=unquote_plus(str(obj.get("key") or "")),
            reference=str(payload.get("id") or detail.get("request-id") or ""),
            size_bytes=obj.get("size"),
            checksum=str(obj.get("etag") or obj.get("eTag") or ""),
            bucket=str(bucket.get("name") if isinstance(bucket, dict) else bucket or ""),
            event_name=event_name,
            scan_status=str(payload.get("scan_status") or "").lower() or "",
            scan_engine=str(payload.get("scan_engine") or ""),
            scan_reference=str(payload.get("scan_reference") or ""),
        )

    # AWS S3 event notification.
    records = payload.get("Records")
    if isinstance(records, list) and records:
        if len(records) != 1:
            raise ValidationError({"payload": "Provider webhook accepts exactly one object event at a time."})
        record = records[0]
        event_name = str(record.get("eventName") or "").lower()
        _validate_create_event(event_name)
        s3 = record.get("s3") or {}
        obj = s3.get("object") or {}
        bucket = s3.get("bucket") or {}
        return _event(
            shape="aws_s3_object_created",
            session_id="",
            storage_path=unquote_plus(str(obj.get("key") or "")),
            reference=str(record.get("eventID") or record.get("responseElements", {}).get("x-amz-request-id") or event_name),
            size_bytes=obj.get("size"),
            checksum=str(obj.get("eTag") or obj.get("sequencer") or ""),
            bucket=str(bucket.get("name") or ""),
            event_name=event_name,
            scan_status=str(payload.get("scan_status") or "").lower() or "",
            scan_engine=str(payload.get("scan_engine") or ""),
            scan_reference=str(payload.get("scan_reference") or ""),
        )

    # Google Cloud Storage finalize event delivered directly, as CloudEvents, or
    # through Eventarc.
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if data.get("name") or data.get("objectId"):
        event_name = str(payload.get("type") or payload.get("eventType") or payload.get("kind") or data.get("eventType") or "google.cloud.storage.object.v1.finalized").lower()
        _validate_create_event(event_name)
        return _event(
            shape="gcs_eventarc_finalize" if payload.get("type") else "gcs_object_finalize",
            session_id="",
            storage_path=str(data.get("name") or data.get("objectId") or ""),
            reference=str(payload.get("id") or data.get("generation") or data.get("metageneration") or ""),
            size_bytes=data.get("size"),
            checksum=str(data.get("md5Hash") or data.get("crc32c") or ""),
            bucket=str(data.get("bucket") or payload.get("bucket") or ""),
            event_name=event_name,
            scan_status=str(payload.get("scan_status") or data.get("scan_status") or "").lower() or "",
            scan_engine=str(payload.get("scan_engine") or data.get("scan_engine") or ""),
            scan_reference=str(payload.get("scan_reference") or data.get("scan_reference") or ""),
        )
    raise ValidationError({"payload": "Unsupported provider event payload. Send session_id/storage_path, AWS S3 Records/EventBridge, SNS-wrapped S3, or GCS object data/PubSub/Eventarc."})


def _unwrap_event_envelope(payload: dict[str, Any]) -> dict[str, Any]:
    # AWS SNS envelope around S3 notifications.
    message = payload.get("Message")
    if isinstance(message, str) and message.strip().startswith("{"):
        try:
            nested = json.loads(message)
            if isinstance(nested, dict):
                nested.setdefault("_wrapped_shape", "aws_sns_wrapped_s3")
                return nested
        except ValueError:
            pass

    # Google Pub/Sub push envelope with base64 JSON data.
    message_obj = payload.get("message") if isinstance(payload.get("message"), dict) else None
    if message_obj and isinstance(message_obj.get("data"), str):
        try:
            decoded = base64.b64decode(message_obj["data"]).decode("utf-8")
            nested = json.loads(decoded)
            if isinstance(nested, dict):
                nested.setdefault("_wrapped_shape", "gcs_pubsub_finalize")
                return nested
        except Exception as exc:
            raise ValidationError({"payload": f"Could not decode Pub/Sub message data: {exc}"}) from exc
    return payload


def _event(**kwargs: Any) -> dict[str, Any]:
    event = dict(kwargs)
    if not event.get("storage_path") and not event.get("session_id"):
        raise ValidationError({"payload": "Provider event did not contain a storage path or session id."})
    if event.get("storage_path"):
        event["storage_path"] = str(event["storage_path"]).lstrip("/")
    if event.get("size_bytes") not in (None, ""):
        try:
            event["size_bytes"] = int(event["size_bytes"])
        except (TypeError, ValueError) as exc:
            raise ValidationError({"size_bytes": "Provider event size must be numeric."}) from exc
    else:
        event["size_bytes"] = None
    event["checksum"] = _normalise_checksum(event.get("checksum"))
    return event


def _validate_create_event(event_name: str) -> None:
    value = (event_name or "").lower().replace("s3:", "")
    if any(marker in value for marker in DELETE_EVENT_MARKERS):
        raise ValidationError({"event": "Only object-created/finalized events are accepted for direct-upload completion."})
    if value and not any(marker in value for marker in CREATE_EVENT_NAMES):
        # Providers use slightly different words. Accept empty object-create
        # defaults, but reject named events that are clearly not creation events.
        if "objectcreated" not in value and "final" not in value and "create" not in value and "put" not in value:
            raise ValidationError({"event": f"Unsupported direct-upload provider event type: {event_name}"})


def _session_for_event(event: dict[str, Any]) -> DirectUploadSession:
    qs = DirectUploadSession.objects.select_related("tenant", "asset", "requested_by", "category")
    session_id = event.get("session_id")
    storage_path = event.get("storage_path")
    if session_id:
        try:
            return qs.get(id=session_id)
        except DirectUploadSession.DoesNotExist as exc:
            raise ValidationError({"session_id": "Direct-upload session not found."}) from exc
    if storage_path:
        session = qs.filter(storage_path=storage_path).order_by("-created_at").first()
        if session is not None:
            return session
        raise ValidationError({"storage_path": "No direct-upload session matches this object path."})
    raise ValidationError({"payload": "Direct-upload provider event did not identify a session or storage path."})


def _event_session_mismatches(session: DirectUploadSession, event: dict[str, Any]) -> list[dict[str, Any]]:
    mismatches: list[dict[str, Any]] = []
    event_path = event.get("storage_path")
    if event_path and str(event_path).lstrip("/") != session.storage_path:
        mismatches.append({"field": "storage_path", "expected": session.storage_path, "actual": event_path})
    event_size = event.get("size_bytes")
    if event_size is not None and int(event_size) != int(session.size_bytes or 0):
        mismatches.append({"field": "size_bytes", "expected": int(session.size_bytes or 0), "actual": int(event_size)})
    return mismatches


def _event_verification_mismatches(event: dict[str, Any], verification: dict[str, Any]) -> list[dict[str, Any]]:
    mismatches: list[dict[str, Any]] = []
    event_size = event.get("size_bytes")
    verified_size = verification.get("size_bytes")
    if event_size is not None and verified_size is not None and int(event_size) != int(verified_size):
        mismatches.append({"field": "verified_size_bytes", "expected": int(event_size), "actual": int(verified_size)})
    event_checksum = _normalise_checksum(event.get("checksum"))
    verified_checksum = _normalise_checksum(verification.get("checksum") or verification.get("etag"))
    if event_checksum and verified_checksum and event_checksum != verified_checksum:
        mismatches.append({"field": "checksum", "expected": event_checksum, "actual": verified_checksum})
    return mismatches


def _normalise_checksum(value: Any) -> str:
    return str(value or "").strip().strip('"').replace("-", "").lower()[:128]


def _compact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        encoded = json.dumps(payload, default=str)
    except TypeError:
        return {"raw": str(payload)[:8000], "truncated": True}
    if len(encoded) <= 24000:
        return payload
    return {"raw_preview": encoded[:24000], "truncated": True}
