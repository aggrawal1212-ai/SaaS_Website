from django.db.models import Q
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied

from apps.audit.services import record
from apps.tenants.middleware import get_current_tenant

from .models import Permission, Role
from .permissions import HasTenantPermission
from .serializers import PermissionSerializer, RoleSerializer, RoleWriteSerializer


class RoleListView(generics.ListCreateAPIView):
    """System roles plus the current tenant's custom roles."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "roles.view", "POST": "roles.manage"}

    def get_serializer_class(self):
        if self.request.method == "POST":
            return RoleWriteSerializer
        return RoleSerializer

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return Role.objects.filter(Q(tenant__isnull=True) | Q(tenant=tenant)).order_by("code")

    def perform_create(self, serializer):
        tenant = get_current_tenant(self.request)
        instance = serializer.save()
        record(
            "role.created",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            after=_role_snapshot(instance),
            request=self.request,
        )


class RoleDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "roles.view",
        "PATCH": "roles.manage",
        "PUT": "roles.manage",
        "DELETE": "roles.manage",
    }

    def get_serializer_class(self):
        if self.request.method in {"PATCH", "PUT"}:
            return RoleWriteSerializer
        return RoleSerializer

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return Role.objects.filter(Q(tenant__isnull=True) | Q(tenant=tenant)).order_by("code")

    def perform_update(self, serializer):
        tenant = get_current_tenant(self.request)
        before = _role_snapshot(serializer.instance)
        instance = serializer.save()
        record(
            "role.updated",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            before=before,
            after=_role_snapshot(instance),
            request=self.request,
        )

    def perform_destroy(self, instance):
        tenant = get_current_tenant(self.request)
        if instance.is_system_role or instance.tenant_id != tenant.id:
            raise PermissionDenied("System roles cannot be deleted from tenant admin.")
        before = _role_snapshot(instance)
        record(
            "role.deleted",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            before=before,
            request=self.request,
        )
        instance.delete()


class PermissionListView(generics.ListAPIView):
    serializer_class = PermissionSerializer
    permission_classes = [HasTenantPermission]
    required_permission = "roles.view"
    queryset = Permission.objects.all().order_by("module_code", "code")


def _role_snapshot(instance):
    return {
        "id": str(instance.id),
        "code": instance.code,
        "name": instance.name,
        "scope": instance.scope,
        "is_system_role": instance.is_system_role,
        "permissions": sorted(
            instance.role_permissions.select_related("permission").values_list("permission__code", flat=True)
        ),
    }
