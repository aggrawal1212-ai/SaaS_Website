from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.modules.permissions import RequiresModule
from apps.modules.services import is_module_enabled
from apps.rbac.permissions import HasTenantPermission, IsPlatformStaff
from apps.tenants.middleware import get_current_tenant

from .adapters import _ADAPTERS
from .models import PaymentGateway, PaymentOrder, SubscriptionInvoice, SubscriptionPlan, TenantPaymentSettings
from .serializers import PaymentGatewaySerializer, PaymentOrderSerializer, SubscriptionInvoiceSerializer, SubscriptionPlanSerializer, TenantPaymentSettingsSerializer
from .services import assign_tenant_subscription, create_or_update_subscription_plan, create_subscription_invoice, handle_webhook, platform_billing_overview, seed_subscription_plans, simulate_mock_payment, tenant_billing_overview, upsert_plan_limit_override


def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


class PaymentGatewayListView(generics.ListAPIView):
    serializer_class = PaymentGatewaySerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "payments.manage_settings"}

    def get_queryset(self):
        return PaymentGateway.objects.filter(is_active=True).order_by("name")


class PaymentSummaryView(APIView):
    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "PAYMENTS"
    required_permission = {"GET": "payments.view_reconciliation"}

    def get(self, request):
        tenant = get_current_tenant(request)
        orders = PaymentOrder.objects.for_tenant(tenant)
        settings = TenantPaymentSettings.objects.for_tenant(tenant)
        status_counts = dict(orders.values_list("status").annotate(count=Count("id")))
        missing_steps = []
        if not is_module_enabled(tenant, "PAYMENTS"):
            missing_steps.append("Enable the Payments module.")
        if not settings.filter(is_enabled=True).exists():
            missing_steps.append("Configure and enable at least one gateway. Use mock for local testing.")
        return Response({
            "counts": {
                "orders": orders.count(),
                "settings": settings.count(),
                "enabled_gateways": settings.filter(is_enabled=True).count(),
                "paid_orders": orders.filter(status=PaymentOrder.Status.PAID).count(),
                "pending_orders": orders.filter(status=PaymentOrder.Status.PENDING).count(),
                "failed_orders": orders.filter(status=PaymentOrder.Status.FAILED).count(),
            },
            "amounts": {
                "total_ordered_paise": orders.aggregate(total=Sum("amount_paise"))["total"] or 0,
                "total_paid_paise": orders.filter(status=PaymentOrder.Status.PAID).aggregate(total=Sum("amount_paise"))["total"] or 0,
            },
            "status_counts": status_counts,
            "readiness_percentage": 100 if not missing_steps else max(0, 100 - 35 * len(missing_steps)),
            "missing_steps": missing_steps,
        })


