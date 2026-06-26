"""Shared abstract base models.

Every tenant-owned table must include tenant_id (architecture rule 18.1.3).
"""
import uuid

from django.db import models


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class BaseModel(UUIDModel, TimeStampedModel):
    class Meta:
        abstract = True


class TenantOwnedQuerySet(models.QuerySet):
    def for_tenant(self, tenant):
        """All tenant-owned querysets must be scoped through this helper."""
        return self.filter(tenant=tenant)


class TenantOwnedModel(BaseModel):
    """Abstract base for every tenant-owned table. tenant_id is NOT NULL."""

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
    )

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        abstract = True
