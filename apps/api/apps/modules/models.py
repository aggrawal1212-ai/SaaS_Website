from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class Module(BaseModel):
    class Category(models.TextChoices):
        CORE = "core"
        COMPLIANCE = "compliance"
        ACADEMIC = "academic"
        ADMISSIONS = "admissions"
        PAYMENTS = "payments"
        ERP = "erp"
        COMMUNICATION = "communication"
        OTHER = "other"

    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.OTHER)
    is_core = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class TenantModule(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="tenant_modules")
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="tenant_modules")
    is_enabled = models.BooleanField(default=False)
    settings = models.JSONField(default=dict, blank=True)
    enabled_at = models.DateTimeField(null=True, blank=True)
    enabled_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "module"], name="uniq_tenant_module"),
        ]

    def clean(self):
        # Architecture rule 18.1.5: mandatory core modules cannot be disabled.
        if self.module_id and self.module.is_core and not self.is_enabled:
            raise ValidationError("Core modules cannot be disabled for a tenant.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
