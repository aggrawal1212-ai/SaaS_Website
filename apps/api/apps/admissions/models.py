"""Admissions-ready foundation (project plan Phase 7 / section 20.11)."""
from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class AdmissionSession(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft"
        OPEN = "open"
        CLOSED = "closed"
        ARCHIVED = "archived"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="admission_sessions")
    name = models.CharField(max_length=255)
    academic_year = models.CharField(max_length=16)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()


class AdmissionProgramOffering(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="admission_offerings")
    session = models.ForeignKey(AdmissionSession, on_delete=models.CASCADE, related_name="offerings")
    program = models.ForeignKey("academics.Program", on_delete=models.CASCADE, related_name="admission_offerings")
    seats = models.PositiveIntegerField(default=0)
    eligibility = models.TextField(blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["session", "program"], name="uniq_offering_session_program")]


class ApplicationForm(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft"
        ACTIVE = "active"
        ARCHIVED = "archived"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="application_forms")
    session = models.ForeignKey(AdmissionSession, on_delete=models.CASCADE, related_name="forms")
    name = models.CharField(max_length=255)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)

    objects = TenantOwnedQuerySet.as_manager()


class ApplicationFormField(BaseModel):
    """Controlled form builder field (plan 11.2). Essential applicant fields
    stay structured on Application; these cover institution-specific extras."""

    class FieldType(models.TextChoices):
        TEXT = "text"
        NUMBER = "number"
        DATE = "date"
        SELECT = "select"
        MULTISELECT = "multiselect"
        FILE = "file"
        CHECKBOX = "checkbox"
        RADIO = "radio"
        TEXTAREA = "textarea"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="application_form_fields")
    form = models.ForeignKey(ApplicationForm, on_delete=models.CASCADE, related_name="fields")
    field_key = models.CharField(max_length=64)
    label = models.CharField(max_length=255)
    field_type = models.CharField(max_length=16, choices=FieldType.choices, default=FieldType.TEXT)
    is_required = models.BooleanField(default=False)
    validation_rules = models.JSONField(default=dict, blank=True)
    options = models.JSONField(default=list, blank=True)
    sequence = models.PositiveIntegerField(default=0)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["sequence"]
        constraints = [models.UniqueConstraint(fields=["form", "field_key"], name="uniq_form_field_key")]


class FeeHead(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="fee_heads")
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    amount_paise = models.BigIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="uniq_fee_head_tenant_code")]


class Application(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft"
        SUBMITTED = "submitted"
        FEE_PENDING = "fee_pending"
        FEE_PAID = "fee_paid"
        UNDER_VERIFICATION = "under_verification"
        ACCEPTED = "accepted"
        REJECTED = "rejected"
        WAITLISTED = "waitlisted"
        ADMITTED = "admitted"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="applications")
    session = models.ForeignKey(AdmissionSession, on_delete=models.CASCADE, related_name="applications")
    program = models.ForeignKey("academics.Program", on_delete=models.CASCADE, related_name="applications")
    applicant_user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="applications")
    application_number = models.CharField(max_length=64)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    form_data = models.JSONField(default=dict, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "application_number"], name="uniq_application_number"
            )
        ]
