from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class SecurityControlAssessment(BaseModel):
    """ASVS/security-control tracker for platform and tenant release gates.

    Tenant is nullable for platform-wide controls such as environment, headers,
    secrets, rate limiting and infrastructure readiness. Tenant-specific rows
    can be used for institution launch handover without mixing control state.
    """

    class Scope(models.TextChoices):
        PLATFORM = "platform", "Platform"
        TENANT = "tenant", "Institution"

    class Category(models.TextChoices):
        AUTHENTICATION = "authentication", "Authentication"
        SESSION = "session", "Session management"
        ACCESS_CONTROL = "access_control", "Access control"
        INPUT_VALIDATION = "input_validation", "Input validation"
        FILE_UPLOAD = "file_upload", "File upload"
        API_PROTECTION = "api_protection", "API protection"
        CONFIGURATION = "configuration", "Configuration"
        PRIVACY = "privacy", "Privacy"
        LOGGING = "logging", "Logging and audit"
        INFRASTRUCTURE = "infrastructure", "Infrastructure"

    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        IN_PROGRESS = "in_progress", "In progress"
        PASSING = "passing", "Passing"
        WARNING = "warning", "Warning"
        BLOCKED = "blocked", "Blocked"
        ACCEPTED_RISK = "accepted_risk", "Accepted risk"
        NOT_APPLICABLE = "not_applicable", "Not applicable"

    class Severity(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    tenant = models.ForeignKey("tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="security_control_assessments")
    scope = models.CharField(max_length=16, choices=Scope.choices, default=Scope.PLATFORM)
    control_key = models.CharField(max_length=120)
    category = models.CharField(max_length=32, choices=Category.choices)
    title = models.CharField(max_length=220)
    description = models.TextField(blank=True)
    asvs_reference = models.CharField(max_length=64, blank=True)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NOT_STARTED)
    evidence = models.JSONField(default=dict, blank=True)
    owner = models.CharField(max_length=120, blank=True)
    remediation_notes = models.TextField(blank=True)
    due_at = models.DateField(null=True, blank=True)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_security_controls")

    class Meta:
        ordering = ["scope", "category", "control_key"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "scope", "control_key"], name="uniq_security_control_tenant_scope_key"),
        ]
        indexes = [
            models.Index(fields=["scope", "status"], name="secctrl_scope_status_idx"),
            models.Index(fields=["category", "severity"], name="secctrl_cat_severity_idx"),
        ]

    def __str__(self):
        return f"{self.scope}:{self.control_key}"


