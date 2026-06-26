from django.urls import path

from .views import PeopleProfileDetailView, PeopleProfileListCreateView

urlpatterns = [
    path("people/", PeopleProfileListCreateView.as_view(), name="people-list"),
    path("people/<uuid:pk>/", PeopleProfileDetailView.as_view(), name="people-detail"),
]