class PaymentOrderListView(generics.ListAPIView):
    serializer_class = PaymentOrderSerializer
    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "PAYMENTS"
    required_permission = {"GET": "payments.view_reconciliation"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = PaymentOrder.objects.for_tenant(tenant).prefetch_related("attempts").select_related("receipt").order_by("-created_at")
        status_value = self.request.query_params.get("status")
        source_module = self.request.query_params.get("source_module")
        if status_value:
            queryset = queryset.filter(status=status_value)
        if source_module:
            queryset = queryset.filter(source_module=source_module)
        return queryset


class PaymentSettingsView(APIView):
    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "PAYMENTS"
    required_permission = {"GET": "payments.manage_settings", "POST": "payments.manage_settings"}

    def get(self, request):
        tenant = get_current_tenant(request)
        settings_qs = TenantPaymentSettings.objects.for_tenant(tenant).order_by("gateway_code")
        return Response(TenantPaymentSettingsSerializer(settings_qs, many=True).data)

    def post(self, request):
        tenant = get_current_tenant(request)
        gateway_code = request.data.get("gateway_code", "")
        if not PaymentGateway.objects.filter(code=gateway_code, is_active=True).exists():
            raise ValidationError({"gateway_code": "Unknown or inactive gateway."})
        if gateway_code not in _ADAPTERS:
            raise ValidationError({"gateway_code": "No adapter is available for this gateway yet."})
        settings_obj, _ = TenantPaymentSettings.objects.update_or_create(
            tenant=tenant,
            gateway_code=gateway_code,
            defaults={
                "config": request.data.get("config", {}),
                "is_enabled": _parse_bool(request.data.get("is_enabled", False)),
            },
        )
        return Response(TenantPaymentSettingsSerializer(settings_obj).data, status=201)


class MockPaymentSimulationView(APIView):
    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "PAYMENTS"
    required_permission = {"POST": "payments.view_reconciliation"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        order = get_object_or_404(PaymentOrder.objects.for_tenant(tenant), pk=pk)
        status_value = request.data.get("status", "paid")
        if status_value not in {"paid", "failed"}:
            return Response({"detail": "status must be paid or failed."}, status=status.HTTP_400_BAD_REQUEST)
        simulate_mock_payment(order, actor=request.user, status=status_value)
        order.refresh_from_db()
        return Response(PaymentOrderSerializer(order).data)


class PaymentWebhookView(APIView):
    """POST /api/v1/payments/webhooks/{gateway_code}/ - gateway callbacks.

    Always returns 200 so gateways do not retry forever; invalid signatures are
    recorded with signature_valid=False and ignored.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, gateway_code):
        event = handle_webhook(gateway_code, request.data, request.headers)
        return Response({"received": True, "signature_valid": event.signature_valid})



class TenantBillingSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "billing.view"}

    def get(self, request):
        return Response(tenant_billing_overview(get_current_tenant(request)))


class PlatformSubscriptionPlanListView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        include_archived = _parse_bool(request.query_params.get("include_archived", False))
        queryset = SubscriptionPlan.objects.order_by("tier_order", "name")
        if not include_archived:
            queryset = queryset.filter(status=SubscriptionPlan.Status.ACTIVE)
        return Response({"results": SubscriptionPlanSerializer(queryset, many=True).data})

    def post(self, request):
        try:
            plan = create_or_update_subscription_plan(actor=request.user, data=request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SubscriptionPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class PlatformSubscriptionPlanSeedView(APIView):
    permission_classes = [IsPlatformStaff]

    def post(self, request):
        plans = seed_subscription_plans()
        return Response({"created_or_updated": len(plans), "results": SubscriptionPlanSerializer(plans, many=True).data})


class PlatformBillingOverviewView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        return Response(platform_billing_overview(limit=_limit(request.query_params.get("limit"), default=100, maximum=500)))


class PlatformTenantBillingDetailView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request, tenant_slug):
        tenant = _tenant_by_slug(tenant_slug)
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(tenant_billing_overview(tenant))


class PlatformTenantSubscriptionAssignView(APIView):
    permission_classes = [IsPlatformStaff]

    def post(self, request, tenant_slug):
        tenant = _tenant_by_slug(tenant_slug)
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            subscription = assign_tenant_subscription(tenant=tenant, actor=request.user, data=request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(tenant_billing_overview(tenant), status=status.HTTP_201_CREATED)


class PlatformTenantInvoiceCreateView(APIView):
    permission_classes = [IsPlatformStaff]

    def post(self, request, tenant_slug):
        tenant = _tenant_by_slug(tenant_slug)
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            invoice = create_subscription_invoice(tenant=tenant, actor=request.user, data=request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SubscriptionInvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)


class PlatformTenantPlanLimitOverrideView(APIView):
    permission_classes = [IsPlatformStaff]

    def post(self, request, tenant_slug):
        tenant = _tenant_by_slug(tenant_slug)
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            override = upsert_plan_limit_override(tenant=tenant, actor=request.user, data=request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(tenant_billing_overview(tenant), status=status.HTTP_201_CREATED)


def _tenant_by_slug(tenant_slug):
    from apps.tenants.models import Tenant

    return Tenant.objects.filter(slug=tenant_slug).first()


def _limit(raw_value, *, default: int, maximum: int) -> int:
    try:
        value = int(raw_value or default)
    except (TypeError, ValueError):
        value = default
    return max(1, min(value, maximum))
