from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel


class RequestMetric(BaseModel):
    """Low-cardinality API request telemetry.

    This is a local-first observability foundation. It is not a replacement for
    a production metrics backend, but it gives the platform a durable tenant
    health signal before Prometheus/Sentry/log shipping are introduced.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="request_metrics",
    )
    actor_user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="request_metrics",
    )
    request_id = models.CharField(max_length=64, blank=True, db_index=True)
    method = models.CharField(max_length=12)
    path = models.CharField(max_length=512)
    host = models.CharField(max_length=255, blank=True)
    status_code = models.PositiveSmallIntegerField(default=0)
    duration_ms = models.FloatField(default=0)
    is_error = models.BooleanField(default=False)
    ip_address = models.CharField(max_length=64, blank=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "created_at"], name="obs_req_tenant_created_idx"),
            models.Index(fields=["tenant", "status_code"], name="obs_req_tenant_status_idx"),
            models.Index(fields=["path"], name="obs_req_path_idx"),
            models.Index(fields=["is_error", "created_at"], name="obs_req_error_created_idx"),
        ]

    def __str__(self):
        return f"{self.method} {self.path} {self.status_code} {self.duration_ms:.1f}ms"


class ErrorEvent(BaseModel):
    class Source(models.TextChoices):
        API = "api", "API"
        CELERY = "celery", "Background job"
        SYSTEM = "system", "System"

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"
        IGNORED = "ignored", "Ignored"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="error_events",
    )
    actor_user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="error_events",
    )
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.API)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.ERROR)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    request_id = models.CharField(max_length=64, blank=True, db_index=True)
    method = models.CharField(max_length=12, blank=True)
    path = models.CharField(max_length=512, blank=True)
    status_code = models.PositiveSmallIntegerField(default=500)
    exception_class = models.CharField(max_length=160)
    message = models.TextField(blank=True)
    fingerprint = models.CharField(max_length=128, db_index=True)
    traceback_hash = models.CharField(max_length=128, blank=True)
    context = models.JSONField(default=dict, blank=True)
    first_seen_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)
    occurrence_count = models.PositiveIntegerField(default=1)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="resolved_error_events",
    )

    class Meta:
        ordering = ["-last_seen_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="obs_error_tenant_status_idx"),
            models.Index(fields=["tenant", "severity"], name="obs_error_tenant_sev_idx"),
            models.Index(fields=["source", "status"], name="obs_error_source_status_idx"),
            models.Index(fields=["last_seen_at"], name="obs_error_last_seen_idx"),
        ]

    def __str__(self):
        return f"{self.source}:{self.severity}:{self.exception_class}:{self.status}"


class BackgroundJobMetric(BaseModel):
    class Status(models.TextChoices):
        STARTED = "started", "Started"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        RETRIED = "retried", "Retried"
        UNKNOWN = "unknown", "Unknown"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="background_job_metrics",
    )
    task_id = models.CharField(max_length=160, blank=True, db_index=True)
    task_name = models.CharField(max_length=255)
    queue = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.UNKNOWN)
    duration_ms = models.FloatField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_class = models.CharField(max_length=160, blank=True)
    error_message = models.TextField(blank=True)
    context = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="obs_job_tenant_status_idx"),
            models.Index(fields=["task_name", "status"], name="obs_job_task_status_idx"),
            models.Index(fields=["created_at"], name="obs_job_created_idx"),
        ]

    def __str__(self):
        return f"{self.task_name}:{self.status}:{self.duration_ms or 0:.1f}ms"


class AlertEvent(BaseModel):
    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RESOLVED = "resolved", "Resolved"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="alert_events",
    )
    alert_type = models.CharField(max_length=100)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.WARNING)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    source = models.CharField(max_length=100, blank=True)
    object_key = models.CharField(max_length=200, blank=True)
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True)
    context = models.JSONField(default=dict, blank=True)
    triggered_at = models.DateTimeField(default=timezone.now)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="acknowledged_alert_events",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="resolved_alert_events",
    )

    class Meta:
        ordering = ["-triggered_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="obs_alert_tenant_status_idx"),
            models.Index(fields=["tenant", "severity"], name="obs_alert_tenant_sev_idx"),
            models.Index(fields=["alert_type", "status"], name="obs_alert_type_status_idx"),
        ]

    def __str__(self):
        return f"{self.alert_type}:{self.severity}:{self.status}"

class PublicAnalyticsEvent(BaseModel):
    """Privacy-conscious public website analytics event.

    Events are tenant-scoped and intentionally low-cardinality. They keep enough
    operational product analytics for universities to improve public content
    without storing raw IP addresses or personal visitor identifiers.
    """

    class EventType(models.TextChoices):
        PAGE_VIEW = "page_view", "Page view"
        NOTICE_VIEW = "notice_view", "Notice view"
        DOCUMENT_VIEW = "document_view", "Document view"
        DOCUMENT_DOWNLOAD = "document_download", "Document download"
        SEARCH = "search", "Search"
        DISCLOSURE_VIEW = "disclosure_view", "Disclosure view"
        GALLERY_VIEW = "gallery_view", "Gallery view"
        CONTACT_VIEW = "contact_view", "Contact view"
        EXTERNAL_LINK_CLICK = "external_link_click", "External link click"
        CUSTOM = "custom", "Custom"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="public_analytics_events",
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices, db_index=True)
    request_id = models.CharField(max_length=64, blank=True, db_index=True)
    session_key = models.CharField(max_length=96, blank=True, db_index=True)
    path = models.CharField(max_length=512, blank=True)
    host = models.CharField(max_length=255, blank=True)
    canonical_url = models.CharField(max_length=1024, blank=True)
    referrer = models.CharField(max_length=1024, blank=True)
    user_agent = models.TextField(blank=True)
    ip_hash = models.CharField(max_length=128, blank=True, db_index=True)
    source_type = models.CharField(max_length=64, blank=True, db_index=True)
    source_id = models.UUIDField(null=True, blank=True, db_index=True)
    source_slug = models.CharField(max_length=160, blank=True)
    title = models.CharField(max_length=255, blank=True)
    search_query = models.CharField(max_length=160, blank=True, db_index=True)
    search_source_type = models.CharField(max_length=64, blank=True)
    result_count = models.PositiveIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-occurred_at", "-created_at"]
        indexes = [
            models.Index(fields=["tenant", "event_type", "occurred_at"], name="obs_pub_evt_type_time_idx"),
            models.Index(fields=["tenant", "source_type", "source_id"], name="obs_pub_evt_source_idx"),
            models.Index(fields=["tenant", "path", "occurred_at"], name="obs_pub_evt_path_time_idx"),
            models.Index(fields=["tenant", "search_query", "occurred_at"], name="obs_pub_evt_query_time_idx"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.event_type}:{self.path or self.source_type}"

class SupportNote(BaseModel):
    """Platform support note attached to one institution.

    This is intentionally not a tenant-admin collaboration thread yet. P9 uses
    it as a private platform support ledger for launch, domain, media, billing
    and incident handover. Tenant-facing support workflows can be added later.
    """

    class NoteType(models.TextChoices):
        GENERAL = "general", "General"
        INCIDENT = "incident", "Incident"
        DOMAIN = "domain", "Domain / DNS"
        LAUNCH = "launch", "Launch support"
        MEDIA = "media", "Media / storage"
        BILLING = "billing", "Billing"
        ACCESS = "access", "Access / user issue"

    class Priority(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        FOLLOW_UP = "follow_up", "Follow up"
        CLOSED = "closed", "Closed"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="support_notes",
    )
    author_user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="authored_support_notes",
    )
    note_type = models.CharField(max_length=24, choices=NoteType.choices, default=NoteType.GENERAL)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.INFO)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    title = models.CharField(max_length=255)
    body = models.TextField(blank=True)
    is_pinned = models.BooleanField(default=False)
    follow_up_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="obs_support_note_status_idx"),
            models.Index(fields=["tenant", "priority"], name="obs_support_note_prio_idx"),
            models.Index(fields=["follow_up_at"], name="obs_support_note_follow_idx"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.note_type}:{self.title}"


class SupportAccessGrant(BaseModel):
    """Auditable support access request/grant, without implementing impersonation.

    P9 records who requested/approved access, why, and for how long. Actual
    impersonation remains disabled until a future security review explicitly
    enables it with session isolation and step-up authentication.
    """

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="support_access_grants",
    )
    requested_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="requested_support_access_grants",
    )
    approved_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_support_access_grants",
    )
    revoked_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="revoked_support_access_grants",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED)
    scope = models.CharField(max_length=120, default="read_only_support")
    reason = models.TextField()
    starts_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    approved_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="obs_support_access_status_idx"),
            models.Index(fields=["requested_by", "status"], name="obs_support_access_req_idx"),
            models.Index(fields=["expires_at"], name="obs_support_access_exp_idx"),
        ]

    @property
    def is_currently_active(self):
        now = timezone.now()
        return self.status == self.Status.APPROVED and self.starts_at <= now <= self.expires_at

    def __str__(self):
        return f"{self.tenant_id}:{self.scope}:{self.status}"

