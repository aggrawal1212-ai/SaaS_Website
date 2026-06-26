from django.db.models import Count
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.views import TenantDetailView, TenantListCreateView
from apps.modules.permissions import RequiresModule
from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant

from .models import (
    ExamCandidate,
    ExamCentre,
    ExamRoom,
    ExamSession,
    ExamTimetableEntry,
    InvigilationAssignment,
    SeatAssignment,
)
from .serializers import (
    ExamCandidateSerializer,
    ExamCentreSerializer,
    ExamRoomSerializer,
    ExamSessionSerializer,
    ExamTimetableEntrySerializer,
    InvigilationAssignmentSerializer,
    SeatAssignmentSerializer,
)
from .services import exams_readiness_summary

_EXAMS = "exams.manage"


class _ExamView:
    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "EXAM_MANAGEMENT"


class ExamsSummaryView(_ExamView, APIView):
    required_permission = {"GET": _EXAMS}

    def get(self, request):
        return Response(exams_readiness_summary(get_current_tenant(request)))


class ExamSessionListCreateView(_ExamView, TenantListCreateView):
    model = ExamSession
    serializer_class = ExamSessionSerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}

    def get_queryset(self):
        return super().get_queryset().annotate(
            timetable_count=Count("timetable_entries", distinct=True),
            candidate_count=Count("candidates", distinct=True),
        )


class ExamSessionDetailView(_ExamView, TenantDetailView):
    model = ExamSession
    serializer_class = ExamSessionSerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}


class ExamCentreListCreateView(_ExamView, TenantListCreateView):
    model = ExamCentre
    serializer_class = ExamCentreSerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}
    ordering = "code"

    def get_queryset(self):
        return super().get_queryset().annotate(room_count=Count("rooms", distinct=True))


class ExamCentreDetailView(_ExamView, TenantDetailView):
    model = ExamCentre
    serializer_class = ExamCentreSerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}


class ExamRoomListCreateView(_ExamView, TenantListCreateView):
    model = ExamRoom
    serializer_class = ExamRoomSerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}
    ordering = "room_number"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("centre")
        centre_id = self.request.query_params.get("centre")
        if centre_id:
            queryset = queryset.filter(centre_id=centre_id)
        return queryset


class ExamRoomDetailView(_ExamView, TenantDetailView):
    model = ExamRoom
    serializer_class = ExamRoomSerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}


class ExamTimetableEntryListCreateView(_ExamView, TenantListCreateView):
    model = ExamTimetableEntry
    serializer_class = ExamTimetableEntrySerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}
    ordering = "exam_date"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("session", "program").annotate(
            seat_count=Count("seat_assignments", distinct=True),
            invigilator_count=Count("invigilation_assignments", distinct=True),
        )
        session_id = self.request.query_params.get("session")
        if session_id:
            queryset = queryset.filter(session_id=session_id)
        return queryset


class ExamTimetableEntryDetailView(_ExamView, TenantDetailView):
    model = ExamTimetableEntry
    serializer_class = ExamTimetableEntrySerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}


class ExamCandidateListCreateView(_ExamView, TenantListCreateView):
    model = ExamCandidate
    serializer_class = ExamCandidateSerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}
    ordering = "roll_number"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("session", "program", "user")
        session_id = self.request.query_params.get("session")
        if session_id:
            queryset = queryset.filter(session_id=session_id)
        return queryset


class ExamCandidateDetailView(_ExamView, TenantDetailView):
    model = ExamCandidate
    serializer_class = ExamCandidateSerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}


class SeatAssignmentListCreateView(_ExamView, TenantListCreateView):
    model = SeatAssignment
    serializer_class = SeatAssignmentSerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}
    ordering = "sequence"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("timetable_entry", "room", "candidate")
        timetable_entry_id = self.request.query_params.get("timetable_entry")
        room_id = self.request.query_params.get("room")
        if timetable_entry_id:
            queryset = queryset.filter(timetable_entry_id=timetable_entry_id)
        if room_id:
            queryset = queryset.filter(room_id=room_id)
        return queryset


class SeatAssignmentDetailView(_ExamView, TenantDetailView):
    model = SeatAssignment
    serializer_class = SeatAssignmentSerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}


class InvigilationAssignmentListCreateView(_ExamView, TenantListCreateView):
    model = InvigilationAssignment
    serializer_class = InvigilationAssignmentSerializer
    required_permission = {"GET": _EXAMS, "POST": _EXAMS}
    ordering = "staff_name"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("timetable_entry", "room", "staff_user")
        timetable_entry_id = self.request.query_params.get("timetable_entry")
        room_id = self.request.query_params.get("room")
        if timetable_entry_id:
            queryset = queryset.filter(timetable_entry_id=timetable_entry_id)
        if room_id:
            queryset = queryset.filter(room_id=room_id)
        return queryset


class InvigilationAssignmentDetailView(_ExamView, TenantDetailView):
    model = InvigilationAssignment
    serializer_class = InvigilationAssignmentSerializer
    required_permission = {"GET": _EXAMS, "PATCH": _EXAMS, "PUT": _EXAMS, "DELETE": _EXAMS}
