from rest_framework.exceptions import PermissionDenied

from apps.accounts.subadmin_access import department_scope_ids_for_subadmin, filter_people_for_subadmin
from apps.core.views import TenantDetailView, TenantListCreateView
from apps.tenants.middleware import get_current_tenant

from .models import PeopleProfile
from .serializers import PeopleProfileSerializer

_PERM = "people.manage_profiles"


def _assigned_department_ids_or_none(request):
    return department_scope_ids_for_subadmin(request.user, get_current_tenant(request))


def _require_assigned_department(request, department_id):
    assigned_ids = _assigned_department_ids_or_none(request)
    if assigned_ids is None:
        return
    if not department_id or department_id not in assigned_ids:
        raise PermissionDenied("You can manage people profiles only for your assigned departments.")


class PeopleProfileListCreateView(TenantListCreateView):
    model = PeopleProfile
    serializer_class = PeopleProfileSerializer
    required_permission = {"POST": _PERM}
    ordering = "full_name"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = PeopleProfile.objects.for_tenant(tenant).select_related("department", "photo_file", "user").order_by("full_name")
        return filter_people_for_subadmin(self.request.user, tenant, queryset)

    def perform_create(self, serializer):
        department = serializer.validated_data.get("department")
        _require_assigned_department(self.request, department.id if department else None)
        super().perform_create(serializer)


class PeopleProfileDetailView(TenantDetailView):
    model = PeopleProfile
    serializer_class = PeopleProfileSerializer
    required_permission = {"PATCH": _PERM, "PUT": _PERM, "DELETE": _PERM}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = PeopleProfile.objects.for_tenant(tenant).select_related("department", "photo_file", "user").order_by("full_name")
        return filter_people_for_subadmin(self.request.user, tenant, queryset)

    def perform_update(self, serializer):
        department = serializer.validated_data.get("department", getattr(serializer.instance, "department", None))
        _require_assigned_department(self.request, department.id if department else None)
        super().perform_update(serializer)
