from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class ComplianceFramework(BaseModel):
    """Global compliance/accreditation framework registry.

    P6 Part 4 intentionally keeps checklist generation enabled only for UGC
    public self-disclosure. Other frameworks can be registered here as
    catalog-only until their formal item definitions are implemented.
    """

    class FrameworkType(models.TextChoices):
        REGULATORY = "regulatory", "Regulatory"
        ACCREDITATION = "accreditation", "Accreditation"
        RANKING = "ranking", "Ranking"
        STATUTORY = "statutory", "Statutory"
        INTERNAL_QUALITY = "internal_quality", "Internal Quality"
        INTERNAL = "internal", "Internal"

    class LifecycleStatus(models.TextChoices):
        CATALOG_ONLY = "catalog_only", "Catalog only"
        CHECKLIST_ENABLED = "checklist_enabled", "Checklist enabled"
        DISABLED = "disabled", "Disabled"

    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=160)
    short_name = models.CharField(max_length=32, blank=True)
    description = models.TextField(blank=True)
    framework_type = models.CharField(
        max_length=32, choices=FrameworkType.choices, default=FrameworkType.REGULATORY
    )
    authority_name = models.CharField(max_length=160, blank=True)
    source_url = models.URLField(blank=True)
    public_page_type_key = models.CharField(max_length=80, blank=True)
    lifecycle_status = models.CharField(
        max_length=32, choices=LifecycleStatus.choices, default=LifecycleStatus.CATALOG_ONLY
    )
    sequence = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["sequence", "name"]

    def __str__(self):
        return self.code


class DisclosureSection(BaseModel):
    """Global disclosure section. Not tenant-owned.

    Existing UGC sections are attached to the UGC public self-disclosure
    framework; future sections can belong to other registered frameworks.
    """

    framework = models.ForeignKey(
        ComplianceFramework,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="sections",
    )
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=100)
    sequence = models.PositiveSmallIntegerField(default=0)
    is_mandatory = models.BooleanField(default=True)

    class Meta:
        ordering = ["sequence"]

    def __str__(self):
        return self.code


class DisclosureItemDefinition(BaseModel):
    """Global UGC checklist item definition (e.g. UGC-A-01). Not tenant-owned."""

    class ContentType(models.TextChoices):
        RICH_TEXT = "rich_text"
        DOCUMENT = "document"
        STRUCTURED_RECORD = "structured_record"
        LINK = "link"
        GALLERY = "gallery"
        CONTACT = "contact"
        MIXED = "mixed"

    section = models.ForeignKey(
        DisclosureSection, on_delete=models.CASCADE, related_name="item_definitions"
    )
    code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    sequence = models.PositiveSmallIntegerField(default=0)
    is_mandatory = models.BooleanField(default=True)
    allow_not_applicable = models.BooleanField(default=False)
    expected_content_type = models.CharField(
        max_length=24, choices=ContentType.choices, default=ContentType.MIXED
    )

    class Meta:
        ordering = ["section__sequence", "sequence"]

    def __str__(self):
        return self.code


class TenantDisclosureItem(BaseModel):
    """A tenant's checklist entry. Mandatory items can never be deleted -
    only marked Not Applicable with a reason (plan section 4)."""

    class Status(models.TextChoices):
        NOT_STARTED = "not_started"
        DRAFT = "draft"
        UNDER_REVIEW = "under_review"
        CHANGES_REQUESTED = "changes_requested"
        APPROVED = "approved"
        PUBLISHED = "published"
        NOT_APPLICABLE = "not_applicable"
        EXPIRED = "expired"
        ARCHIVED = "archived"

    class Applicability(models.TextChoices):
        APPLICABLE = "applicable"
        NOT_APPLICABLE = "not_applicable"
        PENDING_DECISION = "pending_decision"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="disclosure_items"
    )
    definition = models.ForeignKey(
        DisclosureItemDefinition, on_delete=models.CASCADE, related_name="tenant_items"
    )
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NOT_STARTED)
    applicability_status = models.CharField(
        max_length=24, choices=Applicability.choices, default=Applicability.APPLICABLE
    )
    not_applicable_reason = models.TextField(blank=True)
    current_version = models.ForeignKey(
        "TenantDisclosureVersion", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    next_review_due_at = models.DateTimeField(null=True, blank=True)
    assigned_owner_membership = models.ForeignKey(
        "accounts.TenantUserMembership",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="owned_disclosure_items",
    )
    assigned_reviewer_membership = models.ForeignKey(
        "accounts.TenantUserMembership",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="review_disclosure_items",
    )
    owner_due_at = models.DateTimeField(null=True, blank=True)
    review_due_at = models.DateTimeField(null=True, blank=True)

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.NORMAL)
    assignment_notes = models.TextField(blank=True)
    assignment_updated_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_disclosure_assignments",
    )
    assignment_updated_at = models.DateTimeField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "definition"], name="uniq_tenant_disclosure_item"
            ),
        ]

    def __str__(self):
        return f"{self.tenant.slug}:{self.definition.code}"


class TenantDisclosureVersion(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft"
        SUBMITTED = "submitted"
        APPROVED = "approved"
        PUBLISHED = "published"
        ARCHIVED = "archived"

    item = models.ForeignKey(
        TenantDisclosureItem, on_delete=models.CASCADE, related_name="versions"
    )
    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="disclosure_versions"
    )
    version_number = models.PositiveIntegerField()
    title = models.CharField(max_length=255, blank=True)
    content_body = models.TextField(blank=True)
    structured_data = models.JSONField(default=dict, blank=True)
    external_links = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    published_at = models.DateTimeField(null=True, blank=True)
    change_summary = models.TextField(blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "version_number"], name="uniq_disclosure_version_number"
            ),
        ]
        ordering = ["-version_number"]


class TenantDisclosureDocument(BaseModel):
    class ReplacementStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        REPLACEMENT_RECOMMENDED = "replacement_recommended", "Replacement recommended"
        SUPERSEDED = "superseded", "Superseded"
        ARCHIVED = "archived", "Archived"

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="disclosure_documents"
    )
    version = models.ForeignKey(
        TenantDisclosureVersion, on_delete=models.CASCADE, related_name="documents"
    )
    file_asset = models.ForeignKey(
        "documents.FileAsset", on_delete=models.CASCADE, related_name="disclosure_documents"
    )
    document_label = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)
    evidence_review_due_at = models.DateTimeField(null=True, blank=True)
    evidence_expires_at = models.DateTimeField(null=True, blank=True)
    replacement_status = models.CharField(
        max_length=32, choices=ReplacementStatus.choices, default=ReplacementStatus.ACTIVE
    )
    replaced_by = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="superseded_documents",
    )
    lifecycle_notes = models.TextField(blank=True)
    lifecycle_updated_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_disclosure_evidence_lifecycle",
    )
    lifecycle_updated_at = models.DateTimeField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()
