from django.urls import path

from .views import (
    GenerateDisclosureReviewReminderView,
    NotificationArchiveView,
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationSummaryView,
)

urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path("notifications/summary/", NotificationSummaryView.as_view(), name="notification-summary"),
    path("notifications/mark-all-read/", NotificationMarkAllReadView.as_view(), name="notification-mark-all-read"),
    path("notifications/generate-disclosure-review-reminders/", GenerateDisclosureReviewReminderView.as_view(), name="notification-generate-disclosure-review-reminders"),
    path("notifications/<uuid:pk>/read/", NotificationMarkReadView.as_view(), name="notification-read"),
    path("notifications/<uuid:pk>/archive/", NotificationArchiveView.as_view(), name="notification-archive"),
]
