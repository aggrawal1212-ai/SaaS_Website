import secrets

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel


class Tenant(BaseModel):
    class InstitutionType(models.TextChoices):
        RESEARCH_INSTITUTE = "research_institute", "Research Institute"
        CENTRAL_UNIVERSITY = "central_university", "Central University"
        STATE_UNIVERSITY = "state_university", "State University"
        AFFILIATING_UNIVERSITY = "affiliating_university", "Affiliating University"
        NON_AFFILIATING_UNIVERSITY = "non_affiliating_university", "Non-affiliating University"
        DEEMED_UNIVERSITY = "deemed_university", "Deemed University"
        GOVERNMENT_COLLEGE = "government_college", "Government College"
        AUTONOMOUS_COLLEGE = "autonomous_college", "Autonomous College"
        PRIVATE_COLLEGE = "private_college", "Private College"
        # Legacy aliases retained for old local data and older ZIPs. New platform
        # UI uses the explicit category/subtype hierarchy above.
        UNIVERSITY = "university", "University (legacy state university alias)"
        COLLEGE = "college", "College (legacy government college alias)"
        AFFILIATED_COLLEGE = "affiliated_college", "Affiliated College (legacy alias)"
        PRIVATE_UNIVERSITY = "private_university", "Private University (legacy non-affiliating alias)"
        OTHER = "other", "Other (legacy fallback)"

    class Status(models.TextChoices):
        ACTIVE = "active"
        SUSPENDED = "suspended"
        ONBOARDING = "onboarding"
        ARCHIVED = "archived"

    name = models.CharField(max_length=255)
    short_name = models.CharField(max_length=100, blank=True)
    slug = models.SlugField(max_length=100, unique=True)
    institution_type = models.CharField(max_length=32, choices=InstitutionType.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ONBOARDING)
    primary_email = models.EmailField(blank=True)
    primary_phone = models.CharField(max_length=32, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=64, default="India")

    def __str__(self):
        return self.name


class TenantOnboardingProfile(BaseModel):
    """Production onboarding and handoff status for one institution.

    This is intentionally separate from Tenant.status. Tenant.status controls
    platform access; this record controls the customer-success handoff workflow.
    """

    class OnboardingMode(models.TextChoices):
        PLATFORM_ASSISTED = "platform_assisted", "Platform assisted"
        SELF_SERVICE = "self_service", "Self service"
        DEMO = "demo", "Demo"

    class LifecycleStatus(models.TextChoices):
        DRAFT = "draft", "Draft"
        INVITED = "invited", "Invited"
        SETUP_IN_PROGRESS = "setup_in_progress", "Setup in progress"
        READY_FOR_HANDOFF = "ready_for_handoff", "Ready for handoff"
        ACTIVATED = "activated", "Activated"
        BLOCKED = "blocked", "Blocked"

    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="onboarding_profile")
    onboarding_mode = models.CharField(max_length=32, choices=OnboardingMode.choices, default=OnboardingMode.PLATFORM_ASSISTED)
    lifecycle_status = models.CharField(max_length=32, choices=LifecycleStatus.choices, default=LifecycleStatus.SETUP_IN_PROGRESS)
    requested_by_name = models.CharField(max_length=255, blank=True)
    requested_by_email = models.EmailField(blank=True)
    requested_by_phone = models.CharField(max_length=32, blank=True)
    primary_admin_email = models.EmailField(blank=True)
    wizard_preset_key = models.CharField(max_length=96, default="state_university_complete")
    design_preset_key = models.CharField(max_length=96, default="university_classic")
    selected_feature_codes = models.JSONField(default=list, blank=True)
    login_access_code_required = models.BooleanField(default=False)
    login_access_code_hash = models.CharField(max_length=256, blank=True)
    target_launch_date = models.DateField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    last_handoff_at = models.DateTimeField(null=True, blank=True)
    last_checklist_at = models.DateTimeField(null=True, blank=True)
    checklist_snapshot = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)


    def set_login_access_code(self, raw_code: str | None):
        cleaned = (raw_code or "").strip()
        if cleaned:
            self.login_access_code_hash = make_password(cleaned)
            self.login_access_code_required = True
        else:
            self.login_access_code_hash = ""
            self.login_access_code_required = False

    def check_login_access_code(self, raw_code: str | None) -> bool:
        if not self.login_access_code_required or not self.login_access_code_hash:
            return True
        return check_password((raw_code or "").strip(), self.login_access_code_hash)

    class Meta:
        indexes = [
            models.Index(fields=["lifecycle_status"], name="tenant_onboard_lifecycle_idx"),
            models.Index(fields=["onboarding_mode"], name="tenant_onboard_mode_idx"),
        ]

    def __str__(self):
        return f"{self.tenant.slug}:{self.lifecycle_status}"


