from django.urls import path

from .views import (
    CommitteeDetailView,
    CommitteeListCreateView,
    CommitteeMemberDetailView,
    CommitteeMemberListCreateView,
)

urlpatterns = [
    path("committees/", CommitteeListCreateView.as_view(), name="committee-list"),
    path("committees/<uuid:pk>/", CommitteeDetailView.as_view(), name="committee-detail"),
    path("committee-members/", CommitteeMemberListCreateView.as_view(), name="committee-member-list"),
    path("committee-members/<uuid:pk>/", CommitteeMemberDetailView.as_view(), name="committee-member-detail"),
]
