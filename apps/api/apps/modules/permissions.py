from rest_framework.permissions import BasePermission

from apps.tenants.middleware import get_current_tenant

from .services import is_module_enabled


class RequiresModule(BasePermission):
    """Views declare `module_code`; the request is denied when the optional
    module is not enabled for the current tenant (plan section 21.1)."""

    message = "This module is not enabled for this institution."

    def has_permission(self, request, view):
        code = getattr(view, "module_code", None)
        if code is None:
            return True
        tenant = get_current_tenant(request)
        return tenant is not None and is_module_enabled(tenant, code)
