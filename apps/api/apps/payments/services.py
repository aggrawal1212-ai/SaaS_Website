"""Payment service: the only entry point source modules may use."""
from django.conf import settings
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import record
from apps.modules.services import is_module_enabled

from .adapters import get_adapter
from .models import (
    PaymentAttempt,
    PaymentOrder,
    PaymentWebhookEvent,
    PlanLimitOverride,
    Receipt,
    SubscriptionInvoice,
    SubscriptionPlan,
    TenantPaymentSettings,
    TenantSubscription,
)
from .subscription_catalog import DEFAULT_SUBSCRIPTION_PLANS, PLAN_LIMIT_DEFINITIONS


def _gateway_settings(tenant, gateway_code=None):
    queryset = TenantPaymentSettings.objects.for_tenant(tenant).filter(is_enabled=True)
    if gateway_code:
        queryset = queryset.filter(gateway_code=gateway_code)
    settings_obj = queryset.first()
    if settings_obj is None:
        raise ValidationError("No enabled payment gateway is configured for this institution.")
    return settings_obj


def create_payment_order(tenant, *, source_module, source_object_id, amount_paise, user, gateway_code=None):
    if not is_module_enabled(tenant, "PAYMENTS"):
        raise ValidationError("The Payments module is not enabled for this institution.")
    if amount_paise <= 0:
        raise ValidationError("Amount must be positive.")

    settings_obj = _gateway_settings(tenant, gateway_code)
    order = PaymentOrder.objects.create(
        tenant=tenant,
        source_module=source_module,
        source_object_id=source_object_id,
        amount_paise=amount_paise,
        gateway_code=settings_obj.gateway_code,
        created_by=user,
    )
    adapter = get_adapter(settings_obj.gateway_code)
    checkout = adapter.create_order(order, settings_obj.config)
    PaymentAttempt.objects.create(
        tenant=tenant,
        order=order,
        gateway_code=settings_obj.gateway_code,
        gateway_order_id=checkout.get("gateway_order_id", ""),
        raw_response=checkout,
    )
    order.status = PaymentOrder.Status.PENDING
    order.save(update_fields=["status", "updated_at"])
    record("payment.order_created", tenant=tenant, actor=user, obj=order)
    return order, checkout


def handle_webhook(gateway_code, payload, headers):
    """Verify signature, persist the event, and apply side effects."""
    attempt = (
        PaymentAttempt.objects.select_related("order__tenant")
        .filter(gateway_code=gateway_code, gateway_order_id=payload.get("gateway_order_id", ""))
        .first()
    )
    tenant = attempt.order.tenant if attempt else None

    signature_valid = False
    if tenant is not None:
        settings_obj = TenantPaymentSettings.objects.for_tenant(tenant).filter(
            gateway_code=gateway_code
        ).first()
        if settings_obj is not None:
            signature_valid = get_adapter(gateway_code).verify_webhook(payload, headers, settings_obj.config)

    event = PaymentWebhookEvent.objects.create(
        tenant=tenant,
        gateway_code=gateway_code,
        event_type=payload.get("event_type", ""),
        gateway_event_id=payload.get("event_id", ""),
        payload=payload,
        signature_valid=signature_valid,
    )
    if not signature_valid or attempt is None:
        return event

    _apply_webhook_status(attempt, payload)
    event.processed = True
    event.processed_at = timezone.now()
    event.save(update_fields=["processed", "processed_at", "updated_at"])
    return event


def simulate_mock_payment(order, *, actor=None, status="paid"):
    """Local-testing helper. It does not contact a real gateway.

    The endpoint using this service is gated by tenant permissions, the Payments
    module, and gateway_code='mock'. It is intentionally unsuitable for
    production settlement/reconciliation.
    """
    if order.gateway_code != "mock":
        raise ValidationError("Only mock gateway orders can be simulated locally.")
    attempt = order.attempts.order_by("-created_at").first()
    if attempt is None:
        raise ValidationError("Payment order has no gateway attempt to simulate.")
    payload = {
        "gateway_order_id": attempt.gateway_order_id,
        "gateway_payment_id": f"mock_payment_{order.id.hex[:12]}",
        "status": status,
        "event_id": f"local_evt_{order.id.hex[:12]}",
    }
    _apply_webhook_status(attempt, payload)
    record("payment.mock_simulated", tenant=order.tenant, actor=actor, obj=order, after={"status": status})
    return order


