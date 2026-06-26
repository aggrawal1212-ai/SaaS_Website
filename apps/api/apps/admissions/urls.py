from django.urls import path

from .views import (
    ApplicationDetailView,
    ApplicationFeeOrderView,
    ApplicationSubmitView,
    AdmissionsSummaryView,
    ApplicationListView,
    FeeHeadDetailView,
    FeeHeadListCreateView,
    FormDetailView,
    FormFieldDetailView,
    FormFieldListCreateView,
    FormListCreateView,
    OfferingDetailView,
    OfferingListCreateView,
    SessionDetailView,
    SessionListCreateView,
)

urlpatterns = [
    path("admissions/summary/", AdmissionsSummaryView.as_view(), name="admissions-summary"),
    path("admissions/sessions/", SessionListCreateView.as_view(), name="admission-session-list"),
    path("admissions/sessions/<uuid:pk>/", SessionDetailView.as_view(), name="admission-session-detail"),
    path("admissions/offerings/", OfferingListCreateView.as_view(), name="admission-offering-list"),
    path("admissions/offerings/<uuid:pk>/", OfferingDetailView.as_view(), name="admission-offering-detail"),
    path("admissions/forms/", FormListCreateView.as_view(), name="application-form-list"),
    path("admissions/forms/<uuid:pk>/", FormDetailView.as_view(), name="application-form-detail"),
    path("admissions/form-fields/", FormFieldListCreateView.as_view(), name="application-form-field-list"),
    path("admissions/form-fields/<uuid:pk>/", FormFieldDetailView.as_view(), name="application-form-field-detail"),
    path("admissions/fee-heads/", FeeHeadListCreateView.as_view(), name="fee-head-list"),
    path("admissions/fee-heads/<uuid:pk>/", FeeHeadDetailView.as_view(), name="fee-head-detail"),
    path("admissions/applications/", ApplicationListView.as_view(), name="application-list"),
    path("admissions/applications/<uuid:pk>/", ApplicationDetailView.as_view(), name="application-detail"),
    path("admissions/applications/<uuid:pk>/submit/", ApplicationSubmitView.as_view(), name="application-submit"),
    path("admissions/applications/<uuid:pk>/create-fee-order/", ApplicationFeeOrderView.as_view(), name="application-fee-order"),
]
