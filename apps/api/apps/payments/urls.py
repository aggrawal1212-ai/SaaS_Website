from django.urls import path

from .views import (
    MockPaymentSimulationView,
    PaymentGatewayListView,
    PaymentOrderListView,
    PaymentSettingsView,
    PaymentSummaryView,
    PaymentWebhookView,
    PlatformBillingOverviewView,
    PlatformSubscriptionPlanListView,
    PlatformSubscriptionPlanSeedView,
    PlatformTenantBillingDetailView,
    PlatformTenantInvoiceCreateView,
    PlatformTenantPlanLimitOverrideView,
    PlatformTenantSubscriptionAssignView,
    TenantBillingSummaryView,
)

urlpatterns = [

    path("billing/summary/", TenantBillingSummaryView.as_view(), name="tenant-billing-summary"),
    path("platform/billing/plans/", PlatformSubscriptionPlanListView.as_view(), name="platform-billing-plan-list"),
    path("platform/billing/plans/seed-defaults/", PlatformSubscriptionPlanSeedView.as_view(), name="platform-billing-plan-seed"),
    path("platform/billing/tenants/", PlatformBillingOverviewView.as_view(), name="platform-billing-overview"),
    path("platform/billing/tenants/<slug:tenant_slug>/", PlatformTenantBillingDetailView.as_view(), name="platform-tenant-billing-detail"),
    path("platform/billing/tenants/<slug:tenant_slug>/subscriptions/", PlatformTenantSubscriptionAssignView.as_view(), name="platform-tenant-subscription-assign"),
    path("platform/billing/tenants/<slug:tenant_slug>/invoices/", PlatformTenantInvoiceCreateView.as_view(), name="platform-tenant-invoice-create"),
    path("platform/billing/tenants/<slug:tenant_slug>/limit-overrides/", PlatformTenantPlanLimitOverrideView.as_view(), name="platform-tenant-limit-override"),
    path("payments/gateways/", PaymentGatewayListView.as_view(), name="payment-gateway-list"),
    path("payments/summary/", PaymentSummaryView.as_view(), name="payment-summary"),
    path("payments/orders/", PaymentOrderListView.as_view(), name="payment-order-list"),
    path("payments/orders/<uuid:pk>/simulate-mock/", MockPaymentSimulationView.as_view(), name="payment-mock-simulate"),
    path("payments/settings/", PaymentSettingsView.as_view(), name="payment-settings"),
    path("payments/webhooks/<str:gateway_code>/", PaymentWebhookView.as_view(), name="payment-webhook"),
]
