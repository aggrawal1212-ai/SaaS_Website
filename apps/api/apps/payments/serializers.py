from rest_framework import serializers

from .models import PaymentAttempt, PaymentGateway, PaymentOrder, PlanLimitOverride, Receipt, SubscriptionInvoice, SubscriptionPlan, TenantPaymentSettings, TenantSubscription


class PaymentGatewaySerializer(serializers.ModelSerializer):
    adapter_available = serializers.SerializerMethodField()

    class Meta:
        model = PaymentGateway
        fields = ["code", "name", "is_active", "adapter_available"]

    def get_adapter_available(self, obj):
        from .adapters import _ADAPTERS
        return obj.code in _ADAPTERS


class PaymentAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentAttempt
        fields = [
            "id", "gateway_code", "gateway_order_id", "gateway_payment_id",
            "status", "created_at", "updated_at",
        ]
        read_only_fields = fields


class ReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Receipt
        fields = ["id", "receipt_number", "issued_at"]
        read_only_fields = fields


class PaymentOrderSerializer(serializers.ModelSerializer):
    amount_rupees = serializers.SerializerMethodField()
    attempts = PaymentAttemptSerializer(many=True, read_only=True)
    receipt = ReceiptSerializer(read_only=True)

    class Meta:
        model = PaymentOrder
        fields = [
            "id", "source_module", "source_object_id", "amount_paise", "amount_rupees",
            "currency", "status", "gateway_code", "attempts", "receipt", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_amount_rupees(self, obj):
        return round(obj.amount_paise / 100, 2)


class TenantPaymentSettingsSerializer(serializers.ModelSerializer):
    gateway_name = serializers.SerializerMethodField()

    class Meta:
        model = TenantPaymentSettings
        fields = ["id", "gateway_code", "gateway_name", "config", "is_enabled", "created_at", "updated_at"]
        read_only_fields = ["id", "gateway_name", "created_at", "updated_at"]

    def get_gateway_name(self, obj):
        gateway = PaymentGateway.objects.filter(code=obj.gateway_code).first()
        return gateway.name if gateway else obj.gateway_code



class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = [
            "id", "code", "name", "description", "status", "tier_order", "currency",
            "monthly_price_paise", "annual_price_paise", "trial_days", "support_level",
            "is_public", "features", "limits", "metadata", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class TenantSubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)
    plan_code = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = TenantSubscription
        fields = [
            "id", "plan", "plan_code", "status", "billing_cycle", "starts_at",
            "current_period_start", "current_period_end", "trial_ends_at", "grace_ends_at",
            "cancelled_at", "suspension_reason", "manual_billing_notes", "metadata",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "plan", "created_at", "updated_at"]


class PlanLimitOverrideSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanLimitOverride
        fields = ["id", "limit_key", "value", "reason", "expires_at", "metadata", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class SubscriptionInvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionInvoice
        fields = [
            "id", "invoice_number", "status", "amount_paise", "currency", "issued_on",
            "due_on", "paid_at", "notes", "metadata", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
