"""Media billing/plan hooks.

These hooks do not charge tenants directly. They create idempotent, exportable
usage events and optionally push them to an external billing webhook.
"""
from __future__ import annotations

import csv
import json
from io import StringIO
from typing import Any
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone

from .models import DocumentLifecycleEvent, FileAsset, MediaBillingEvent
from .services import create_lifecycle_event


def billing_policy_payload() -> dict[str, Any]:
    enabled = bool(getattr(settings, "MEDIA_BILLING_HOOKS_ENABLED", False))
    webhook = getattr(settings, "MEDIA_BILLING_WEBHOOK_URL", "") or ""
    return {
        "enabled": enabled,
        "status": "ready" if enabled and webhook else "disabled" if not enabled else "webhook_missing",
        "webhook_configured": bool(webhook),
        "token_configured": bool(getattr(settings, "MEDIA_BILLING_WEBHOOK_TOKEN", "")),
        "export_limit": int(getattr(settings, "MEDIA_BILLING_EXPORT_LIMIT", 500)),
        "note": "Rows are always written locally; external billing webhook delivery is optional.",
    }


def record_media_billing_event(*, tenant, event_type: str, quantity: int = 1, unit: str = "count", asset: FileAsset | None = None, idempotency_key: str = "", metadata: dict[str, Any] | None = None) -> MediaBillingEvent | None:
    if tenant is None:
        return None
    defaults = {
        "asset": asset,
        "event_type": event_type,
        "quantity": int(quantity or 0),
        "unit": unit,
        "metadata": metadata or {},
    }
    if idempotency_key:
        row, _created = MediaBillingEvent.objects.update_or_create(
            tenant=tenant,
            idempotency_key=idempotency_key,
            defaults=defaults,
        )
    else:
        row = MediaBillingEvent.objects.create(tenant=tenant, **defaults)
    if asset is not None:
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.BILLING_EVENT_CREATED,
            after={"billing_event_id": str(row.id), "event_type": row.event_type, "quantity": row.quantity, "unit": row.unit},
            note="Media billing usage hook recorded.",
        )
    return row


def create_storage_snapshot_events(*, tenant=None) -> dict[str, Any]:
    from apps.tenants.models import Tenant

    tenants = [tenant] if tenant is not None else list(Tenant.objects.filter(status=Tenant.Status.ACTIVE))
    created = 0
    rows = []
    today = timezone.now().date().isoformat()
    for row_tenant in tenants:
        assets = FileAsset.objects.filter(tenant=row_tenant)
        total_bytes = assets.aggregate(total=Sum("size_bytes"))["total"] or 0
        asset_count = assets.count()
        event = record_media_billing_event(
            tenant=row_tenant,
            event_type=MediaBillingEvent.EventType.STORAGE_SNAPSHOT,
            quantity=int(total_bytes),
            unit="bytes",
            idempotency_key=f"storage-snapshot:{row_tenant.id}:{today}",
            metadata={"asset_count": asset_count, "snapshot_date": today},
        )
        if event:
            created += 1
            rows.append({"tenant": row_tenant.slug, "event_id": str(event.id), "quantity": event.quantity, "asset_count": asset_count})
    return {"created_or_updated": created, "rows": rows}


def media_billing_queryset(*, tenant=None, status: str = ""):
    qs = MediaBillingEvent.objects.select_related("tenant", "asset").order_by("-created_at")
    if tenant is not None:
        qs = qs.filter(tenant=tenant)
    if status:
        qs = qs.filter(status=status)
    return qs


def emit_media_billing_events(*, tenant=None, limit: int | None = None) -> dict[str, Any]:
    policy = billing_policy_payload()
    qs = MediaBillingEvent.objects.filter(status=MediaBillingEvent.Status.QUEUED).select_related("tenant", "asset").order_by("created_at")
    if tenant is not None:
        qs = qs.filter(tenant=tenant)
    if limit:
        qs = qs[: int(limit)]
    checked = sent = skipped = failed = 0
    for row in qs:
        checked += 1
        try:
            if policy["status"] != "ready":
                row.status = MediaBillingEvent.Status.SKIPPED
                row.error_message = "Billing webhook is not enabled/configured. Local row retained for export."
                skipped += 1
            else:
                response = _post_billing_webhook(row)
                row.status = MediaBillingEvent.Status.SENT
                row.external_reference = str(response.get("reference") or response.get("id") or "")[:200]
                row.metadata = {**(row.metadata or {}), "webhook_response": response}
                row.emitted_at = timezone.now()
                sent += 1
            row.save(update_fields=["status", "external_reference", "metadata", "emitted_at", "error_message", "updated_at"])
        except Exception as exc:  # pragma: no cover - network dependent
            row.status = MediaBillingEvent.Status.FAILED
            row.error_message = str(exc)[:2000]
            row.save(update_fields=["status", "error_message", "updated_at"])
            failed += 1
    return {"checked": checked, "sent": sent, "skipped": skipped, "failed": failed, "policy": policy}


def media_billing_csv_response(rows) -> HttpResponse:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["created_at", "tenant", "event_type", "status", "asset_id", "asset_filename", "quantity", "unit", "idempotency_key", "external_reference"])
    for row in rows:
        writer.writerow([
            row.created_at.isoformat() if row.created_at else "",
            getattr(row.tenant, "slug", ""),
            row.event_type,
            row.status,
            str(row.asset_id or ""),
            getattr(row.asset, "original_filename", ""),
            row.quantity,
            row.unit,
            row.idempotency_key,
            row.external_reference,
        ])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="media-billing-events.csv"'
    return response


def _post_billing_webhook(row: MediaBillingEvent) -> dict[str, Any]:
    url = getattr(settings, "MEDIA_BILLING_WEBHOOK_URL", "")
    token = getattr(settings, "MEDIA_BILLING_WEBHOOK_TOKEN", "")
    if not url:
        raise RuntimeError("MEDIA_BILLING_WEBHOOK_URL is not configured.")
    payload = {
        "id": str(row.id),
        "tenant": getattr(row.tenant, "slug", None),
        "tenant_id": str(row.tenant_id),
        "asset_id": str(row.asset_id or ""),
        "event_type": row.event_type,
        "quantity": row.quantity,
        "unit": row.unit,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "metadata": row.metadata or {},
    }
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urlrequest.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers=headers)
    try:
        with urlrequest.urlopen(req, timeout=10) as response:  # nosec B310 - configured outbound webhook
            body = response.read().decode("utf-8")
    except HTTPError as exc:  # pragma: no cover - network dependent
        body = exc.read().decode("utf-8", errors="ignore")[:1000]
        raise RuntimeError(f"Billing webhook failed: {exc.code} {body}") from exc
    except URLError as exc:  # pragma: no cover - network dependent
        raise RuntimeError(f"Billing webhook failed: {exc}") from exc
    try:
        return json.loads(body) if body else {"ok": True}
    except ValueError:
        return {"ok": True, "raw": body[:500]}