def _apply_webhook_status(attempt, payload):
    order = attempt.order
    tenant = order.tenant
    if payload.get("status") == "paid" and order.status != PaymentOrder.Status.PAID:
        attempt.status = PaymentAttempt.Status.SUCCESS
        attempt.gateway_payment_id = payload.get("gateway_payment_id", "")
        attempt.save(update_fields=["status", "gateway_payment_id", "updated_at"])
        order.status = PaymentOrder.Status.PAID
        order.save(update_fields=["status", "updated_at"])
        Receipt.objects.get_or_create(
            order=order,
            defaults={"tenant": tenant, "receipt_number": f"RCPT-{order.id.hex[:10].upper()}"},
        )
        _apply_paid_side_effects(order)
        record("payment.order_paid", tenant=tenant, obj=order)
    elif payload.get("status") == "failed":
        attempt.status = PaymentAttempt.Status.FAILED
        attempt.save(update_fields=["status", "updated_at"])
        order.status = PaymentOrder.Status.FAILED
        order.save(update_fields=["status", "updated_at"])


def _apply_paid_side_effects(order):
    if order.source_module == "admissions":
        from apps.admissions.models import Application

        Application.objects.filter(pk=order.source_object_id, tenant=order.tenant).update(
            status=Application.Status.FEE_PAID
        )



CURRENT_SUBSCRIPTION_STATUSES = {
    TenantSubscription.Status.TRIALING,
    TenantSubscription.Status.ACTIVE,
    TenantSubscription.Status.GRACE,
}


def seed_subscription_plans():
    """Idempotently seed the default manual SaaS subscription catalog."""
    plans = []
    for item in DEFAULT_SUBSCRIPTION_PLANS:
        plan, _ = SubscriptionPlan.objects.update_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "description": item.get("description", ""),
                "status": SubscriptionPlan.Status.ACTIVE,
                "tier_order": item.get("tier_order", 0),
                "currency": item.get("currency", "INR"),
                "monthly_price_paise": item.get("monthly_price_paise", 0),
                "annual_price_paise": item.get("annual_price_paise", 0),
                "trial_days": item.get("trial_days", 0),
                "support_level": item.get("support_level", SubscriptionPlan.SupportLevel.STANDARD),
                "is_public": item.get("is_public", True),
                "features": item.get("features", {}),
                "limits": item.get("limits", {}),
            },
        )
        plans.append(plan)
    return plans


def active_subscription_for_tenant(tenant):
    """Return the current subscription if one exists; never writes data."""
    return (
        TenantSubscription.objects.for_tenant(tenant)
        .select_related("plan")
        .filter(status__in=CURRENT_SUBSCRIPTION_STATUSES)
        .order_by("-created_at")
        .first()
    )


def latest_subscription_for_tenant(tenant):
    return TenantSubscription.objects.for_tenant(tenant).select_related("plan").order_by("-created_at").first()


def plan_feature_enabled(tenant, feature_key):
    subscription = active_subscription_for_tenant(tenant)
    if subscription is None:
        return False
    return bool((subscription.plan.features or {}).get(feature_key))


def effective_limit_value(tenant, limit_key):
    """Return a numeric limit, None for unlimited, or 0 when no plan is assigned."""
    now = timezone.now()
    override = (
        PlanLimitOverride.objects.for_tenant(tenant)
        .filter(limit_key=limit_key)
        .filter(expires_at__isnull=True)
        .first()
    )
    if override is None:
        override = (
            PlanLimitOverride.objects.for_tenant(tenant)
            .filter(limit_key=limit_key, expires_at__gt=now)
            .order_by("-expires_at")
            .first()
        )
    if override is not None:
        return override.value
    subscription = active_subscription_for_tenant(tenant)
    if subscription is None:
        return 0
    return (subscription.plan.limits or {}).get(limit_key, 0)


