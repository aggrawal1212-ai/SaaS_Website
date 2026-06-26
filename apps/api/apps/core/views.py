"""Reusable tenant-scoped DRF view bases.

Every tenant-owned resource view must derive its queryset through these
bases so that API querysets are always tenant-scoped (rule 5.3.4).
"""
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied

from apps.rbac.permissions import HasTenantPermission, user_has_permission
from apps.tenants.middleware import get_current_tenant


class TenantScopedViewMixin:
    model = None
    ordering = "-created_at"
    permission_classes = [HasTenantPermission]
    # Optional: permission code required to set status="published".
    publish_permission = None

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return self.model.objects.for_tenant(tenant).order_by(self.ordering)

    def perform_create(self, serializer):
        self._check_publish(serializer)
        serializer.save(tenant=get_current_tenant(self.request))

    def perform_update(self, serializer):
        self._check_publish(serializer)
        serializer.save()

    def _check_publish(self, serializer):
        if self.publish_permission is None:
            return
        if serializer.validated_data.get("status") == "published":
            tenant = get_current_tenant(self.request)
            if not user_has_permission(self.request.user, tenant, self.publish_permission):
                raise PermissionDenied("You do not have permission to publish this content.")


class TenantListCreateView(TenantScopedViewMixin, generics.ListCreateAPIView):
    pass


class TenantDetailView(TenantScopedViewMixin, generics.RetrieveUpdateDestroyAPIView):
    pass