class TenantActivationRequest(BaseModel):
    """Self-service institution activation request intake.

    This is a pre-tenant lead/request record. It does not create platform
    access or a tenant automatically; platform staff must review and convert
    through the normal onboarding flow.
    """

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        NEEDS_REVIEW = "needs_review", "Needs review"
        SHORTLISTED = "shortlisted", "Shortlisted"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        DUPLICATE = "duplicate", "Duplicate"
        SPAM = "spam", "Spam"
        CONVERTED = "converted", "Converted"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class SourceChannel(models.TextChoices):
        SELF_SERVICE = "self_service", "Self service"
        PLATFORM = "platform", "Platform"
        PARTNER = "partner", "Partner"
        REFERRAL = "referral", "Referral"

    public_reference = models.CharField(max_length=32, unique=True, db_index=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.SUBMITTED)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.NORMAL)
    source_channel = models.CharField(max_length=32, choices=SourceChannel.choices, default=SourceChannel.SELF_SERVICE)

    institution_name = models.CharField(max_length=255)
    institution_type = models.CharField(max_length=32, choices=Tenant.InstitutionType.choices, default=Tenant.InstitutionType.COLLEGE)
    preferred_slug = models.SlugField(max_length=100, blank=True)
    website_url = models.URLField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=64, default="India")

    contact_name = models.CharField(max_length=255)
    contact_designation = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField()
    contact_email_hash = models.CharField(max_length=128, db_index=True)
    contact_phone = models.CharField(max_length=32, blank=True)

    requested_plan_code = models.CharField(max_length=64, blank=True)
    onboarding_mode = models.CharField(max_length=32, choices=TenantOnboardingProfile.OnboardingMode.choices, default=TenantOnboardingProfile.OnboardingMode.SELF_SERVICE)
    wizard_preset_key = models.CharField(max_length=96, default="state_university_complete")
    design_preset_key = models.CharField(max_length=96, default="university_classic")
    selected_feature_codes = models.JSONField(default=list, blank=True)
    login_access_code_required = models.BooleanField(default=False)
    login_access_code_hash = models.CharField(max_length=256, blank=True)
    target_launch_date = models.DateField(null=True, blank=True)
    message = models.TextField(blank=True)

    consent_contact = models.BooleanField(default=False)
    consent_terms = models.BooleanField(default=False)
    honeypot = models.CharField(max_length=255, blank=True)
    requester_ip_hash = models.CharField(max_length=128, blank=True, db_index=True)
    user_agent_hash = models.CharField(max_length=128, blank=True, db_index=True)
    status_lookup_token_hash = models.CharField(max_length=128, db_index=True)

    review_notes = models.TextField(blank=True)
    platform_notes = models.TextField(blank=True)
    reviewed_by_email = models.EmailField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    converted_tenant = models.ForeignKey(Tenant, null=True, blank=True, on_delete=models.SET_NULL, related_name="activation_requests")
    converted_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="tenant_activation_status_idx"),
            models.Index(fields=["preferred_slug"], name="tenant_activation_slug_idx"),
            models.Index(fields=["contact_email_hash", "status"], name="tenant_activation_email_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.preferred_slug:
            self.preferred_slug = self.preferred_slug.lower().strip()
        if self.contact_email:
            self.contact_email = self.contact_email.lower().strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.public_reference}:{self.institution_name}"


