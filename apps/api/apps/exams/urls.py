from django.urls import path

from .views import (
    ExamCandidateDetailView,
    ExamCandidateListCreateView,
    ExamCentreDetailView,
    ExamCentreListCreateView,
    ExamRoomDetailView,
    ExamRoomListCreateView,
    ExamSessionDetailView,
    ExamSessionListCreateView,
    ExamTimetableEntryDetailView,
    ExamTimetableEntryListCreateView,
    ExamsSummaryView,
    InvigilationAssignmentDetailView,
    InvigilationAssignmentListCreateView,
    SeatAssignmentDetailView,
    SeatAssignmentListCreateView,
)

urlpatterns = [
    path("exams/summary/", ExamsSummaryView.as_view(), name="exams-summary"),
    path("exams/sessions/", ExamSessionListCreateView.as_view(), name="exam-session-list"),
    path("exams/sessions/<uuid:pk>/", ExamSessionDetailView.as_view(), name="exam-session-detail"),
    path("exams/centres/", ExamCentreListCreateView.as_view(), name="exam-centre-list"),
    path("exams/centres/<uuid:pk>/", ExamCentreDetailView.as_view(), name="exam-centre-detail"),
    path("exams/rooms/", ExamRoomListCreateView.as_view(), name="exam-room-list"),
    path("exams/rooms/<uuid:pk>/", ExamRoomDetailView.as_view(), name="exam-room-detail"),
    path("exams/timetable/", ExamTimetableEntryListCreateView.as_view(), name="exam-timetable-list"),
    path("exams/timetable/<uuid:pk>/", ExamTimetableEntryDetailView.as_view(), name="exam-timetable-detail"),
    path("exams/candidates/", ExamCandidateListCreateView.as_view(), name="exam-candidate-list"),
    path("exams/candidates/<uuid:pk>/", ExamCandidateDetailView.as_view(), name="exam-candidate-detail"),
    path("exams/seats/", SeatAssignmentListCreateView.as_view(), name="exam-seat-list"),
    path("exams/seats/<uuid:pk>/", SeatAssignmentDetailView.as_view(), name="exam-seat-detail"),
    path("exams/invigilation/", InvigilationAssignmentListCreateView.as_view(), name="exam-invigilation-list"),
    path("exams/invigilation/<uuid:pk>/", InvigilationAssignmentDetailView.as_view(), name="exam-invigilation-detail"),
]