class PrivacyPurposeRecord(BaseModel):
    """Tenant-owned personal-data processing purpose inventory."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        NEEDS_REVIEW = "needs_review", "Needs review"
        RETIRED = "retired", "Retired"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="privacy_purpose_records")
    key = models.SlugField(max_length=90)
    name = models.CharField(max_length=180)
    purpose = models.TextField()
    data_categories = models.JSONField(default=list, blank=True)
    data_subjects = models.JSONField(default=list, blank=True)
    legal_basis = models.CharField(max_length=160, blank=True)
    retention_days = models.PositiveIntegerField(default=365)
    systems = models.JSONField(default=list, blank=True)
    third_parties = models.JSONField(default=list, blank=True)
    cross_border_transfer = models.BooleanField(default=False)
    public_notice_required = models.BooleanField(default=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    owner = models.CharField(max_length=120, blank=True)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_privacy_purposes")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["tenant", "key"], name="uniq_privacy_purpose_tenant_key")]
        indexes = [models.Index(fields=["tenant", "status"], name="privpurpose_tenant_status_idx")]

    def __str__(self):
        return f"{self.tenant_id}:{self.key}"


class DataSubjectRequest(BaseModel):
    """Privacy request ledger; stores requester identifiers as salted hashes."""

    class RequestType(models.TextChoices):
        ACCESS = "access", "Access"
        EXPORT = "export", "Export"
        CORRECTION = "correction", "Correction"
        DELETION = "deletion", "Deletion"
        DEACTIVATION = "deactivation", "Deactivation"
        CONSENT_WITHDRAWAL = "consent_withdrawal", "Consent withdrawal"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        VERIFYING = "verifying", "Verifying identity"
        IN_PROGRESS = "in_progress", "In progress"
        WAITING_ON_REQUESTER = "waiting_on_requester", "Waiting on requester"
        COMPLETED = "completed", "Completed"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="data_subject_requests")
    request_type = models.CharField(max_length=32, choices=RequestType.choices)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.RECEIVED)
    requester_email_hash = models.CharField(max_length=128, db_index=True)
    requester_email_normalized = models.EmailField(blank=True)
    subject_user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="data_subject_requests")
    summary = models.TextField(blank=True)
    verification_notes = models.TextField(blank=True)
    response_notes = models.TextField(blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_data_subject_requests")
    assigned_to = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_data_subject_requests")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="dsr_tenant_status_idx"),
            models.Index(fields=["request_type", "status"], name="dsr_type_status_idx"),
            models.Index(fields=["due_at"], name="dsr_due_idx"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.request_type}:{self.status}"


class SecurityIncident(BaseModel):
    """Security/privacy incident register for breach-response readiness."""

    class IncidentType(models.TextChoices):
        SECURITY = "security", "Security"
        PRIVACY = "privacy", "Privacy"
        AVAILABILITY = "availability", "Availability"
        DATA_INTEGRITY = "data_integrity", "Data integrity"
        SUPPORT_ACCESS = "support_access", "Support access"
        OTHER = "other", "Other"

    class Severity(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        TRIAGED = "triaged", "Triaged"
        CONTAINED = "contained", "Contained"
        MONITORING = "monitoring", "Monitoring"
        RESOLVED = "resolved", "Resolved"
        FALSE_POSITIVE = "false_positive", "False positive"

    tenant = models.ForeignKey("tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="security_incidents")
    incident_type = models.CharField(max_length=32, choices=IncidentType.choices, default=IncidentType.SECURITY)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN)
    title = models.CharField(max_length=220)
    summary = models.TextField(blank=True)
    impact = models.TextField(blank=True)
    containment_notes = models.TextField(blank=True)
    root_cause = models.TextField(blank=True)
    breach_notification_required = models.BooleanField(default=False)
    detected_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    reported_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="reported_security_incidents")
    owner = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_security_incidents")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="secincident_tenant_status_idx"),
            models.Index(fields=["severity", "status"], name="secincident_sev_status_idx"),
        ]

    def __str__(self):
        return f"{self.severity}:{self.title}"


class CspViolationReport(BaseModel):
    """Browser-submitted CSP violation report for security triage.

    Reports may arrive before authentication and may be platform-hosted rather
    than tenant-hosted, so tenant is nullable. Raw visitor IP is never stored.
    """

    class Status(models.TextChoices):
        NEW = "new", "New"
        REVIEWED = "reviewed", "Reviewed"
        IGNORED = "ignored", "Ignored"

    tenant = models.ForeignKey("tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="csp_violation_reports")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NEW)
    disposition = models.CharField(max_length=32, blank=True)
    effective_directive = models.CharField(max_length=160, blank=True)
    violated_directive = models.CharField(max_length=240, blank=True)
    blocked_uri = models.TextField(blank=True)
    document_uri = models.TextField(blank=True)
    referrer = models.TextField(blank=True)
    source_file = models.TextField(blank=True)
    line_number = models.PositiveIntegerField(null=True, blank=True)
    column_number = models.PositiveIntegerField(null=True, blank=True)
    user_agent_hash = models.CharField(max_length=128, blank=True, db_index=True)
    ip_hash = models.CharField(max_length=128, blank=True, db_index=True)
    sample = models.TextField(blank=True)
    raw_report = models.JSONField(default=dict, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_csp_reports")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="cspreport_tenant_status_idx"),
            models.Index(fields=["effective_directive"], name="cspreport_directive_idx"),
            models.Index(fields=["created_at"], name="cspreport_created_idx"),
        ]

    def __str__(self):
        return f"{self.effective_directive or self.violated_directive}:{self.status}"


class DependencyScanRun(BaseModel):
    """Platform dependency-scan execution summary.

    This stores summaries from local wrappers such as pip-audit/npm audit. The
    wrapper is execute-disabled by default so local development is not blocked.
    """

    class ScanType(models.TextChoices):
        BACKEND = "backend", "Backend Python"
        FRONTEND = "frontend", "Frontend Node"
        ALL = "all", "All manifests"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SKIPPED = "skipped", "Skipped"
        RUNNING = "running", "Running"
        PASSED = "passed", "Passed"
        WARNING = "warning", "Warning"
        FAILED = "failed", "Failed"
        ERROR = "error", "Error"

    scan_type = models.CharField(max_length=24, choices=ScanType.choices, default=ScanType.ALL)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    tool = models.CharField(max_length=80, blank=True)
    command = models.JSONField(default=list, blank=True)
    manifest_paths = models.JSONField(default=list, blank=True)
    findings = models.JSONField(default=dict, blank=True)
    stdout_summary = models.TextField(blank=True)
    stderr_summary = models.TextField(blank=True)
    exit_code = models.IntegerField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    triggered_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="triggered_dependency_scans")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["scan_type", "status"], name="depscan_type_status_idx"),
            models.Index(fields=["created_at"], name="depscan_created_idx"),
        ]

    def __str__(self):
        return f"{self.scan_type}:{self.status}:{self.tool or 'scanner'}"
