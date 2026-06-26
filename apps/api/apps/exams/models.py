"""Local-first exam management foundation.

This app covers the minimum operational exam administration loop needed before
later adding advanced workflows such as admit cards, answer-book dispatch,
marks entry, and result publication.
"""
from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class ExamSession(BaseModel):
    class ExamType(models.TextChoices):
        SEMESTER = "semester", "Semester"
        ANNUAL = "annual", "Annual"
        SUPPLEMENTARY = "supplementary", "Supplementary"
        ENTRANCE = "entrance", "Entrance"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_sessions")
    name = models.CharField(max_length=255)
    academic_year = models.CharField(max_length=16)
    exam_type = models.CharField(max_length=24, choices=ExamType.choices, default=ExamType.SEMESTER)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name", "academic_year"], name="uniq_exam_session_tenant_name_year")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.academic_year})"


class ExamCentre(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_centres")
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="uniq_exam_centre_tenant_code")]
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class ExamRoom(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_rooms")
    centre = models.ForeignKey(ExamCentre, on_delete=models.CASCADE, related_name="rooms")
    room_number = models.CharField(max_length=64)
    building = models.CharField(max_length=128, blank=True)
    floor = models.CharField(max_length=64, blank=True)
    capacity = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["centre", "room_number"], name="uniq_exam_room_centre_number")]
        ordering = ["centre__code", "room_number"]

    def __str__(self):
        return f"{self.centre.code} / {self.room_number}"


class ExamTimetableEntry(BaseModel):
    class PaperType(models.TextChoices):
        THEORY = "theory", "Theory"
        PRACTICAL = "practical", "Practical"
        VIVA = "viva", "Viva"
        PROJECT = "project", "Project"
        INTERNAL = "internal", "Internal"
        OTHER = "other", "Other"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_timetable_entries")
    session = models.ForeignKey(ExamSession, on_delete=models.CASCADE, related_name="timetable_entries")
    program = models.ForeignKey("academics.Program", null=True, blank=True, on_delete=models.SET_NULL, related_name="exam_timetable_entries")
    course_code = models.CharField(max_length=64, blank=True)
    course_title = models.CharField(max_length=255)
    paper_code = models.CharField(max_length=64)
    paper_title = models.CharField(max_length=255)
    paper_type = models.CharField(max_length=24, choices=PaperType.choices, default=PaperType.THEORY)
    exam_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_marks = models.PositiveIntegerField(null=True, blank=True)
    min_marks = models.PositiveIntegerField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["session", "paper_code", "exam_date", "start_time"], name="uniq_exam_timetable_session_paper_slot")]
        ordering = ["exam_date", "start_time", "paper_code"]

    def __str__(self):
        return f"{self.session.name} - {self.paper_code}"


class ExamCandidate(BaseModel):
    class Status(models.TextChoices):
        REGULAR = "regular", "Regular"
        PRIVATE = "private", "Private"
        ATKT = "atkt", "ATKT"
        EX = "ex", "Ex"
        BACKLOG = "backlog", "Backlog"
        OTHER = "other", "Other"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_candidates")
    session = models.ForeignKey(ExamSession, on_delete=models.CASCADE, related_name="candidates")
    program = models.ForeignKey("academics.Program", null=True, blank=True, on_delete=models.SET_NULL, related_name="exam_candidates")
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="exam_candidate_profiles")
    roll_number = models.CharField(max_length=64)
    enrollment_number = models.CharField(max_length=64, blank=True)
    full_name = models.CharField(max_length=255)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.REGULAR)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["session", "roll_number"], name="uniq_exam_candidate_session_roll")]
        ordering = ["roll_number"]

    def __str__(self):
        return f"{self.roll_number} - {self.full_name}"


class SeatAssignment(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_seat_assignments")
    timetable_entry = models.ForeignKey(ExamTimetableEntry, on_delete=models.CASCADE, related_name="seat_assignments")
    room = models.ForeignKey(ExamRoom, on_delete=models.CASCADE, related_name="seat_assignments")
    candidate = models.ForeignKey(ExamCandidate, on_delete=models.CASCADE, related_name="seat_assignments")
    seat_label = models.CharField(max_length=64)
    row_number = models.PositiveIntegerField(null=True, blank=True)
    column_number = models.PositiveIntegerField(null=True, blank=True)
    sequence = models.PositiveIntegerField(default=0)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["timetable_entry", "candidate"], name="uniq_exam_seat_entry_candidate"),
            models.UniqueConstraint(fields=["timetable_entry", "room", "seat_label"], name="uniq_exam_seat_entry_room_label"),
        ]
        ordering = ["timetable_entry__exam_date", "room__room_number", "sequence", "seat_label"]


class InvigilationAssignment(BaseModel):
    class Role(models.TextChoices):
        INVIGILATOR = "invigilator", "Invigilator"
        SENIOR_INVIGILATOR = "senior_invigilator", "Senior Invigilator"
        RELIEVER = "reliever", "Reliever"
        SUPERINTENDENT = "superintendent", "Superintendent"
        OBSERVER = "observer", "Observer"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="exam_invigilation_assignments")
    timetable_entry = models.ForeignKey(ExamTimetableEntry, on_delete=models.CASCADE, related_name="invigilation_assignments")
    room = models.ForeignKey(ExamRoom, on_delete=models.CASCADE, related_name="invigilation_assignments")
    staff_user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="exam_invigilation_assignments")
    staff_name = models.CharField(max_length=255)
    designation = models.CharField(max_length=128, blank=True)
    role = models.CharField(max_length=32, choices=Role.choices, default=Role.INVIGILATOR)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["timetable_entry", "room", "staff_name", "role"], name="uniq_exam_invigilation_staff_slot")]
        ordering = ["timetable_entry__exam_date", "room__room_number", "staff_name"]
