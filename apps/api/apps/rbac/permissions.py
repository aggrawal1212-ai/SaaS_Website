"""Tenant-scoped permission evaluation (project plan section 21.1).

request user -> resolve tenant -> find membership -> collect roles ->
collect permissions -> allow or deny.
"""
from rest_framework.permissions import BasePermission

from apps.tenants.middleware import get_current_tenant

PERMISSION_TO_OPTIONAL_MODULE = {
    "admissions.manage_sessions": "ADMISSIONS",
    "admissions.manage_applications": "ADMISSIONS",
    "payments.manage_settings": "PAYMENTS",
    "payments.view_reconciliation": "PAYMENTS",
    "payments.refund": "PAYMENTS",
    "exams.manage": "EXAM_MANAGEMENT",
}

# These workflow modules remain blocked in the local website-builder phase even
# if legacy permission grants exist on broad tenant roles. Public admissions
# information is handled as website content, not through admissions workflow
# permissions.
LOCAL_BLOCKED_WORKFLOW_MODULES = {"ADMISSIONS", "PAYMENTS", "EXAM_MANAGEMENT"}


def _enabled_module_codes(tenant):
    from apps.modules.models import TenantModule

    if tenant is None:
        return set()
    return set(
        TenantModule.objects.filter(tenant=tenant, is_enabled=True, module__is_active=True)
        .select_related("module")
        .values_list("module__code", flat=True)
    )


def _filter_permission_codes_for_tenant(codes, tenant):
    enabled_modules = _enabled_module_codes(tenant)
    filtered = set()
    for code in codes:
        module_code = PERMISSION_TO_OPTIONAL_MODULE.get(code)
        if module_code is None:
            filtered.add(code)
            continue
        if module_code in LOCAL_BLOCKED_WORKFLOW_MODULES:
            continue
        if module_code in enabled_modules:
            filtered.add(code)
    return filtered


def _active_membership(user, tenant):
    from apps.accounts.models import TenantUserMembership

    return TenantUserMembership.objects.filter(
        user=user, tenant=tenant, status=TenantUserMembership.Status.ACTIVE
    ).first()


def user_permission_codes(user, tenant):
    from .models import Permission

    if not getattr(user, "is_authenticated", False) or tenant is None:
        return set()
    if user.is_superuser:
        return set(Permission.objects.values_list("code", flat=True))
    membership = _active_membership(user, tenant)
    if membership is None:
        return set()
    codes = Permission.objects.filter(
        role_permissions__role__membership_roles__membership=membership
    ).values_list("code", flat=True)
    return _filter_permission_codes_for_tenant(codes, tenant)


def user_has_permission(user, tenant, permission_code):
    from .models import Permission

    if not getattr(user, "is_authenticated", False) or tenant is None:
        return False
    if user.is_superuser:
        return True
    membership = _active_membership(user, tenant)
    if membership is None:
        return False
    if permission_code not in _filter_permission_codes_for_tenant([permission_code], tenant):
        return False
    return Permission.objects.filter(
        code=permission_code,
        role_permissions__role__membership_roles__membership=membership,
    ).exists()


class IsPlatformStaff(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and (user.is_platform_staff or user.is_superuser)
        )


class HasTenantPermission(BasePermission):
    """Requires a resolved tenant and an active membership.

    Views declare `required_permission` as a code string or a dict keyed
    by HTTP method. When no permission is required for the method, an
    active membership in the current tenant is still mandatory.
    """

    message = "You do not have permission to perform this action for this institution."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        tenant = get_current_tenant(request)
        if tenant is None:
            return False
        required = getattr(view, "required_permission", None)
        if isinstance(required, dict):
            required = required.get(request.method)
        if required is None:
            return user.is_superuser or _active_membership(user, tenant) is not None
        return user_has_permission(user, tenant, required)
