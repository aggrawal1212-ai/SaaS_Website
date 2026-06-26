import uuid

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet

from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """Platform user. Tenant association lives in TenantUserMembership,
    never directly on the user (a user can belong to multiple HEIs)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=32, blank=True)
    full_name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_platform_staff = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    session_version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    @property
    def is_email_verified(self):
        return self.email_verified_at is not None

    def __str__(self):
        return self.email


class UserTwoFactorDevice(BaseModel):
    """Per-user optional TOTP device used for high-privilege admin login hardening.

    P3 keeps this local-first and dependency-light. P10 should move the secret
    value to a KMS/secrets-manager backed field before public production.
    """

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="two_factor_device")
    secret = models.CharField(max_length=64, blank=True)
    pending_secret = models.CharField(max_length=64, blank=True)
    is_enabled = models.BooleanField(default=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    disabled_at = models.DateTimeField(null=True, blank=True)
    last_verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["user__email"]
        indexes = [models.Index(fields=["is_enabled"])]

    def __str__(self):
        return f"2FA:{self.user.email}:{'enabled' if self.is_enabled else 'disabled'}"


class LoginSecurityState(models.Model):
    """Database-backed account lockout state for local/P3 authentication hardening.

    The primary lookup is a salted email hash. The normalized email is retained
    only for administrator support and may be blanked/redacted by a later
    privacy-retention job.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email_hash = models.CharField(max_length=128, unique=True)
    email_normalized = models.EmailField(blank=True)
    failed_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_failure_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["email_hash"]), models.Index(fields=["locked_until"])]

    def __str__(self):
        return self.email_normalized or self.email_hash[:12]


class TenantUserMembership(BaseModel):
    class Status(models.TextChoices):
        ACTIVE = "active"
        INVITED = "invited"
        SUSPENDED = "suspended"
        REMOVED = "removed"

    class MembershipType(models.TextChoices):
        ADMIN = "admin"
        STAFF = "staff"
        FACULTY = "faculty"
        STUDENT = "student"
        APPLICANT = "applicant"
        SUPPORT = "support"
        OTHER = "other"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INVITED)
    designation = models.CharField(max_length=100, blank=True)
    membership_type = models.CharField(
        max_length=16, choices=MembershipType.choices, default=MembershipType.STAFF
    )

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "user"], name="uniq_membership_tenant_user"),
        ]

    def __str__(self):
        return f"{self.user.email} @ {self.tenant.slug}"


class AccountLifecycleToken(BaseModel):
    """Hashed one-time tokens for invitation and email-verification flows.

    Raw token values are generated for email links and are never stored. The
    database stores only a salted token hash, allowing revocation/expiry without
    exposing usable tokens if the database is leaked.
    """

    class Purpose(models.TextChoices):
        MEMBERSHIP_INVITE = "membership_invite", "Membership invitation"
        EMAIL_VERIFICATION = "email_verification", "Email verification"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        USED = "used", "Used"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    tenant = models.ForeignKey(
        "tenants.Tenant",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="account_lifecycle_tokens",
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="account_lifecycle_tokens")
    membership = models.ForeignKey(
        TenantUserMembership,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="account_lifecycle_tokens",
    )
    purpose = models.CharField(max_length=32, choices=Purpose.choices)
    token_hash = models.CharField(max_length=128, unique=True)
    email_hash = models.CharField(max_length=128)
    email_normalized = models.EmailField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_account_lifecycle_tokens",
    )

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["purpose", "status"]),
            models.Index(fields=["email_hash"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self):
        return f"{self.purpose}:{self.email_normalized or self.email_hash[:12]}"


class SubAdminAccessProfile(BaseModel):
    """No-code website access assignment for tenant sub-admins.

    This record stores the plain-language scope chosen by a Master Admin. The
    actual API permissions are still enforced through RBAC via managed_role;
    selected pages/departments provide object-level scoping where supported.
    """

    class AccessTemplate(models.TextChoices):
        WEBSITE_CONTENT_EDITOR = "website_content_editor", "Website content editor"
        PAGE_EDITOR = "page_editor", "Page editor"
        HOMEPAGE_MANAGER = "homepage_manager", "Homepage manager"
        MEDIA_MANAGER = "media_manager", "Media manager"
        NOTICE_MANAGER = "notice_manager", "Notice manager"
        DEPARTMENT_MANAGER = "department_manager", "Department manager"
        COMPLIANCE_ASSISTANT = "compliance_assistant", "Compliance assistant"
        REVIEWER = "reviewer", "Reviewer"
        PUBLISHER = "publisher", "Publisher"
        CUSTOM = "custom", "Custom"

    class PageScope(models.TextChoices):
        NONE = "none", "No page access"
        SELECTED = "selected_pages", "Selected pages only"
        ALL = "all_pages", "All website pages"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="sub_admin_access_profiles")
    membership = models.OneToOneField(
        TenantUserMembership,
        on_delete=models.CASCADE,
        related_name="sub_admin_access_profile",
    )
    managed_role = models.ForeignKey(
        "rbac.Role",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sub_admin_access_profiles",
    )
    access_template_key = models.CharField(max_length=64, choices=AccessTemplate.choices, default=AccessTemplate.WEBSITE_CONTENT_EDITOR)
    area_keys = models.JSONField(default=list, blank=True)
    page_scope = models.CharField(max_length=32, choices=PageScope.choices, default=PageScope.SELECTED)
    page_assignments = models.ManyToManyField("public_site.PublicPage", blank=True, related_name="sub_admin_access_profiles")
    department_assignments = models.ManyToManyField("academics.Department", blank=True, related_name="sub_admin_access_profiles")
    can_review = models.BooleanField(default=False)
    can_publish = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_sub_admin_access_profiles")
    updated_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="updated_sub_admin_access_profiles")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "membership"], name="uniq_subadmin_access_tenant_membership"),
        ]

    def __str__(self):
        return f"{self.membership.user.email} access @ {self.tenant.slug}"
