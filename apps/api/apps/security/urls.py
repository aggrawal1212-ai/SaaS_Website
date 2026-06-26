from django.urls import path

from . import views

urlpatterns = [
    path("security/summary/", views.TenantSecurityPrivacySummaryView.as_view()),
    path("security/controls/", views.TenantSecurityControlsView.as_view()),
    path("security/controls/<uuid:control_id>/", views.TenantSecurityControlUpdateView.as_view()),
    path("security/headers/", views.SecurityHeadersPolicyView.as_view()),
    path("security/csp-reports/", views.CspViolationReportView.as_view()),
    path("security/csp-reports/<uuid:report_id>/", views.TenantCspViolationReportUpdateView.as_view()),
    path("privacy/inventory/", views.TenantPrivacyInventoryView.as_view()),
    path("privacy/purposes/<uuid:purpose_id>/", views.TenantPrivacyPurposeUpdateView.as_view()),
    path("privacy/requests/", views.TenantDataSubjectRequestListView.as_view()),
    path("privacy/requests/<uuid:request_id>/", views.TenantDataSubjectRequestUpdateView.as_view()),
    path("security/incidents/", views.TenantSecurityIncidentListView.as_view()),
    path("security/incidents/<uuid:incident_id>/", views.TenantSecurityIncidentUpdateView.as_view()),
    path("platform/security/overview/", views.PlatformSecurityPrivacyOverviewView.as_view()),
    path("platform/security/configuration/", views.PlatformSecurityConfigurationView.as_view()),
    path("platform/security/dependency-scans/", views.PlatformDependencyScanView.as_view()),
    path("platform/security/closeout/", views.PlatformSecurityCloseoutView.as_view()),
    path("platform/security/production-environment/", views.PlatformProductionEnvironmentChecklistView.as_view()),
    path("platform/security/production-closeout/", views.PlatformProductionCloseoutView.as_view()),
    path("platform/security/tenants/<slug:tenant_slug>/", views.PlatformTenantSecurityPrivacyDetailView.as_view()),
]
