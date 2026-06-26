"""Document owner review/expiry reminder workflow.

This keeps document governance local-first: reminders create in-app
Notification rows, are idempotent per asset/date/user, and can be triggered by
management command, API, or Celery beat without external email dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import TenantUserMembership, User
from apps.tenants.models import Tenant

from .models import DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event
from .lifecycle import asset_snapshot


@dataclass(frozen=True)
class DocumentReminderResult:
    scanned_assets: int
    recipient_count: int
    created_count: int
    existing_count: int
    email_sent_count: int
    email_skipped_count: int
    email_error_count: int
    dry_run: bool
    rows: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        return {
            "scanned_assets": self.scanned_assets,
            "recipient_count": self.recipient_count,
            "created_count": self.created_count,
            "existing_count": self.existing_count,
            "email_sent_count": self.email_sent_count,
            "email_skipped_count": self.email_skipped_count,
            "email_error_count": self.email_error_count,
            "email_enabled": bool(getattr(settings, "DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED", False)),
            "dry_run": self.dry_run,
            "rows": self.rows,
        }


def document_review_queryset(*, tenant: Tenant | None = None, window_days: int | None = None):
    """Return active/current documents with review or expiry dates inside the window."""

    if window_days is None:
        window_days = int(getattr(settings, "DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS", 14))
    today = timezone.localdate()
    cutoff = today + timedelta(days=max(int(window_days), 0))
    queryset = FileAsset.objects.select_related("tenant", "category", "document_owner", "uploaded_by").exclude(
        lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]
    ).filter(
        review_due_at__isnull=False,
        review_due_at__lte=cutoff,
    ) | FileAsset.objects.select_related("tenant", "category", "document_owner", "uploaded_by").exclude(
        lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]
    ).filter(
        expires_at__isnull=False,
        expires_at__lte=cutoff,
    )
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    return queryset.distinct().order_by("tenant__slug", "review_due_at", "expires_at", "original_filename")


def send_document_review_reminders(*, tenant: Tenant | None = None, window_days: int | None = None, dry_run: bool = False) -> DocumentReminderResult:
    """Create idempotent notifications for document owners and document admins."""

    if not bool(getattr(settings, "DOCUMENT_REVIEW_REMINDERS_ENABLED", True)) and not dry_run:
        return DocumentReminderResult(scanned_assets=0, recipient_count=0, created_count=0, existing_count=0, email_sent_count=0, email_skipped_count=0, email_error_count=0, dry_run=dry_run, rows=[])
    queryset = list(document_review_queryset(tenant=tenant, window_days=window_days))
    created_count = 0
    existing_count = 0
    recipient_ids: set[str] = set()
    email_sent_count = 0
    email_skipped_count = 0
    email_error_count = 0
    rows: list[dict[str, Any]] = []

    with transaction.atomic():
        for asset in queryset:
            row = _asset_reminder_row(asset)
            recipients = _document_reminder_recipients(asset)
            rows.append({**row, "recipient_count": len(recipients), "dry_run": dry_run})
            for user in recipients:
                recipient_ids.add(str(user.id))
                if dry_run:
                    continue
                notification, created = _create_document_review_notification(asset=asset, user=user, row=row)
                if created:
                    created_count += 1
                    email_result = _maybe_send_document_review_email(asset=asset, user=user, row=row, notification=notification)
                    if email_result == "sent":
                        email_sent_count += 1
                    elif email_result == "error":
                        email_error_count += 1
                    else:
                        email_skipped_count += 1
                else:
                    existing_count += 1
                    email_skipped_count += 1
            if not dry_run and recipients:
                create_lifecycle_event(
                    asset,
                    DocumentLifecycleEvent.EventType.REVIEW_REMINDER_SENT,
                    after={**row, "recipient_count": len(recipients)},
                    note="Document owner review/expiry reminder generated.",
                )
    return DocumentReminderResult(
        scanned_assets=len(queryset),
        recipient_count=len(recipient_ids),
        created_count=created_count,
        existing_count=existing_count,
        email_sent_count=email_sent_count,
        email_skipped_count=email_skipped_count,
        email_error_count=email_error_count,
        dry_run=dry_run,
        rows=rows,
    )


def _asset_reminder_row(asset: FileAsset) -> dict[str, Any]:
    today = timezone.localdate()
    review_overdue = bool(asset.review_due_at and asset.review_due_at < today)
    expiry_overdue = bool(asset.expires_at and asset.expires_at < today)
    review_due_today = bool(asset.review_due_at and asset.review_due_at == today)
    expiry_due_today = bool(asset.expires_at and asset.expires_at == today)
    if expiry_overdue:
        urgency = "expired"
    elif review_overdue:
        urgency = "review_overdue"
    elif expiry_due_today:
        urgency = "expires_today"
    elif review_due_today:
        urgency = "review_due_today"
    elif asset.expires_at and (not asset.review_due_at or asset.expires_at <= asset.review_due_at):
        urgency = "expires_soon"
    else:
        urgency = "review_due_soon"
    return {
        "asset_id": str(asset.id),
        "tenant": getattr(asset.tenant, "slug", ""),
        "filename": asset.original_filename,
        "category": getattr(asset.category, "key", None),
        "visibility": asset.visibility,
        "lifecycle_status": asset.lifecycle_status,
        "review_due_at": asset.review_due_at.isoformat() if asset.review_due_at else None,
        "expires_at": asset.expires_at.isoformat() if asset.expires_at else None,
        "urgency": urgency,
        "snapshot": asset_snapshot(asset),
    }


def _document_reminder_recipients(asset: FileAsset) -> list[User]:
    recipients: list[User] = []
    if asset.document_owner_id and asset.document_owner and asset.document_owner.is_active:
        recipients.append(asset.document_owner)
    if asset.uploaded_by_id and asset.uploaded_by and asset.uploaded_by.is_active:
        recipients.append(asset.uploaded_by)
    try:
        from apps.notifications.services import users_with_tenant_permission

        recipients.extend(users_with_tenant_permission(asset.tenant, "documents.upload"))
        recipients.extend(users_with_tenant_permission(asset.tenant, "documents.archive"))
    except Exception:
        recipients.extend(
            User.objects.filter(
                memberships__tenant=asset.tenant,
                memberships__status=TenantUserMembership.Status.ACTIVE,
                is_active=True,
            ).order_by("email")[:3]
        )
    deduped = {user.id: user for user in recipients if user is not None}
    return list(deduped.values())


def _create_document_review_notification(*, asset: FileAsset, user: User, row: dict[str, Any]):
    from apps.notifications.models import Notification
    from apps.notifications.services import create_notification

    severity = Notification.Severity.CRITICAL if row["urgency"] in {"expired", "review_overdue"} else Notification.Severity.WARNING
    title = {
        "expired": "Document expired",
        "review_overdue": "Document review overdue",
        "expires_today": "Document expires today",
        "review_due_today": "Document review due today",
        "expires_soon": "Document expiry due soon",
        "review_due_soon": "Document review due soon",
    }.get(row["urgency"], "Document review reminder")
    due_value = row.get("expires_at") if row["urgency"].startswith("expire") or row["urgency"] == "expired" else row.get("review_due_at")
    due_at = None
    if due_value:
        due_date = datetime.fromisoformat(str(due_value)).date()
        due_at = timezone.make_aware(datetime.combine(due_date, time.min), timezone.get_current_timezone())
    return create_notification(
        tenant=asset.tenant,
        recipient_user=user,
        title=f"{title}: {asset.original_filename}",
        message=(
            f"{asset.original_filename} needs document-governance attention. "
            f"Review due: {row.get('review_due_at') or 'not set'}; expiry: {row.get('expires_at') or 'not set'}."
        ),
        category=Notification.Category.DOCUMENT,
        severity=severity,
        action_url="/dashboard/documents",
        source_obj=asset,
        due_at=due_at,
        dedupe_key=f"document-review:{asset.id}:{row.get('review_due_at') or 'none'}:{row.get('expires_at') or 'none'}:{user.id}",
        metadata={key: value for key, value in row.items() if key != "snapshot"},
    )


def _maybe_send_document_review_email(*, asset: FileAsset, user: User, row: dict[str, Any], notification) -> str:
    """Send optional email for newly-created review reminders.

    The default remains in-app only. When DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED=1,
    the same idempotency boundary used for Notification rows prevents repeated
    emails on recurring reminder runs. Failures are captured on notification
    metadata rather than aborting the reminder job.
    """

    if not bool(getattr(settings, "DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED", False)):
        return "skipped"
    if not getattr(user, "email", ""):
        return "skipped"

    subject_prefix = getattr(settings, "DOCUMENT_REVIEW_REMINDER_EMAIL_SUBJECT_PREFIX", "Document governance reminder")
    subject = f"{subject_prefix}: {asset.original_filename}"
    action_url = _absolute_action_url("/dashboard/documents")
    body = (
        f"{asset.original_filename} requires document-governance attention.\n\n"
        f"Institution: {getattr(asset.tenant, 'name', '')}\n"
        f"Visibility: {asset.visibility}\n"
        f"Category: {getattr(asset.category, 'name', 'Not set') or 'Not set'}\n"
        f"Review due: {row.get('review_due_at') or 'not set'}\n"
        f"Expiry: {row.get('expires_at') or 'not set'}\n"
        f"Urgency: {row.get('urgency')}\n\n"
        f"Open document manager: {action_url}\n"
    )
    metadata = notification.metadata if isinstance(notification.metadata, dict) else {}
    try:
        sent = send_mail(
            subject,
            body,
            getattr(settings, "DEFAULT_FROM_EMAIL", "webmaster@localhost"),
            [user.email],
            fail_silently=False,
        )
    except Exception as exc:  # pragma: no cover - depends on configured email backend
        metadata["email_delivery"] = {"status": "failed", "error": str(exc)[:500], "attempted_at": timezone.now().isoformat()}
        notification.metadata = metadata
        notification.save(update_fields=["metadata", "updated_at"])
        return "error"
    metadata["email_delivery"] = {"status": "sent" if sent else "skipped", "sent_at": timezone.now().isoformat()}
    notification.metadata = metadata
    notification.save(update_fields=["metadata", "updated_at"])
    return "sent" if sent else "skipped"


def _absolute_action_url(path: str) -> str:
    base = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    if not base:
        return path
    return f"{base}{path}"
