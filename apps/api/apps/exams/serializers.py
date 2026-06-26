from rest_framework import serializers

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


class TenantScopedRelationMixin:
    def current_tenant(self):
        request = self.context.get("request") if hasattr(self, "context") else None
        return get_current_tenant(request) if request is not None else None

    def _ensure_same_tenant(self, attrs, field_name):
        tenant = self.current_tenant()
        value = attrs.get(field_name)
        if tenant is not None and value is not None and getattr(value, "tenant_id", None) != tenant.id:
            raise serializers.ValidationError({field_name: "Selected record does not belong to this institution."})


class ExamSessionSerializer(serializers.ModelSerializer):
    timetable_count = serializers.IntegerField(read_only=True)
    candidate_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ExamSession
        fields = [
            "id", "name", "academic_year", "exam_type", "status", "start_date", "end_date",
            "timetable_count", "candidate_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "timetable_count", "candidate_count", "created_at", "updated_at"]


class ExamCentreSerializer(serializers.ModelSerializer):
    room_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ExamCentre
        fields = ["id", "code", "name", "address", "is_active", "room_count", "created_at", "updated_at"]
        read_only_fields = ["id", "room_count", "created_at", "updated_at"]


class ExamRoomSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    centre_code = serializers.CharField(source="centre.code", read_only=True)
    centre_name = serializers.CharField(source="centre.name", read_only=True)

    class Meta:
        model = ExamRoom
        fields = [
            "id", "centre", "centre_code", "centre_name", "room_number", "building", "floor",
            "capacity", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "centre_code", "centre_name", "created_at", "updated_at"]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "centre")
        return attrs


class ExamTimetableEntrySerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    session_name = serializers.CharField(source="session.name", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)
    seat_count = serializers.IntegerField(read_only=True)
    invigilator_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ExamTimetableEntry
        fields = [
            "id", "session", "session_name", "program", "program_name", "program_code",
            "course_code", "course_title", "paper_code", "paper_title", "paper_type",
            "exam_date", "start_time", "end_time", "max_marks", "min_marks",
            "seat_count", "invigilator_count", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "session_name", "program_name", "program_code", "seat_count",
            "invigilator_count", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "session")
        self._ensure_same_tenant(attrs, "program")
        start_time = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end_time = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start_time and end_time and end_time <= start_time:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs


class ExamCandidateSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    session_name = serializers.CharField(source="session.name", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)

    class Meta:
        model = ExamCandidate
        fields = [
            "id", "session", "session_name", "program", "program_name", "program_code", "user",
            "roll_number", "enrollment_number", "full_name", "status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "session_name", "program_name", "program_code", "created_at", "updated_at"]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "session")
        self._ensure_same_tenant(attrs, "program")
        return attrs


class SeatAssignmentSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    paper_code = serializers.CharField(source="timetable_entry.paper_code", read_only=True)
    paper_title = serializers.CharField(source="timetable_entry.paper_title", read_only=True)
    room_number = serializers.CharField(source="room.room_number", read_only=True)
    candidate_roll_number = serializers.CharField(source="candidate.roll_number", read_only=True)
    candidate_name = serializers.CharField(source="candidate.full_name", read_only=True)

    class Meta:
        model = SeatAssignment
        fields = [
            "id", "timetable_entry", "paper_code", "paper_title", "room", "room_number",
            "candidate", "candidate_roll_number", "candidate_name", "seat_label",
            "row_number", "column_number", "sequence", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "paper_code", "paper_title", "room_number", "candidate_roll_number",
            "candidate_name", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "timetable_entry")
        self._ensure_same_tenant(attrs, "room")
        self._ensure_same_tenant(attrs, "candidate")
        timetable_entry = attrs.get("timetable_entry") or getattr(self.instance, "timetable_entry", None)
        candidate = attrs.get("candidate") or getattr(self.instance, "candidate", None)
        if timetable_entry and candidate and candidate.session_id != timetable_entry.session_id:
            raise serializers.ValidationError({"candidate": "Candidate must belong to the same exam session as the timetable entry."})
        return attrs


class InvigilationAssignmentSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    paper_code = serializers.CharField(source="timetable_entry.paper_code", read_only=True)
    paper_title = serializers.CharField(source="timetable_entry.paper_title", read_only=True)
    room_number = serializers.CharField(source="room.room_number", read_only=True)

    class Meta:
        model = InvigilationAssignment
        fields = [
            "id", "timetable_entry", "paper_code", "paper_title", "room", "room_number",
            "staff_user", "staff_name", "designation", "role", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "paper_code", "paper_title", "room_number", "created_at", "updated_at"]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "timetable_entry")
        self._ensure_same_tenant(attrs, "room")
        timetable_entry = attrs.get("timetable_entry") or getattr(self.instance, "timetable_entry", None)
        room = attrs.get("room") or getattr(self.instance, "room", None)
        if timetable_entry and room and room.tenant_id != timetable_entry.tenant_id:
            raise serializers.ValidationError({"room": "Room must belong to the same institution as the timetable entry."})
        return attrs
