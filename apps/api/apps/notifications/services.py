from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Iterable

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.accounts.models import TenantUserMembership, User
from apps.disclosures.models import TenantDisclosureItem
from apps.rbac.models import Permission
from apps.tenants.models import Tenant

from .models import Notification


@dataclass(frozen=True)
class ReminderRunResult:
    scanned_items: int
    recipient_count: int
    created_count: int
    existing_count: int

    def as_dict(self):
        return {
            "scanned_items": self.scanned_items,
            "recipient_count": self.recipient_count,
            "created_count": self.created_count,
            "existing_count": self.existing_count,
        }


def create_notification(
    *,
    tenant: Tenant,
    recipient_user: User,
    title: str,
    message: str = "",
    category: str = Notification.Category.SYSTEM,
    severity: str = Notification.Severity.INFO,
    action_url: str = "",
    source_obj=None,
    source_type: str = "",
    source_id=None,
    due_at=None,
    dedupe_key: str = "",
    metadata: dict | None = None,
) -> tuple[Notification, bool]:
    """Create a tenant-scoped notification with optional idempotency.

    If dedupe_key is provided, repeated reminder jobs do not create duplicate
    unread notifications for the same user/source/due-date combination.
    """

    if source_obj is not None:
        source_type = source_type or source_obj.__class__.__name__
        source_id = source_id or getattr(source_obj, "id", None)

    defaults = {
        "title": title,
        "message": message,
        "category": category,
        "severity": severity,
        "action_url": action_url,
        "source_type": source_type,
        "source_id": source_id,
        "due_at": due_at,
        "metadata": metadata or {},
    }
    if dedupe_key:
        notification, created = Notification.objects.update_or_create(
            tenant=tenant,
            recipient_user=recipient_user,
            dedupe_key=dedupe_key,
            defaults={**defaults, "status": Notification.Status.UNREAD},
        )
        return notification, created
    return Notification.objects.create(
        tenant=tenant,
        recipient_user=recipient_user,
        **defaults,
    ), True


def users_with_tenant_permission(tenant: Tenant, permission_code: str) -> list[User]:
    """Return active tenant users that hold a role with the given permission."""

    return list(
        User.objects.filter(
            memberships__tenant=tenant,
            memberships__status=TenantUserMembership.Status.ACTIVE,
            memberships__membership_roles__role__role_permissions__permission__code=permission_code,
            is_active=True,
        )
        .distinct()
        .order_by("email")
    )


def generate_disclosure_review_reminders(
    *,
    tenant: Tenant | None = None,
    window_days: int = 14,
) -> ReminderRunResult:
    """Create in-app notifications for disclosures due or overdue for review.

    The command is intentionally local-first and does not send external email.
    Later phases can attach email/SMS/WhatsApp delivery attempts to the same
    Notification rows.
    """

    now = timezone.now()
    cutoff = now + timedelta(days=window_days)
    queryset = TenantDisclosureItem.objects.filter(
        next_review_due_at__isnull=False,
        next_review_due_at__lte=cutoff,
    ).select_related("tenant", "definition", "definition__section")
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)

    created_count = 0
    existing_count = 0
    recipient_ids = set()

    with transaction.atomic():
        items = list(queryset)
        for item in items:
            recipients = users_with_tenant_permission(item.tenant, "disclosures.edit")
            approvers = users_with_tenant_permission(item.tenant, "disclosures.approve")
            recipients_by_id = {user.id: user for user in [*recipients, *approvers]}
            is_overdue = item.next_review_due_at <= now
            severity = Notification.Severity.CRITICAL if is_overdue else Notification.Severity.WARNING
            title_prefix = "Review overdue" if is_overdue else "Review due soon"
            due_date = item.next_review_due_at.date().isoformat()
            for user in recipients_by_id.values():
                recipient_ids.add(user.id)
                _, created = create_notification(
                    tenant=item.tenant,
                    recipient_user=user,
                    title=f"{title_prefix}: {item.definition.title}",
                    message=(
                        f"UGC disclosure item {item.definition.code} requires review "
                        f"by {due_date}. Current status: {item.status.replace('_', ' ')}."
                    ),
                    category=Notification.Category.DISCLOSURE_REVIEW,
                    severity=severity,
                    action_url=f"/dashboard/disclosures/{item.id}",
                    source_obj=item,
                    due_at=item.next_review_due_at,
                    dedupe_key=f"disclosure-review:{item.id}:{due_date}:{user.id}",
                    metadata={
                        "disclosure_item_id": str(item.id),
                        "definition_code": item.definition.code,
                        "section_code": item.definition.section.code,
                        "status": item.status,
                        "review_due_date": due_date,
                        "is_overdue": is_overdue,
                    },
                )
                if created:
                    created_count += 1
                else:
                    existing_count += 1

    return ReminderRunResult(
        scanned_items=len(items),
        recipient_count=len(recipient_ids),
        created_count=created_count,
        existing_count=existing_count,
    )


def notification_summary(tenant: Tenant, user: User):
    queryset = Notification.objects.for_tenant(tenant).filter(recipient_user=user)
    return {
        "total": queryset.count(),
        "unread": queryset.filter(status=Notification.Status.UNREAD).count(),
        "critical": queryset.filter(status=Notification.Status.UNREAD, severity=Notification.Severity.CRITICAL).count(),
        "warning": queryset.filter(status=Notification.Status.UNREAD, severity=Notification.Severity.WARNING).count(),
        "by_category": {
            row["category"]: row["count"]
            for row in queryset.values("category").annotate(count=Count("id"))
        },
    }
