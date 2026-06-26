from django.urls import path

from .views import ModuleListView, TenantFeatureAccessView, TenantModuleListView, TenantModuleSummaryView, TenantModuleToggleView

urlpatterns = [
    path("modules/", ModuleListView.as_view(), name="module-list"),
    path("tenant-modules/", TenantModuleListView.as_view(), name="tenant-module-list"),
    path("tenant-modules/summary/", TenantModuleSummaryView.as_view(), name="tenant-module-summary"),
    path("tenant-modules/feature-access/", TenantFeatureAccessView.as_view(), name="tenant-feature-access"),
    path("tenant-modules/<str:module_code>/", TenantModuleToggleView.as_view(), name="tenant-module-toggle"),
]