class TenantDomain(BaseModel):
    class DomainType(models.TextChoices):
        SUBDOMAIN = "subdomain", "Subdomain"
        CUSTOM_DOMAIN = "custom_domain", "Custom domain"

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        FAILED = "failed", "Failed"

    class VerificationMethod(models.TextChoices):
        DNS_TXT = "dns_txt", "DNS TXT"
        DNS_CNAME = "dns_cname", "DNS CNAME"
        MANUAL = "manual", "Manual review"

    class SSLStatus(models.TextChoices):
        NOT_APPLICABLE = "not_applicable", "Not applicable"
        PENDING = "pending", "Pending"
        PROVISIONING = "provisioning", "Provisioning"
        ACTIVE = "active", "Active"
        FAILED = "failed", "Failed"

    class RedirectMode(models.TextChoices):
        NONE = "none", "No redirect"
        APEX_TO_WWW = "apex_to_www", "Apex to www"
        WWW_TO_APEX = "www_to_apex", "www to apex"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="domains")
    domain = models.CharField(max_length=255, unique=True)
    domain_type = models.CharField(max_length=16, choices=DomainType.choices)
    is_primary = models.BooleanField(default=False)
    verification_status = models.CharField(
        max_length=16, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    verification_method = models.CharField(
        max_length=16, choices=VerificationMethod.choices, default=VerificationMethod.DNS_TXT
    )
    verification_token = models.CharField(max_length=128, blank=True, db_index=True)
    verification_attempts = models.PositiveIntegerField(default=0)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True)
    expected_cname_target = models.CharField(max_length=255, blank=True)
    ssl_status = models.CharField(max_length=24, choices=SSLStatus.choices, default=SSLStatus.PENDING)
    ssl_last_checked_at = models.DateTimeField(null=True, blank=True)
    ssl_failure_reason = models.TextField(blank=True)
    redirect_mode = models.CharField(max_length=24, choices=RedirectMode.choices, default=RedirectMode.NONE)
    is_https_enforced = models.BooleanField(default=True)
    provider_status = models.JSONField(default=dict, blank=True)


    def set_login_access_code(self, raw_code: str | None):
        cleaned = (raw_code or "").strip()
        if cleaned:
            self.login_access_code_hash = make_password(cleaned)
            self.login_access_code_required = True
        else:
            self.login_access_code_hash = ""
            self.login_access_code_required = False

    def check_login_access_code(self, raw_code: str | None) -> bool:
        if not self.login_access_code_required or not self.login_access_code_hash:
            return True
        return check_password((raw_code or "").strip(), self.login_access_code_hash)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "domain_type"], name="tenantdomain_tenant_type_idx"),
            models.Index(fields=["tenant", "is_primary"], name="tenantdomain_primary_idx"),
            models.Index(fields=["verification_status"], name="tenantdomain_verify_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.domain:
            self.domain = self.domain.lower().strip().rstrip(".")
        if not self.verification_token and self.domain_type == self.DomainType.CUSTOM_DOMAIN:
            self.verification_token = f"hei-site-verification={secrets.token_urlsafe(24)}"
        if self.domain_type == self.DomainType.SUBDOMAIN:
            self.verification_status = self.VerificationStatus.VERIFIED
            self.verified_at = self.verified_at or timezone.now()
            self.ssl_status = self.SSLStatus.ACTIVE
        super().save(*args, **kwargs)

    def __str__(self):
        return self.domain


class TenantSettings(BaseModel):
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="settings")
    default_language = models.CharField(max_length=16, default="en")
    supported_languages = models.JSONField(default=list, blank=True)
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    academic_year_start_month = models.PositiveSmallIntegerField(default=7)
    public_site_enabled = models.BooleanField(default=True)
    search_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "tenant settings"


class TenantTheme(BaseModel):
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="theme")
    logo_file = models.ForeignKey(
        "documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    favicon_file = models.ForeignKey(
        "documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    primary_color = models.CharField(max_length=16, default="#1d4ed8")
    secondary_color = models.CharField(max_length=16, default="#0f172a")
    accent_color = models.CharField(max_length=16, default="#f59e0b")
    font_family = models.CharField(max_length=100, default="Inter")
    homepage_layout_key = models.CharField(max_length=64, default="default")
    custom_css = models.JSONField(default=dict, blank=True)
