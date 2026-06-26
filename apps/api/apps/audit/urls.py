from django.urls import path

from .views import AuditLogCatalogView, AuditLogExportXlsxView, AuditLogListView, AuditRetentionPolicyView, AuditSummaryView

urlpatterns = [
    path("audit-logs/catalog/", AuditLogCatalogView.as_view(), name="audit-log-catalog"),
    path("audit-logs/", AuditLogListView.as_view(), name="audit-log-list"),
    path("audit-logs/export.xlsx", AuditLogExportXlsxView.as_view(), name="audit-log-export-xlsx"),
    path("audit-logs/summary/", AuditSummaryView.as_view(), name="audit-log-summary"),
    path("audit-logs/retention/", AuditRetentionPolicyView.as_view(), name="audit-log-retention"),
]
