from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel


class Role(BaseModel):
    """System roles have tenant=None; tenant-created custom roles set tenant."""

    class Scope(models.TextChoices):
        PLATFORM = "platform"
        TENANT = "tenant"
        DEPARTMENT = "department"
        OWN = "own"

    code = models.CharField(max_length=64)
    name = models.CharField(max_length=100)
    scope = models.CharField(max_length=16, choices=Scope.choices, default=Scope.TENANT)
    is_system_role = models.BooleanField(default=False)
    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="roles"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "code"], name="uniq_role_tenant_code"),
            models.UniqueConstraint(
                fields=["code"], condition=Q(tenant__isnull=True), name="uniq_system_role_code"
            ),
        ]

    def __str__(self):
        return self.code


class Permission(BaseModel):
    code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    module_code = models.CharField(max_length=64)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.code


class RolePermission(BaseModel):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_permissions")
    permission = models.ForeignKey(
        Permission, on_delete=models.CASCADE, related_name="role_permissions"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "permission"], name="uniq_role_permission"),
        ]


class MembershipRole(BaseModel):
    membership = models.ForeignKey(
        "accounts.TenantUserMembership", on_delete=models.CASCADE, related_name="membership_roles"
    )
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="membership_roles")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["membership", "role"], name="uniq_membership_role"),
        ]
