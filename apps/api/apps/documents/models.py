from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class DocumentCategory(BaseModel):
    """Tenant-owned public/private document taxonomy for website downloads.

    Categories keep file classification configurable per university while
    avoiding hard-coded buckets such as syllabus, tender, RTI, or NAAC.
    """

    class Audience(models.TextChoices):
        PUBLIC = "public", "Public"
        STUDENT = "student", "Student"
        FACULTY = "faculty", "Faculty"
        STAFF = "staff", "Staff"
        ADMIN = "admin", "Administration"
        COMPLIANCE = "compliance", "Compliance"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="document_categories"
    )
    key = models.SlugField(max_length=80)
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    audience = models.CharField(max_length=24, choices=Audience.choices, default=Audience.PUBLIC)
    public_by_default = models.BooleanField(default=False)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sequence", "name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "key"], name="uniq_document_category_tenant_key"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.key}"


class FileAsset(BaseModel):
    """File metadata. tenant is nullable only for platform-owned files.

    Storage path rule (project plan 20.6):
      public:   tenants/{tenant_id}/public/{file_id}/{filename}
      private:  tenants/{tenant_id}/private/{file_id}/{filename}
      platform: platform/{file_id}/{filename}
    """

    class StorageBackend(models.TextChoices):
        LOCAL = "local"
        S3 = "s3"
        GCS = "gcs"

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        TENANT_PRIVATE = "tenant_private", "Tenant Private"
        RESTRICTED = "restricted", "Restricted"

    class LifecycleStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        REVIEW_DUE = "review_due", "Review due"
        EXPIRED = "expired", "Expired"
        ARCHIVED = "archived", "Archived"
        REPLACED = "replaced", "Replaced"

    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="file_assets"
    )
    category = models.ForeignKey(
        "documents.DocumentCategory",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assets",
    )
    uploaded_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="file_assets"
    )
    document_owner = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="owned_file_assets",
        help_text="Tenant user accountable for review/replacement of this document.",
    )
    storage_backend = models.CharField(
        max_length=8, choices=StorageBackend.choices, default=StorageBackend.LOCAL
    )
    storage_path = models.CharField(max_length=512, blank=True)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=128, blank=True)
    size_bytes = models.BigIntegerField(default=0)
    visibility = models.CharField(
        max_length=16, choices=Visibility.choices, default=Visibility.TENANT_PRIVATE
    )
    lifecycle_status = models.CharField(
        max_length=16, choices=LifecycleStatus.choices, default=LifecycleStatus.ACTIVE
    )
    archived_at = models.DateTimeField(null=True, blank=True)
    archive_retention_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Earliest time when an archived file can be physically purged.",
    )
    physical_deleted_at = models.DateTimeField(null=True, blank=True)
    review_due_at = models.DateField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    version_number = models.PositiveIntegerField(default=1)
    public_download_count = models.PositiveIntegerField(default=0)
    last_public_downloaded_at = models.DateTimeField(null=True, blank=True)
    is_current_version = models.BooleanField(default=True)
    replaced_by = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="replaced_assets",
    )
    checksum = models.CharField(max_length=128, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    @property
    def public_url(self):
        if self.visibility != self.Visibility.PUBLIC or not self.storage_path:
            return None
        return settings.MEDIA_URL + self.storage_path

    @property
    def local_admin_url(self):
        if not settings.DEBUG or not self.storage_path:
            return None
        return settings.MEDIA_URL + self.storage_path

    def build_storage_path(self):
        from .services import build_storage_path

        return build_storage_path(self)

    def save(self, *args, **kwargs):
        if not self.storage_path:
            self.storage_path = self.build_storage_path()
        super().save(*args, **kwargs)


class FileAssetVersion(BaseModel):
    """Immutable snapshot of a FileAsset before its binary file is replaced.

    FileAsset remains the canonical public/document record; this table preserves
    enough previous-file state to audit replacements and recover older versions.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="file_asset_versions"
    )
    asset = models.ForeignKey(FileAsset, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=128, blank=True)
    size_bytes = models.BigIntegerField(default=0)
    storage_backend = models.CharField(max_length=8, choices=FileAsset.StorageBackend.choices, default=FileAsset.StorageBackend.LOCAL)
    storage_path = models.CharField(max_length=512, blank=True)
    checksum = models.CharField(max_length=128, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    uploaded_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="uploaded_file_asset_versions"
    )
    replaced_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_file_asset_versions"
    )
    change_reason = models.CharField(max_length=255, blank=True)
    preserved_public_url = models.BooleanField(default=False)

    class Meta:
        ordering = ["-version_number", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["asset", "version_number"], name="uniq_file_asset_version_number"),
        ]

    def __str__(self):
        return f"{self.asset_id}:v{self.version_number}"


class DocumentLifecycleEvent(BaseModel):
    """Document-specific lifecycle audit trail used by media/document governance.

    The global audit log remains the cross-module activity feed; this table gives
    the document manager a direct timeline for replacements, review status, and
    download/access events.
    """

    class EventType(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        UPDATED = "updated", "Updated"
        VISIBILITY_CHANGED = "visibility_changed", "Visibility changed"
        FILE_REPLACED = "file_replaced", "File replaced"
        REVIEW_DUE = "review_due", "Review due"
        EXPIRED = "expired", "Expired"
        ARCHIVED = "archived", "Archived"
        DOWNLOADED = "downloaded", "Downloaded"
        PUBLIC_DOWNLOADED = "public_downloaded", "Public downloaded"
        DERIVATIVES_QUEUED = "derivatives_queued", "Derivatives queued"
        DERIVATIVES_GENERATED = "derivatives_generated", "Derivatives generated"
        DERIVATIVES_FAILED = "derivatives_failed", "Derivatives failed"
        DERIVATIVES_CLEANED = "derivatives_cleaned", "Derivatives cleaned"
        METADATA_REPAIRED = "metadata_repaired", "Metadata repaired"
        MEDIA_JOB_QUEUED = "media_job_queued", "Media job queued"
        MEDIA_JOB_STARTED = "media_job_started", "Media job started"
        MEDIA_JOB_RETRIED = "media_job_retried", "Media job retried"
        MEDIA_JOB_COMPLETED = "media_job_completed", "Media job completed"
        MEDIA_JOB_FAILED = "media_job_failed", "Media job failed"
        ARCHIVE_PURGED = "archive_purged", "Archive purged"
        DIRECT_UPLOAD_VERIFIED = "direct_upload_verified", "Direct upload verified"
        DIRECT_UPLOAD_SCAN = "direct_upload_scan", "Direct upload scan"
        QUOTA_BLOCKED = "quota_blocked", "Quota blocked"
        BULK_UPDATED = "bulk_updated", "Bulk updated"
        BULK_ARCHIVED = "bulk_archived", "Bulk archived"
        CDN_INVALIDATION_QUEUED = "cdn_invalidation_queued", "CDN invalidation queued"
        CDN_INVALIDATION_COMPLETED = "cdn_invalidation_completed", "CDN invalidation completed"
        CDN_INVALIDATION_EXECUTED = "cdn_invalidation_executed", "CDN invalidation executed"
        CDN_INVALIDATION_FAILED = "cdn_invalidation_failed", "CDN invalidation failed"
        SCAN_WEBHOOK_RECEIVED = "scan_webhook_received", "Scan webhook received"
        STORAGE_LIFECYCLE_APPLIED = "storage_lifecycle_applied", "Storage lifecycle applied"
        BILLING_EVENT_CREATED = "billing_event_created", "Billing event created"
        NOTIFICATION_SENT = "notification_sent", "Notification sent"
        REVIEW_REMINDER_SENT = "review_reminder_sent", "Review reminder sent"
        METADATA_IMPORTED = "metadata_imported", "Metadata imported"
        METADATA_EXPORTED = "metadata_exported", "Metadata exported"
        DIRECT_UPLOAD_EVENT_COMPLETED = "direct_upload_event_completed", "Direct upload event completed"
        PROVIDER_CHECKLIST_RUN = "provider_checklist_run", "Provider checklist run"
        RESTRICTED_ACCESS_REQUESTED = "restricted_access_requested", "Restricted access requested"
        RESTRICTED_ACCESS_APPROVED = "restricted_access_approved", "Restricted access approved"
        RESTRICTED_ACCESS_DENIED = "restricted_access_denied", "Restricted access denied"
        RESTRICTED_ACCESS_REVOKED = "restricted_access_revoked", "Restricted access revoked"

    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="document_lifecycle_events"
    )
    asset = models.ForeignKey(FileAsset, on_delete=models.CASCADE, related_name="lifecycle_events")
    actor = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="document_lifecycle_events"
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    before_data = models.JSONField(default=dict, blank=True)
    after_data = models.JSONField(default=dict, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "event_type"]),
            models.Index(fields=["asset", "event_type"]),
        ]

    def __str__(self):
        return f"{self.asset_id}:{self.event_type}"


class MediaJob(BaseModel):
    """Tenant-scoped asynchronous media operation tracked outside request/response.

    The project remains local-first, so jobs can run synchronously through a
    management command. When Celery is configured, the same rows are dispatched
    to a worker and remain inspectable/retryable from the document manager.
    """

    class JobType(models.TextChoices):
        DERIVATIVE_GENERATE = "derivative_generate", "Generate derivatives"
        DERIVATIVE_QUEUE = "derivative_queue", "Queue derivatives"
        METADATA_REPAIR = "metadata_repair", "Repair metadata"
        ARCHIVE_PURGE = "archive_purge", "Purge archived file"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="media_jobs"
    )
    asset = models.ForeignKey(FileAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="media_jobs")
    job_type = models.CharField(max_length=32, choices=JobType.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    priority = models.PositiveSmallIntegerField(default=50)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_media_jobs"
    )
    last_error = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["priority", "created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "job_type"]),
            models.Index(fields=["asset", "status"]),
        ]

    def __str__(self):
        return f"{self.job_type}:{self.status}:{self.asset_id or 'tenant'}"


class DirectUploadSession(BaseModel):
    """Pre-authorised direct-to-object-storage upload contract.

    P7 Part 07 keeps this as a preparation boundary: local storage reports direct
    upload as unsupported, while S3/GCS can return provider-specific signed
    upload instructions when SDKs and buckets are configured. Completing a
    session creates the FileAsset metadata row after the object exists in cloud
    storage.
    """

    class Provider(models.TextChoices):
        LOCAL = "local", "Local"
        S3 = "s3", "Amazon S3"
        GCS = "gcs", "Google Cloud Storage"

    class Status(models.TextChoices):
        PREPARED = "prepared", "Prepared"
        UNSUPPORTED = "unsupported", "Unsupported"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"
        FAILED = "failed", "Failed"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="direct_upload_sessions"
    )
    asset = models.ForeignKey(
        FileAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_upload_sessions"
    )
    requested_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_upload_sessions"
    )
    provider = models.CharField(max_length=12, choices=Provider.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PREPARED)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=128, blank=True)
    size_bytes = models.BigIntegerField(default=0)
    visibility = models.CharField(
        max_length=16, choices=FileAsset.Visibility.choices, default=FileAsset.Visibility.TENANT_PRIVATE
    )
    category = models.ForeignKey(
        "documents.DocumentCategory",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="direct_upload_sessions",
    )
    storage_path = models.CharField(max_length=512, blank=True)
    upload_url = models.TextField(blank=True)
    upload_fields = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    policy = models.JSONField(default=dict, blank=True)
    expires_at = models.DateTimeField()
    completed_at = models.DateTimeField(null=True, blank=True)
    object_verified_at = models.DateTimeField(null=True, blank=True)
    object_size_bytes = models.BigIntegerField(null=True, blank=True)
    object_checksum = models.CharField(max_length=128, blank=True)
    scan_status = models.CharField(max_length=16, default="pending", blank=True)
    scan_engine = models.CharField(max_length=80, blank=True)
    scan_reference = models.CharField(max_length=160, blank=True)
    scan_completed_at = models.DateTimeField(null=True, blank=True)
    provider_event_reference = models.CharField(max_length=200, blank=True)
    provider_event_payload = models.JSONField(default=dict, blank=True)
    provider_event_completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "provider"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self):
        return f"{self.provider}:{self.status}:{self.original_filename}"


class TenantMediaQuota(BaseModel):
    """Tenant-specific media quota and per-category limits.

    A missing row means settings-level defaults apply. A row with
    ``is_enforced=False`` remains visible in dashboards but does not block
    uploads, which is useful during staged onboarding.
    """

    tenant = models.OneToOneField(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="media_quota"
    )
    max_storage_bytes = models.BigIntegerField(default=0, help_text="0 disables the total storage quota.")
    max_file_count = models.PositiveIntegerField(default=0, help_text="0 disables the file-count quota.")
    max_public_storage_bytes = models.BigIntegerField(default=0, help_text="0 disables the public-media quota.")
    max_private_storage_bytes = models.BigIntegerField(default=0, help_text="0 disables the private/restricted-media quota.")
    max_bytes_by_category = models.JSONField(default=dict, blank=True)
    warning_threshold_percent = models.PositiveSmallIntegerField(default=80)
    is_enforced = models.BooleanField(default=True)

    def __str__(self):
        return f"quota:{self.tenant_id}"


class CDNInvalidationRequest(BaseModel):
    """Provider-neutral CDN invalidation request for public media paths."""

    class Provider(models.TextChoices):
        NONE = "none", "None"
        CLOUDFLARE = "cloudflare", "Cloudflare"
        AWS_CLOUDFRONT = "cloudfront", "AWS CloudFront"
        GCP_CDN = "gcp_cdn", "Google Cloud CDN"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        UNSUPPORTED = "unsupported", "Unsupported"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="cdn_invalidation_requests"
    )
    asset = models.ForeignKey(
        FileAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="cdn_invalidation_requests"
    )
    requested_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="cdn_invalidation_requests"
    )
    provider = models.CharField(max_length=16, choices=Provider.choices, default=Provider.NONE)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    paths = models.JSONField(default=list, blank=True)
    reason = models.CharField(max_length=160, blank=True)
    result = models.JSONField(default=dict, blank=True)
    execution_mode = models.CharField(max_length=16, default="dry_run", blank=True)
    provider_reference = models.CharField(max_length=200, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["asset", "status"]),
        ]

    def __str__(self):
        return f"cdn:{self.provider}:{self.status}:{self.asset_id or 'tenant'}"


class RestrictedDocumentAccessGrant(BaseModel):
    """Reviewable restricted-document access workflow.

    Restricted documents remain protected by RBAC. This model lets a tenant
    approve temporary exceptions for named users while keeping every request and
    review decision tenant-scoped and auditable.
    """

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        DENIED = "denied", "Denied"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="restricted_document_access_grants"
    )
    asset = models.ForeignKey(FileAsset, on_delete=models.CASCADE, related_name="restricted_access_grants")
    requested_by = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="restricted_document_access_requests"
    )
    reviewed_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_restricted_document_access_requests"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED)
    reason = models.TextField(blank=True)
    review_note = models.TextField(blank=True)
    notification_status = models.CharField(max_length=24, default="pending", blank=True)
    notification_sent_at = models.DateTimeField(null=True, blank=True)
    notification_error = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["asset", "status"]),
            models.Index(fields=["requested_by", "status"]),
        ]

    def __str__(self):
        return f"access:{self.asset_id}:{self.requested_by_id}:{self.status}"



class DirectUploadProviderEventLog(BaseModel):
    """Replayable audit log for direct-upload provider webhook payloads.

    The raw event is compacted before storage and can be replayed by a tenant
    admin after parser/signature rules are corrected. It is intentionally
    separate from DirectUploadSession so malformed events are still visible.
    """

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"
        REPLAYED = "replayed", "Replayed"

    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_upload_provider_event_logs"
    )
    session = models.ForeignKey(
        DirectUploadSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="provider_event_logs"
    )
    asset = models.ForeignKey(
        FileAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="provider_event_logs"
    )
    provider = models.CharField(max_length=24, blank=True)
    shape = models.CharField(max_length=64, blank=True)
    event_reference = models.CharField(max_length=200, blank=True)
    storage_path = models.CharField(max_length=512, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RECEIVED)
    signature_status = models.CharField(max_length=32, default="not_checked", blank=True)
    signature_detail = models.CharField(max_length=255, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    replay_count = models.PositiveIntegerField(default=0)
    last_replayed_at = models.DateTimeField(null=True, blank=True)
    last_replayed_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="replayed_direct_upload_provider_events"
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["session", "status"]),
            models.Index(fields=["storage_path"]),
        ]

    def __str__(self):
        return f"provider-event:{self.status}:{self.event_reference or self.storage_path}"


class MediaAuditReportDelivery(BaseModel):
    """Scheduled/manual delivery history for production media audit reports."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        SKIPPED = "skipped", "Skipped"
        FAILED = "failed", "Failed"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="media_audit_report_deliveries"
    )
    requested_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="requested_media_audit_report_deliveries"
    )
    period_days = models.PositiveIntegerField(default=30)
    recipient_email = models.EmailField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    dry_run = models.BooleanField(default=False)
    report_summary = models.JSONField(default=dict, blank=True)
    delivery_metadata = models.JSONField(default=dict, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "created_at"]),
        ]

    def __str__(self):
        return f"media-audit-delivery:{self.tenant_id}:{self.status}:{self.period_days}d"


