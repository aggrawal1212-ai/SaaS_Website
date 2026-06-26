from django.db import models
from django.db.models import Q

from apps.core.models import TenantOwnedModel


class Notification(TenantOwnedModel):
    """Tenant-scoped in-app notification.

    This is deliberately delivery-channel neutral. Email/SMS/WhatsApp can be
    added later as delivery attempts without changing the tenant notification
    inbox contract.
    """

    class Category(models.TextChoices):
        DISCLOSURE_REVIEW = "disclosure_review"
        WORKFLOW = "workflow"
        DOCUMENT = "document"
        SYSTEM = "system"

    class Severity(models.TextChoices):
        INFO = "info"
        SUCCESS = "success"
        WARNING = "warning"
        CRITICAL = "critical"

    class Status(models.TextChoices):
        UNREAD = "unread"
        READ = "read"
        ARCHIVED = "archived"

    recipient_user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="notifications"
    )
    category = models.CharField(max_length=32, choices=Category.choices, default=Category.SYSTEM)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.INFO)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.UNREAD)
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True)
    action_url = models.CharField(max_length=500, blank=True)
    source_type = models.CharField(max_length=100, blank=True)
    source_id = models.UUIDField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "recipient_user", "status", "created_at"]),
            models.Index(fields=["tenant", "category", "severity"]),
            models.Index(fields=["tenant", "due_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "recipient_user", "dedupe_key"],
                condition=~Q(dedupe_key=""),
                name="uniq_notification_tenant_user_dedupe",
            ),
        ]

    def __str__(self):
        return f"{self.tenant.slug}:{self.recipient_user.email}:{self.title}"
