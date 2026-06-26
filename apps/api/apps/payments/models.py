"""Payment abstraction layer (project plan Phase 8 / section 20.12).

Source modules (admissions, etc.) only talk to apps.payments.services,
never to gateway SDKs directly.
"""
from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class PaymentGateway(BaseModel):
    """Global gateway provider catalog."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class TenantPaymentSettings(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="payment_settings")
    gateway_code = models.CharField(max_length=32)
    config = models.JSONField(default=dict, blank=True)  # keys/secrets per gateway
    is_enabled = models.BooleanField(default=False)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "gateway_code"], name="uniq_tenant_gateway")]
        verbose_name_plural = "tenant payment settings"


class PaymentOrder(BaseModel):
    class Status(models.TextChoices):
        CREATED = "created"
        PENDING = "pending"
        PAID = "paid"
        FAILED = "failed"
        CANCELLED = "cancelled"
        REFUNDED = "refunded"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="payment_orders")
    source_module = models.CharField(max_length=32)
    source_object_id = models.UUIDField()
    amount_paise = models.BigIntegerField()
    currency = models.CharField(max_length=8, default="INR")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CREATED)
    gateway_code = models.CharField(max_length=32)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    objects = TenantOwnedQuerySet.as_manager()


class PaymentAttempt(BaseModel):
    class Status(models.TextChoices):
        INITIATED = "initiated"
        SUCCESS = "success"
        FAILED = "failed"
        CANCELLED = "cancelled"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="payment_attempts")
    order = models.ForeignKey(PaymentOrder, on_delete=models.CASCADE, related_name="attempts")
    gateway_code = models.CharField(max_length=32)
    gateway_order_id = models.CharField(max_length=128, blank=True)
    gateway_payment_id = models.CharField(max_length=128, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INITIATED)
    raw_response = models.JSONField(default=dict, blank=True)

    objects = TenantOwnedQuerySet.as_manager()


class PaymentWebhookEvent(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", null=True, blank=True, on_delete=models.SET_NULL, related_name="payment_webhook_events")
    gateway_code = models.CharField(max_length=32)
    event_type = models.CharField(max_length=64, blank=True)
    gateway_event_id = models.CharField(max_length=128, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    signature_valid = models.BooleanField(default=False)
    processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)


class PaymentRefund(BaseModel):
    class Status(models.TextChoices):
        INITIATED = "initiated"
        PROCESSED = "processed"
        FAILED = "failed"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="payment_refunds")
    order = models.ForeignKey(PaymentOrder, on_delete=models.CASCADE, related_name="refunds")
    amount_paise = models.BigIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INITIATED)
    gateway_refund_id = models.CharField(max_length=128, blank=True)
    reason = models.TextField(blank=True)

    objects = TenantOwnedQuerySet.as_manager()


class Receipt(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="receipts")
    order = models.OneToOneField(PaymentOrder, on_delete=models.CASCADE, related_name="receipt")
    receipt_number = models.CharField(max_length=64)
    issued_at = models.DateTimeField(auto_now_add=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "receipt_number"], name="uniq_receipt_number")]



class SubscriptionPlan(BaseModel):
    """Global SaaS plan catalog for manual billing and limit visibility.

    P10 Part 1 keeps enforcement soft by design: plan limits are measured and
    reported, but existing tenant data is never deleted or hidden because of a
    plan change.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    class SupportLevel(models.TextChoices):
        COMMUNITY = "community", "Community"
        STANDARD = "standard", "Standard"
        PRIORITY = "priority", "Priority"
        DEDICATED = "dedicated", "Dedicated"

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    tier_order = models.PositiveIntegerField(default=0)
    currency = models.CharField(max_length=8, default="INR")
    monthly_price_paise = models.BigIntegerField(default=0)
    annual_price_paise = models.BigIntegerField(default=0)
    trial_days = models.PositiveIntegerField(default=0)
    support_level = models.CharField(max_length=24, choices=SupportLevel.choices, default=SupportLevel.STANDARD)
    is_public = models.BooleanField(default=True)
    features = models.JSONField(default=dict, blank=True)
    limits = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["tier_order", "name"]
        indexes = [
            models.Index(fields=["status", "is_public"], name="subplan_status_public_idx"),
            models.Index(fields=["tier_order"], name="subplan_tier_order_idx"),
        ]

    def __str__(self):
        return self.code


class TenantSubscription(BaseModel):
    """Manual-first tenant subscription record.

    A tenant may have historical subscriptions; the service layer selects the
    latest active/trial/grace record as the current subscription.
    """

    class Status(models.TextChoices):
        TRIALING = "trialing", "Trialing"
        ACTIVE = "active", "Active"
        GRACE = "grace", "Grace period"
        SUSPENDED = "suspended", "Suspended"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    class BillingCycle(models.TextChoices):
        MANUAL = "manual", "Manual"
        MONTHLY = "monthly", "Monthly"
        ANNUAL = "annual", "Annual"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="tenant_subscriptions")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.TRIALING)
    billing_cycle = models.CharField(max_length=16, choices=BillingCycle.choices, default=BillingCycle.MANUAL)
    starts_at = models.DateTimeField(null=True, blank=True)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    grace_ends_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.TextField(blank=True)
    manual_billing_notes = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_subscriptions")
    updated_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="updated_subscriptions")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"], name="tenantsub_tenant_status_idx"),
            models.Index(fields=["current_period_end"], name="tenantsub_period_end_idx"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.plan.code}:{self.status}"


class PlanLimitOverride(BaseModel):
    """Tenant-specific limit override applied above the plan catalog value."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="plan_limit_overrides")
    limit_key = models.SlugField(max_length=80)
    value = models.BigIntegerField(null=True, blank=True, help_text="Null means unlimited for this limit.")
    reason = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    updated_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="updated_plan_limit_overrides")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["limit_key"]
        constraints = [models.UniqueConstraint(fields=["tenant", "limit_key"], name="uniq_tenant_plan_limit_override")]
        indexes = [models.Index(fields=["tenant", "limit_key"], name="planlimit_tenant_key_idx")]

    def __str__(self):
        return f"{self.tenant_id}:{self.limit_key}"


class SubscriptionInvoice(BaseModel):
    """Manual billing invoice ledger for SaaS subscriptions."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        PAID = "paid", "Paid"
        OVERDUE = "overdue", "Overdue"
        VOID = "void", "Void"
        CANCELLED = "cancelled", "Cancelled"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="subscription_invoices")
    subscription = models.ForeignKey(TenantSubscription, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    invoice_number = models.CharField(max_length=80)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    amount_paise = models.BigIntegerField(default=0)
    currency = models.CharField(max_length=8, default="INR")
    issued_on = models.DateField(null=True, blank=True)
    due_on = models.DateField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_subscription_invoices")
    updated_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="updated_subscription_invoices")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["-issued_on", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["tenant", "invoice_number"], name="uniq_tenant_subscription_invoice")]
        indexes = [
            models.Index(fields=["tenant", "status"], name="subinvoice_tenant_status_idx"),
            models.Index(fields=["due_on"], name="subinvoice_due_on_idx"),
        ]

    def __str__(self):
        return self.invoice_number
