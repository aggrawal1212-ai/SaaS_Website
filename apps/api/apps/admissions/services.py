from django.db.models import Count, Sum

from apps.modules.services import is_module_enabled
from apps.payments.models import PaymentOrder, TenantPaymentSettings

from .models import AdmissionProgramOffering, AdmissionSession, Application, ApplicationForm, FeeHead


def admissions_readiness_summary(tenant):
    sessions = AdmissionSession.objects.for_tenant(tenant)
    applications = Application.objects.for_tenant(tenant)
    forms = ApplicationForm.objects.for_tenant(tenant)
    offerings = AdmissionProgramOffering.objects.for_tenant(tenant)
    fee_heads = FeeHead.objects.for_tenant(tenant)
    payment_orders = PaymentOrder.objects.for_tenant(tenant).filter(source_module="admissions")

    missing = []
    if not is_module_enabled(tenant, "ADMISSIONS"):
        missing.append("Enable the Admissions module from Module Configuration.")
    if not sessions.exists():
        missing.append("Create at least one admission session.")
    if not offerings.exists():
        missing.append("Create program offerings for the admission session.")
    if not forms.exists():
        missing.append("Create an application form and fields.")
    if not fee_heads.filter(is_active=True).exists():
        missing.append("Create an active application fee head, even if fee collection is not live yet.")
    if is_module_enabled(tenant, "PAYMENTS") and not TenantPaymentSettings.objects.for_tenant(tenant).filter(is_enabled=True).exists():
        missing.append("Configure an enabled payment gateway. Use mock for local testing.")

    session_status_counts = dict(
        sessions.values_list("status").annotate(count=Count("id"))
    )
    application_status_counts = dict(
        applications.values_list("status").annotate(count=Count("id"))
    )

    return {
        "modules": {
            "admissions_enabled": is_module_enabled(tenant, "ADMISSIONS"),
            "payments_enabled": is_module_enabled(tenant, "PAYMENTS"),
        },
        "counts": {
            "sessions": sessions.count(),
            "open_sessions": sessions.filter(status=AdmissionSession.Status.OPEN).count(),
            "offerings": offerings.count(),
            "forms": forms.count(),
            "active_forms": forms.filter(status=ApplicationForm.Status.ACTIVE).count(),
            "fee_heads": fee_heads.count(),
            "active_fee_heads": fee_heads.filter(is_active=True).count(),
            "applications": applications.count(),
            "payment_orders": payment_orders.count(),
            "paid_orders": payment_orders.filter(status=PaymentOrder.Status.PAID).count(),
        },
        "session_status_counts": session_status_counts,
        "application_status_counts": application_status_counts,
        "fee_collection": {
            "total_expected_paise": payment_orders.aggregate(total=Sum("amount_paise"))["total"] or 0,
            "pending_orders": payment_orders.filter(status__in=[PaymentOrder.Status.CREATED, PaymentOrder.Status.PENDING]).count(),
            "paid_orders": payment_orders.filter(status=PaymentOrder.Status.PAID).count(),
            "failed_orders": payment_orders.filter(status=PaymentOrder.Status.FAILED).count(),
        },
        "readiness_percentage": 100 if not missing else max(0, 100 - len(missing) * 16),
        "missing_steps": missing,
    }
