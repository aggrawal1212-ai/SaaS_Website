from django.db.models import Count

from apps.modules.services import is_module_enabled

from .models import ExamCandidate, ExamCentre, ExamRoom, ExamSession, ExamTimetableEntry, InvigilationAssignment, SeatAssignment


def exams_readiness_summary(tenant):
    sessions = ExamSession.objects.for_tenant(tenant)
    centres = ExamCentre.objects.for_tenant(tenant)
    rooms = ExamRoom.objects.for_tenant(tenant)
    timetable = ExamTimetableEntry.objects.for_tenant(tenant)
    candidates = ExamCandidate.objects.for_tenant(tenant)
    seats = SeatAssignment.objects.for_tenant(tenant)
    invigilators = InvigilationAssignment.objects.for_tenant(tenant)

    missing = []
    if not is_module_enabled(tenant, "EXAM_MANAGEMENT"):
        missing.append("Enable the Exam Management module from Module Configuration.")
    if not sessions.exists():
        missing.append("Create at least one exam session.")
    if not timetable.exists():
        missing.append("Add timetable entries for papers/exam dates.")
    if not centres.exists():
        missing.append("Create at least one exam centre.")
    if not rooms.exists():
        missing.append("Create rooms with capacity under the exam centre.")
    if not candidates.exists():
        missing.append("Add exam candidates with roll numbers.")
    if candidates.exists() and seats.count() < candidates.count():
        missing.append("Assign seats for all candidates in scheduled timetable entries.")
    if timetable.exists() and not invigilators.exists():
        missing.append("Assign invigilators to rooms for timetable entries.")

    session_status_counts = dict(sessions.values_list("status").annotate(count=Count("id")))
    paper_type_counts = dict(timetable.values_list("paper_type").annotate(count=Count("id")))

    readiness_percentage = 100 if not missing else max(0, 100 - len(missing) * 12)

    return {
        "modules": {"exam_management_enabled": is_module_enabled(tenant, "EXAM_MANAGEMENT")},
        "counts": {
            "sessions": sessions.count(),
            "scheduled_sessions": sessions.filter(status=ExamSession.Status.SCHEDULED).count(),
            "active_sessions": sessions.filter(status=ExamSession.Status.ACTIVE).count(),
            "centres": centres.count(),
            "rooms": rooms.count(),
            "room_capacity": sum(room.capacity for room in rooms),
            "timetable_entries": timetable.count(),
            "candidates": candidates.count(),
            "seat_assignments": seats.count(),
            "invigilation_assignments": invigilators.count(),
        },
        "session_status_counts": session_status_counts,
        "paper_type_counts": paper_type_counts,
        "readiness_percentage": readiness_percentage,
        "missing_steps": missing,
    }
