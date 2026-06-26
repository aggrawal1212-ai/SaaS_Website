"""Provider webhook signature and origin validation helpers.

This module deliberately avoids provider SDK dependencies. It gives production
operators enforceable boundaries that are safe in local development:

* existing shared-token validation continues to work;
* optional HMAC-SHA256 protects generic webhook adapters;
* AWS SNS events can be constrained to known TopicArn values;
* GCS Pub/Sub/Eventarc events can be constrained by channel token/source.

Full AWS SNS certificate verification and Google OIDC verification can be added
behind these adapters without changing the API surface.
"""
from __future__ import annotations

import hmac
import hashlib
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from rest_framework.exceptions import ValidationError


def _truthy(name: str, default: bool = False) -> bool:
    value = getattr(settings, name, None)
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"1", "true", "yes", "on"}


def _csv_setting(name: str) -> list[str]:
    raw = str(getattr(settings, name, "") or "")
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class WebhookSignatureResult:
    status: str
    provider_hint: str
    checks: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        return {"status": self.status, "provider_hint": self.provider_hint, "checks": self.checks}


def direct_upload_provider_signature_policy_payload() -> dict[str, Any]:
    """Expose configured webhook-origin controls without leaking secrets."""

    return {
        "enabled": _truthy("MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED", False),
        "require_when_configured": _truthy("MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED", False),
        "hmac_sha256_configured": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET", "")),
        "aws_sns_topic_allowlist_configured": bool(_csv_setting("MEDIA_DIRECT_UPLOAD_AWS_SNS_TOPIC_ARNS")),
        "gcs_channel_token_configured": bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_GCS_CHANNEL_TOKEN", "")),
        "gcs_eventarc_source_allowlist_configured": bool(_csv_setting("MEDIA_DIRECT_UPLOAD_GCS_EVENTARC_SOURCES")),
        "supported_headers": [
            "X-Media-Signature: sha256=<hex>",
            "X-Media-Webhook-Signature: sha256=<hex>",
            "X-Goog-Channel-Token",
            "X-Cloud-Trace-Context / CloudEvents source metadata",
            "AWS SNS TopicArn payload allowlist",
        ],
    }


def validate_direct_upload_provider_webhook_signature(*, request, payload: dict[str, Any], raw_body: bytes | None = None) -> WebhookSignatureResult:
    """Validate optional provider/gateway signature constraints for the webhook.

    The function returns a structured result for audit logs. It raises a DRF
    ValidationError only when enforcement is configured and a check fails.
    """

    enabled = _truthy("MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED", False)
    required = _truthy("MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED", False)
    checks: list[dict[str, Any]] = []
    provider_hint = _provider_hint(payload)

    if not enabled:
        return WebhookSignatureResult(status="disabled", provider_hint=provider_hint, checks=[])

    failed: list[dict[str, Any]] = []
    passed = 0

    hmac_secret = str(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET", "") or "")
    if hmac_secret:
        signature = request.headers.get("X-Media-Signature") or request.headers.get("X-Media-Webhook-Signature") or ""
        check = _validate_hmac_signature(body=raw_body if raw_body is not None else (getattr(request, "body", b"") or b""), signature=signature, secret=hmac_secret)
        checks.append(check)
        if check["status"] == "passed":
            passed += 1
        else:
            failed.append(check)

    allowed_topics = set(_csv_setting("MEDIA_DIRECT_UPLOAD_AWS_SNS_TOPIC_ARNS"))
    topic_arn = str(payload.get("TopicArn") or payload.get("topicArn") or "")
    if allowed_topics:
        check = {"name": "aws_sns_topic", "status": "passed" if topic_arn in allowed_topics else "failed", "detail": topic_arn or "missing TopicArn"}
        checks.append(check)
        if check["status"] == "passed":
            passed += 1
        else:
            failed.append(check)

    gcs_channel_token = str(getattr(settings, "MEDIA_DIRECT_UPLOAD_GCS_CHANNEL_TOKEN", "") or "")
    if gcs_channel_token:
        provided = request.headers.get("X-Goog-Channel-Token") or request.query_params.get("gcs_token") or payload.get("channelToken") or ""
        ok = bool(provided) and hmac.compare_digest(str(provided), gcs_channel_token)
        check = {"name": "gcs_channel_token", "status": "passed" if ok else "failed", "detail": "present" if provided else "missing"}
        checks.append(check)
        if ok:
            passed += 1
        else:
            failed.append(check)

    allowed_sources = set(_csv_setting("MEDIA_DIRECT_UPLOAD_GCS_EVENTARC_SOURCES"))
    if allowed_sources:
        source = str(payload.get("source") or payload.get("ce-source") or request.headers.get("Ce-Source") or "")
        ok = bool(source) and source in allowed_sources
        check = {"name": "gcs_eventarc_source", "status": "passed" if ok else "failed", "detail": source or "missing source"}
        checks.append(check)
        if ok:
            passed += 1
        else:
            failed.append(check)

    if failed and required:
        raise ValidationError({"detail": "Direct-upload provider webhook signature/origin validation failed.", "checks": checks})
    if checks and failed:
        return WebhookSignatureResult(status="failed_not_enforced", provider_hint=provider_hint, checks=checks)
    if checks and passed:
        return WebhookSignatureResult(status="passed", provider_hint=provider_hint, checks=checks)
    if required:
        raise ValidationError({"detail": "Direct-upload provider webhook signature/origin validation is required but no configured check was available."})
    return WebhookSignatureResult(status="not_configured", provider_hint=provider_hint, checks=checks)


def _validate_hmac_signature(*, body: bytes, signature: str, secret: str) -> dict[str, Any]:
    if not signature:
        return {"name": "hmac_sha256", "status": "failed", "detail": "missing signature header"}
    raw = signature.strip()
    if raw.lower().startswith("sha256="):
        raw = raw.split("=", 1)[1]
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    ok = hmac.compare_digest(raw.lower(), expected.lower())
    return {"name": "hmac_sha256", "status": "passed" if ok else "failed", "detail": "valid" if ok else "invalid"}


def _provider_hint(payload: dict[str, Any]) -> str:
    if not isinstance(payload, dict):
        return "unknown"
    if payload.get("TopicArn") or payload.get("Message") or payload.get("Records"):
        return "aws_sns_or_s3"
    if payload.get("message") or payload.get("subscription") or payload.get("ce-source") or payload.get("source") or payload.get("type"):
        return "gcs_pubsub_or_eventarc"
    if payload.get("session_id") or payload.get("storage_path"):
        return "explicit"
    return "unknown"