def tenant_usage_snapshot(tenant):
    """Collect plan-meter usage without side effects."""
    from apps.accounts.models import TenantUserMembership
    from apps.documents.models import FileAsset
    from apps.modules.models import TenantModule
    from apps.public_site.models import PublicPage
    from apps.tenants.models import TenantDomain

    file_totals = FileAsset.objects.filter(tenant=tenant, physical_deleted_at__isnull=True).aggregate(
        total_bytes=Sum("size_bytes"), total_files=Count("id")
    )
    active_memberships = TenantUserMembership.objects.filter(
        tenant=tenant, status=TenantUserMembership.Status.ACTIVE
    )
    return {
        "public_pages": PublicPage.objects.filter(tenant=tenant).count(),
        "public_documents": FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC, physical_deleted_at__isnull=True).count(),
        "storage_bytes": file_totals["total_bytes"] or 0,
        "file_assets": file_totals["total_files"] or 0,
        "admin_users": active_memberships.filter(membership_roles__role__code="TENANT_ADMIN").distinct().count(),
        "sub_admin_users": active_memberships.exclude(membership_roles__role__code="TENANT_ADMIN").distinct().count(),
        "custom_domains": TenantDomain.objects.filter(tenant=tenant, domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN).count(),
        "enabled_modules": TenantModule.objects.filter(tenant=tenant, is_enabled=True).count(),
    }


def tenant_limit_report(tenant):
    usage = tenant_usage_snapshot(tenant)
    rows = []
    blocked = []
    warnings = []
    for definition in PLAN_LIMIT_DEFINITIONS:
        key = definition["key"]
        used = int(usage.get(key, 0) or 0)
        limit_value = effective_limit_value(tenant, key)
        unlimited = limit_value is None
        percent = None if unlimited or not limit_value else round((used / max(int(limit_value), 1)) * 100, 2)
        status = "ok"
        if not unlimited and used > int(limit_value):
            status = "over_limit"
            blocked.append(f"{definition['label']} is above the current plan limit.")
        elif percent is not None and percent >= 80:
            status = "near_limit"
            warnings.append(f"{definition['label']} is using {percent}% of the current plan limit.")
        rows.append({
            **definition,
            "used": used,
            "limit": limit_value,
            "unlimited": unlimited,
            "usage_percent": percent,
            "status": status,
        })
    return {"usage": usage, "limits": rows, "blocked": blocked, "warnings": warnings}


def tenant_billing_overview(tenant):
    subscription = active_subscription_for_tenant(tenant)
    latest_subscription = latest_subscription_for_tenant(tenant)
    limit_report = tenant_limit_report(tenant)
    invoices = SubscriptionInvoice.objects.for_tenant(tenant).select_related("subscription", "subscription__plan").order_by("-issued_on", "-created_at")[:10]
    overdue_count = SubscriptionInvoice.objects.for_tenant(tenant).filter(status=SubscriptionInvoice.Status.OVERDUE).count()
    issued_unpaid_count = SubscriptionInvoice.objects.for_tenant(tenant).filter(status=SubscriptionInvoice.Status.ISSUED).count()
    status = "active" if subscription else "not_configured"
    warnings = list(limit_report["warnings"])
    blockers = list(limit_report["blocked"])
    if subscription is None:
        warnings.append("No active subscription is assigned to this institution.")
    elif subscription.status == TenantSubscription.Status.GRACE:
        warnings.append("Subscription is in grace period.")
    if overdue_count:
        warnings.append(f"{overdue_count} subscription invoice(s) are overdue.")
    if blockers:
        status = "over_limit"
    elif warnings:
        status = "warning"
    return {
        "tenant": _tenant_identity(tenant),
        "status": status,
        "subscription": _subscription_payload(subscription),
        "latest_subscription": _subscription_payload(latest_subscription),
        "plan": _plan_payload(subscription.plan) if subscription else None,
        "limits": limit_report,
        "invoices": [_invoice_payload(invoice) for invoice in invoices],
        "invoice_summary": {
            "total": SubscriptionInvoice.objects.for_tenant(tenant).count(),
            "overdue": overdue_count,
            "issued_unpaid": issued_unpaid_count,
            "paid": SubscriptionInvoice.objects.for_tenant(tenant).filter(status=SubscriptionInvoice.Status.PAID).count(),
        },
        "blockers": blockers,
        "warnings": warnings,
        "generated_at": timezone.now().isoformat(),
    }


def platform_billing_overview(*, limit=100):
    from apps.tenants.models import Tenant

    rows = []
    summary = {"tenant_count": 0, "active": 0, "warning": 0, "over_limit": 0, "not_configured": 0, "overdue_invoices": 0}
    for tenant in Tenant.objects.order_by("name")[:limit]:
        payload = tenant_billing_overview(tenant)
        rows.append(payload)
        summary["tenant_count"] += 1
        summary[payload["status"]] = summary.get(payload["status"], 0) + 1
        summary["overdue_invoices"] += payload["invoice_summary"]["overdue"]
    return {"summary": summary, "tenants": rows, "generated_at": timezone.now().isoformat()}