class MediaBillingEvent(BaseModel):
    """Tenant-scoped media usage event for future billing/plan enforcement.

    P7 Part 09 does not charge customers. It creates an auditable hook row that
    can be exported or pushed to a real billing adapter once subscriptions are
    enabled.
    """

    class EventType(models.TextChoices):
        UPLOAD_BYTES = "upload_bytes", "Upload bytes"
        PUBLIC_DOWNLOAD = "public_download", "Public download"
        PRIVATE_DOWNLOAD = "private_download", "Private download"
        STORAGE_SNAPSHOT = "storage_snapshot", "Storage snapshot"
        QUOTA_WARNING = "quota_warning", "Quota warning"
        QUOTA_BLOCKED = "quota_blocked", "Quota blocked"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        SKIPPED = "skipped", "Skipped"
        FAILED = "failed", "Failed"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="media_billing_events"
    )
    asset = models.ForeignKey(
        FileAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="media_billing_events"
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    quantity = models.BigIntegerField(default=0)
    unit = models.CharField(max_length=32, default="count", blank=True)
    idempotency_key = models.CharField(max_length=200, blank=True)
    external_reference = models.CharField(max_length=200, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    emitted_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "event_type"]),
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["asset", "event_type"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "idempotency_key"],
                condition=~models.Q(idempotency_key=""),
                name="uniq_media_billing_event_idempotency",
            ),
        ]

    def __str__(self):
        return f"billing:{self.tenant_id}:{self.event_type}:{self.status}"
