"""Restricted-document access request and review helpers."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import DocumentLifecycleEvent, FileAsset, RestrictedDocumentAccessGrant
from .services import create_lifecycle_event


def restricted_access_queryset(*, tenant, asset=None):
    qs = RestrictedDocumentAccessGrant.objects.filter(tenant=tenant).select_related("tenant", "asset", "requested_by", "reviewed_by").order_by("-created_at")
    if asset is not None:
        qs = qs.filter(asset=asset)
    return qs


def has_active_restricted_access_grant(*, asset: FileAsset, user) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    now = timezone.now()
    return RestrictedDocumentAccessGrant.objects.filter(
        tenant=asset.tenant,
        asset=asset,
        requested_by=user,
        status=RestrictedDocumentAccessGrant.Status.APPROVED,
    ).filter(expires_at__isnull=True) .exists() or RestrictedDocumentAccessGrant.objects.filter(
        tenant=asset.tenant,
        asset=asset,
        requested_by=user,
        status=RestrictedDocumentAccessGrant.Status.APPROVED,
        expires_at__gt=now,
    ).exists()


def request_restricted_access(*, asset: FileAsset, actor, reason: str = "") -> RestrictedDocumentAccessGrant:
    if asset.visibility != FileAsset.Visibility.RESTRICTED:
        raise ValidationError({"detail": "Access requests are only required for restricted documents."})
    grant, created = RestrictedDocumentAccessGrant.objects.update_or_create(
        tenant=asset.tenant,
        asset=asset,
        requested_by=actor,
        status=RestrictedDocumentAccessGrant.Status.REQUESTED,
        defaults={"reason": reason[:4000]},
    )
    if created:
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.RESTRICTED_ACCESS_REQUESTED,
            actor=actor,
            after={"grant_id": str(grant.id), "reason": reason[:500]},
            note="Restricted document access requested.",
        )
        notify_restricted_access_request(grant)
    return grant


def review_restricted_access(*, grant: RestrictedDocumentAccessGrant, actor, decision: str, review_note: str = "", expires_at=None) -> RestrictedDocumentAccessGrant:
    decision = (decision or "").strip().lower()
    mapping = {
        "approve": RestrictedDocumentAccessGrant.Status.APPROVED,
        "approved": RestrictedDocumentAccessGrant.Status.APPROVED,
        "deny": RestrictedDocumentAccessGrant.Status.DENIED,
        "denied": RestrictedDocumentAccessGrant.Status.DENIED,
        "revoke": RestrictedDocumentAccessGrant.Status.REVOKED,
        "revoked": RestrictedDocumentAccessGrant.Status.REVOKED,
    }
    if decision not in mapping:
        raise ValidationError({"decision": "Use approve, deny, or revoke."})
    previous = grant.status
    grant.status = mapping[decision]
    grant.reviewed_by = actor if getattr(actor, "is_authenticated", False) else None
    grant.review_note = review_note
    grant.reviewed_at = timezone.now()
    if grant.status == RestrictedDocumentAccessGrant.Status.APPROVED:
        grant.expires_at = expires_at or (timezone.now() + timedelta(days=int(getattr(settings, "RESTRICTED_DOCUMENT_ACCESS_DEFAULT_DAYS", 30))))
    grant.save(update_fields=["status", "reviewed_by", "review_note", "reviewed_at", "expires_at", "updated_at"])
    event_type = {
        RestrictedDocumentAccessGrant.Status.APPROVED: DocumentLifecycleEvent.EventType.RESTRICTED_ACCESS_APPROVED,
        RestrictedDocumentAccessGrant.Status.DENIED: DocumentLifecycleEvent.EventType.RESTRICTED_ACCESS_DENIED,
        RestrictedDocumentAccessGrant.Status.REVOKED: DocumentLifecycleEvent.EventType.RESTRICTED_ACCESS_REVOKED,
    }[grant.status]
    create_lifecycle_event(
        grant.asset,
        event_type,
        actor=actor,
        before={"status": previous},
        after={"grant_id": str(grant.id), "status": grant.status, "expires_at": grant.expires_at.isoformat() if grant.expires_at else None},
        note="Restricted document access reviewed.",
    )
    notify_restricted_access_review(grant)
    return grant


def notify_restricted_access_request(grant: RestrictedDocumentAccessGrant) -> dict[str, Any]:
    """Notify document owner/uploader and restricted-document reviewers."""
    recipients = []
    asset = grant.asset
    if asset.document_owner_id:
        recipients.append(asset.document_owner)
    if asset.uploaded_by_id:
        recipients.append(asset.uploaded_by)
    try:
        from apps.notifications.services import create_notification, users_with_tenant_permission
        from apps.notifications.models import Notification

        reviewers = users_with_tenant_permission(grant.tenant, "documents.view_restricted")
        recipients_by_id = {user.id: user for user in [*recipients, *reviewers] if user is not None}
        created = 0
        for user in recipients_by_id.values():
            _, was_created = create_notification(
                tenant=grant.tenant,
                recipient_user=user,
                title="Restricted document access requested",
                message=f"{grant.requested_by.email} requested access to {asset.original_filename}.",
                category=Notification.Category.DOCUMENT,
                severity=Notification.Severity.WARNING,
                action_url="/dashboard/documents",
                source_obj=grant,
                dedupe_key=f"restricted-access-request:{grant.id}:{user.id}",
                metadata={"grant_id": str(grant.id), "asset_id": str(asset.id), "requester_email": grant.requested_by.email},
            )
            created += int(was_created)
        create_lifecycle_event(asset, DocumentLifecycleEvent.EventType.NOTIFICATION_SENT, after={"grant_id": str(grant.id), "notification_type": "request", "recipient_count": len(recipients_by_id), "created_count": created}, note="Restricted access request notification queued.")
        return {"recipient_count": len(recipients_by_id), "created_count": created}
    except Exception as exc:  # pragma: no cover - notification app/runtime dependent
        grant.notification_status = "failed"
        grant.notification_error = str(exc)[:2000]
        grant.save(update_fields=["notification_status", "notification_error", "updated_at"])
        return {"recipient_count": 0, "created_count": 0, "error": str(exc)[:200]}


def notify_restricted_access_review(grant: RestrictedDocumentAccessGrant) -> dict[str, Any]:
    if not bool(getattr(settings, "RESTRICTED_DOCUMENT_NOTIFY_ON_REVIEW", True)):
        grant.notification_status = "disabled"
        grant.save(update_fields=["notification_status", "updated_at"])
        return {"status": "disabled"}
    try:
        from apps.notifications.services import create_notification
        from apps.notifications.models import Notification

        severity = Notification.Severity.SUCCESS if grant.status == RestrictedDocumentAccessGrant.Status.APPROVED else Notification.Severity.INFO
        _, created = create_notification(
            tenant=grant.tenant,
            recipient_user=grant.requested_by,
            title=f"Restricted document access {grant.status.replace('_', ' ')}",
            message=f"Your request for {grant.asset.original_filename} was {grant.status.replace('_', ' ')}.",
            category=Notification.Category.DOCUMENT,
            severity=severity,
            action_url="/dashboard/documents",
            source_obj=grant,
            dedupe_key=f"restricted-access-review:{grant.id}:{grant.status}:{grant.requested_by_id}",
            metadata={"grant_id": str(grant.id), "asset_id": str(grant.asset_id), "status": grant.status, "expires_at": grant.expires_at.isoformat() if grant.expires_at else None},
        )
        grant.notification_status = "sent"
        grant.notification_sent_at = timezone.now()
        grant.notification_error = ""
        grant.save(update_fields=["notification_status", "notification_sent_at", "notification_error", "updated_at"])
        create_lifecycle_event(grant.asset, DocumentLifecycleEvent.EventType.NOTIFICATION_SENT, after={"grant_id": str(grant.id), "notification_type": "review", "created": created, "status": grant.status}, note="Restricted access review notification queued.")
        return {"status": "sent", "created": created}
    except Exception as exc:  # pragma: no cover - notification app/runtime dependent
        grant.notification_status = "failed"
        grant.notification_error = str(exc)[:2000]
        grant.save(update_fields=["notification_status", "notification_error", "updated_at"])
        return {"status": "failed", "error": str(exc)[:200]}


def restricted_access_summary(*, tenant) -> dict[str, Any]:
    qs = RestrictedDocumentAccessGrant.objects.filter(tenant=tenant)
    return {
        "requested": qs.filter(status=RestrictedDocumentAccessGrant.Status.REQUESTED).count(),
        "approved": qs.filter(status=RestrictedDocumentAccessGrant.Status.APPROVED).count(),
        "denied": qs.filter(status=RestrictedDocumentAccessGrant.Status.DENIED).count(),
        "revoked": qs.filter(status=RestrictedDocumentAccessGrant.Status.REVOKED).count(),
        "notifications_failed": qs.filter(notification_status="failed").count(),
    }