def assign_tenant_subscription(*, tenant, actor, data):
    plan_code = str(data.get("plan_code") or "").strip()
    if not plan_code:
        raise ValueError("plan_code is required.")
    plan = SubscriptionPlan.objects.filter(code=plan_code, status=SubscriptionPlan.Status.ACTIVE).first()
    if plan is None:
        raise ValueError("Active subscription plan was not found.")
    status = data.get("status") or TenantSubscription.Status.ACTIVE
    if status not in TenantSubscription.Status.values:
        raise ValueError("Invalid subscription status.")
    billing_cycle = data.get("billing_cycle") or TenantSubscription.BillingCycle.MANUAL
    if billing_cycle not in TenantSubscription.BillingCycle.values:
        raise ValueError("Invalid billing cycle.")
    subscription = TenantSubscription.objects.create(
        tenant=tenant,
        plan=plan,
        status=status,
        billing_cycle=billing_cycle,
        starts_at=_parse_datetime(data.get("starts_at")) or timezone.now(),
        current_period_start=_parse_datetime(data.get("current_period_start")) or timezone.now(),
        current_period_end=_parse_datetime(data.get("current_period_end")),
        trial_ends_at=_parse_datetime(data.get("trial_ends_at")),
        grace_ends_at=_parse_datetime(data.get("grace_ends_at")),
        suspension_reason=str(data.get("suspension_reason") or ""),
        manual_billing_notes=str(data.get("manual_billing_notes") or ""),
        metadata=data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
        updated_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record("billing.subscription.assigned", tenant=tenant, actor=actor, obj=subscription, after={"plan_code": plan.code, "status": status})
    return subscription


def create_or_update_subscription_plan(*, actor, data):
    code = str(data.get("code") or "").strip().lower()
    if not code:
        raise ValueError("code is required.")
    limits = data.get("limits") if isinstance(data.get("limits"), dict) else {}
    features = data.get("features") if isinstance(data.get("features"), dict) else {}
    status = data.get("status") or SubscriptionPlan.Status.ACTIVE
    if status not in SubscriptionPlan.Status.values:
        raise ValueError("Invalid plan status.")
    plan, created = SubscriptionPlan.objects.update_or_create(
        code=code,
        defaults={
            "name": str(data.get("name") or code.title()),
            "description": str(data.get("description") or ""),
            "status": status,
            "tier_order": int(data.get("tier_order") or 0),
            "currency": str(data.get("currency") or "INR"),
            "monthly_price_paise": int(data.get("monthly_price_paise") or 0),
            "annual_price_paise": int(data.get("annual_price_paise") or 0),
            "trial_days": int(data.get("trial_days") or 0),
            "support_level": data.get("support_level") or SubscriptionPlan.SupportLevel.STANDARD,
            "is_public": _parse_bool(data.get("is_public", True)),
            "features": features,
            "limits": limits,
            "metadata": data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
        },
    )
    record("billing.plan.created" if created else "billing.plan.updated", actor=actor, obj=plan, after={"code": plan.code})
    return plan


def create_subscription_invoice(*, tenant, actor, data):
    invoice_number = str(data.get("invoice_number") or "").strip()
    if not invoice_number:
        invoice_number = f"SUB-{tenant.slug.upper()}-{timezone.now().strftime('%Y%m%d%H%M%S')}"
    subscription = active_subscription_for_tenant(tenant)
    status = data.get("status") or SubscriptionInvoice.Status.ISSUED
    if status not in SubscriptionInvoice.Status.values:
        raise ValueError("Invalid invoice status.")
    invoice = SubscriptionInvoice.objects.create(
        tenant=tenant,
        subscription=subscription,
        invoice_number=invoice_number,
        status=status,
        amount_paise=int(data.get("amount_paise") or 0),
        currency=str(data.get("currency") or (subscription.plan.currency if subscription else "INR")),
        issued_on=_parse_date(data.get("issued_on")) or timezone.localdate(),
        due_on=_parse_date(data.get("due_on")),
        paid_at=_parse_datetime(data.get("paid_at")),
        notes=str(data.get("notes") or ""),
        metadata=data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
        updated_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record("billing.invoice.created", tenant=tenant, actor=actor, obj=invoice, after={"invoice_number": invoice.invoice_number, "status": status})
    return invoice


def upsert_plan_limit_override(*, tenant, actor, data):
    limit_key = str(data.get("limit_key") or "").strip()
    if limit_key not in {item["key"] for item in PLAN_LIMIT_DEFINITIONS}:
        raise ValueError("Unknown limit_key.")
    raw_value = data.get("value")
    value = None if raw_value in (None, "", "unlimited") else int(raw_value)
    override, _ = PlanLimitOverride.objects.update_or_create(
        tenant=tenant,
        limit_key=limit_key,
        defaults={
            "value": value,
            "reason": str(data.get("reason") or ""),
            "expires_at": _parse_datetime(data.get("expires_at")),
            "metadata": data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
            "updated_by": actor if getattr(actor, "is_authenticated", False) else None,
        },
    )
    record("billing.limit_override.upserted", tenant=tenant, actor=actor, obj=override, after={"limit_key": limit_key, "value": value})
    return override


def check_plan_limit(tenant, limit_key, *, additional_usage=1):
    """Reusable soft-enforcement helper for future write paths.

    Returns a structured decision. P10 Part 1 does not wire this into content
    creation yet, so existing local development flows remain unchanged.
    """
    usage = tenant_usage_snapshot(tenant).get(limit_key, 0)
    limit_value = effective_limit_value(tenant, limit_key)
    if limit_value is None:
        return {"allowed": True, "soft_block": False, "used": usage, "limit": None, "remaining": None}
    projected = int(usage or 0) + int(additional_usage or 0)
    remaining = int(limit_value) - int(usage or 0)
    return {
        "allowed": projected <= int(limit_value),
        "soft_block": projected > int(limit_value),
        "used": usage,
        "limit": int(limit_value),
        "remaining": remaining,
        "projected": projected,
    }


def _tenant_identity(tenant):
    return {
        "id": str(tenant.id),
        "slug": tenant.slug,
        "name": tenant.name,
        "status": tenant.status,
        "institution_type": tenant.institution_type,
    }


def _plan_payload(plan):
    if plan is None:
        return None
    return {
        "id": str(plan.id),
        "code": plan.code,
        "name": plan.name,
        "description": plan.description,
        "status": plan.status,
        "tier_order": plan.tier_order,
        "currency": plan.currency,
        "monthly_price_paise": plan.monthly_price_paise,
        "annual_price_paise": plan.annual_price_paise,
        "support_level": plan.support_level,
        "is_public": plan.is_public,
        "features": plan.features or {},
        "limits": plan.limits or {},
    }


def _subscription_payload(subscription):
    if subscription is None:
        return None
    return {
        "id": str(subscription.id),
        "plan": _plan_payload(subscription.plan),
        "status": subscription.status,
        "billing_cycle": subscription.billing_cycle,
        "starts_at": subscription.starts_at.isoformat() if subscription.starts_at else None,
        "current_period_start": subscription.current_period_start.isoformat() if subscription.current_period_start else None,
        "current_period_end": subscription.current_period_end.isoformat() if subscription.current_period_end else None,
        "trial_ends_at": subscription.trial_ends_at.isoformat() if subscription.trial_ends_at else None,
        "grace_ends_at": subscription.grace_ends_at.isoformat() if subscription.grace_ends_at else None,
        "cancelled_at": subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
        "suspension_reason": subscription.suspension_reason,
        "manual_billing_notes": subscription.manual_billing_notes,
        "created_at": subscription.created_at.isoformat() if subscription.created_at else None,
        "updated_at": subscription.updated_at.isoformat() if subscription.updated_at else None,
    }


def _invoice_payload(invoice):
    return {
        "id": str(invoice.id),
        "invoice_number": invoice.invoice_number,
        "status": invoice.status,
        "amount_paise": invoice.amount_paise,
        "currency": invoice.currency,
        "issued_on": invoice.issued_on.isoformat() if invoice.issued_on else None,
        "due_on": invoice.due_on.isoformat() if invoice.due_on else None,
        "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else None,
        "notes": invoice.notes,
        "created_at": invoice.created_at.isoformat() if invoice.created_at else None,
    }


def _parse_datetime(value):
    if not value:
        return None
    if hasattr(value, "isoformat"):
        return value
    from django.utils.dateparse import parse_datetime

    parsed = parse_datetime(str(value))
    if parsed and timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _parse_date(value):
    if not value:
        return None
    if hasattr(value, "isoformat"):
        return value
    from django.utils.dateparse import parse_date

    return parse_date(str(value))


def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)
