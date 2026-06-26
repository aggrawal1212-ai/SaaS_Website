from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant

from .models import Module, TenantModule
from .serializers import ModuleSerializer, TenantModuleSerializer, TenantModuleUpdateSerializer
from .access_profiles import LOCAL_PLATFORM_ENABLEABLE_OPTIONAL_MODULE_CODES
from .hierarchy import hierarchy_feature_access_payload
from .services import ensure_tenant_modules, tenant_module_summary


class ModuleListView(generics.ListAPIView):
    """Global module catalog. Any active tenant member can view it."""

    serializer_class = ModuleSerializer
    permission_classes = [HasTenantPermission]
    queryset = Module.objects.filter(is_active=True).order_by("category", "code")


class TenantModuleListView(generics.ListAPIView):
    serializer_class = TenantModuleSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "tenant.view_settings"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return (
            TenantModule.objects.for_tenant(tenant)
            .select_related("module")
            .filter(module__is_active=True)
            .order_by("module__category", "module__code")
        )


class TenantModuleSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "tenant.view_settings"}

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(tenant_module_summary(tenant))




class TenantFeatureAccessView(APIView):
    """Read-only hierarchy-aware feature access for the current tenant."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "tenant.view_settings"}

    def get(self, request):
        return Response(hierarchy_feature_access_payload(get_current_tenant(request), user=request.user))

class TenantModuleToggleView(APIView):
    """PATCH /api/v1/tenant-modules/{module_code}/ - enable or disable an
    optional module for the current tenant. Core modules cannot be disabled."""

    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "tenant.manage_modules"}

    def patch(self, request, module_code):
        tenant = get_current_tenant(request)
        if not (request.user.is_superuser or getattr(request.user, "is_platform_staff", False)):
            raise PermissionDenied("Only the platform superuser/support role can change institution feature access. Institution admins should use the selected features assigned during onboarding.")
        module = get_object_or_404(Module, code=module_code, is_active=True)
        if not module.is_core and module.code not in LOCAL_PLATFORM_ENABLEABLE_OPTIONAL_MODULE_CODES:
            raise ValidationError({"module_code": f"{module.code} is not enableable in the local website-builder pilot. Use sample website content for informational surfaces instead of enabling workflow/ERP modules."})
        serializer = TenantModuleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        requested_enabled = payload.get("is_enabled")

        if module.is_core and requested_enabled is False:
            raise ValidationError(["Core modules cannot be disabled for a tenant."])

        ensure_tenant_modules(tenant)
        tenant_module = get_object_or_404(TenantModule, tenant=tenant, module=module)
        before = _tenant_module_snapshot(tenant_module)

        try:
            if requested_enabled is not None:
                tenant_module.is_enabled = True if module.is_core else requested_enabled
                if tenant_module.is_enabled:
                    tenant_module.enabled_at = timezone.now()
                    tenant_module.enabled_by = request.user
                else:
                    tenant_module.enabled_at = None
                    tenant_module.enabled_by = None
            elif module.is_core and not tenant_module.is_enabled:
                tenant_module.is_enabled = True
                tenant_module.enabled_at = timezone.now()
                tenant_module.enabled_by = request.user

            if "settings" in payload:
                tenant_module.settings = payload["settings"] or {}
            tenant_module.save()
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        record(
            "module.updated",
            tenant=tenant,
            actor=request.user,
            obj=tenant_module,
            before=before,
            after=_tenant_module_snapshot(tenant_module),
            request=request,
        )
        return Response(TenantModuleSerializer(tenant_module).data)


def _tenant_module_snapshot(tenant_module):
    return {
        "id": str(tenant_module.id),
        "module": tenant_module.module.code,
        "is_enabled": tenant_module.is_enabled,
        "settings": tenant_module.settings,
        "enabled_at": tenant_module.enabled_at.isoformat() if tenant_module.enabled_at else None,
    }
