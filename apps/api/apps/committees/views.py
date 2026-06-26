from apps.core.views import TenantDetailView, TenantListCreateView

from .models import Committee, CommitteeMember
from .serializers import CommitteeMemberSerializer, CommitteeSerializer

_PERM = "committees.manage"


class CommitteeListCreateView(TenantListCreateView):
    model = Committee
    serializer_class = CommitteeSerializer
    required_permission = {"POST": _PERM}
    ordering = "name"


class CommitteeDetailView(TenantDetailView):
    model = Committee
    serializer_class = CommitteeSerializer
    required_permission = {"PATCH": _PERM, "PUT": _PERM, "DELETE": _PERM}


class CommitteeMemberListCreateView(TenantListCreateView):
    model = CommitteeMember
    serializer_class = CommitteeMemberSerializer
    required_permission = {"POST": _PERM}
    ordering = "sequence"


class CommitteeMemberDetailView(TenantDetailView):
    model = CommitteeMember
    serializer_class = CommitteeMemberSerializer
    required_permission = {"PATCH": _PERM, "PUT": _PERM, "DELETE": _PERM}
