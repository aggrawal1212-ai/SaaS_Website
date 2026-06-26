from django.utils import timezone

from .access_profiles import LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES, module_codes_for_website_features, normalize_onboarding_feature_codes


def ensure_tenant_modules(tenant):
    """Ensure every active module has a tenant assignment row.

    Core modules are always enabled. Optional modules default to disabled.
    This keeps newly-created tenants and older local databases consistent with
    the global module catalog without requiring manual seed repair.
    """
    from .models import Module, TenantModule

    if tenant is None:
        return

    for module in Module.objects.filter(is_active=True):
        TenantModule.objects.get_or_create(
            tenant=tenant,
            module=module,
            defaults={
                "is_enabled": bool(module.is_core),
                "enabled_at": timezone.now() if module.is_core else None,
            },
        )


def is_module_enabled(tenant, code):
    """Core modules are always on; optional modules require a tenant flag."""
    from .models import Module, TenantModule

    module = Module.objects.filter(code=code, is_active=True).first()
    if module is None:
        return False
    if module.is_core:
        return True
    tenant_module = TenantModule.objects.filter(tenant=tenant, module=module).first()
    return bool(tenant_module and tenant_module.is_enabled)


def tenant_module_summary(tenant):
    """Return counts and category buckets for tenant module administration.

    This function is read-only. Call ensure_tenant_modules from explicit setup,
    seed or write flows before using this summary if backfill is required.
    """
    from .models import TenantModule

    rows = (
        TenantModule.objects.for_tenant(tenant)
        .select_related("module")
        .filter(module__is_active=True)
        .order_by("module__category", "module__code")
    )
    summary = {
        "total": 0,
        "core_total": 0,
        "optional_total": 0,
        "enabled_total": 0,
        "disabled_optional_total": 0,
        "categories": {},
        "enabled_optional_codes": [],
        "disabled_optional_codes": [],
        "core_codes": [],
    }
    for tenant_module in rows:
        module = tenant_module.module
        category = module.category or "other"
        summary["total"] += 1
        category_bucket = summary["categories"].setdefault(
            category,
            {"total": 0, "core_total": 0, "optional_total": 0, "enabled_total": 0},
        )
        category_bucket["total"] += 1
        if tenant_module.is_enabled:
            summary["enabled_total"] += 1
            category_bucket["enabled_total"] += 1
        if module.is_core:
            summary["core_total"] += 1
            category_bucket["core_total"] += 1
            summary["core_codes"].append(module.code)
        else:
            summary["optional_total"] += 1
            category_bucket["optional_total"] += 1
            if tenant_module.is_enabled:
                summary["enabled_optional_codes"].append(module.code)
            else:
                summary["disabled_optional_total"] += 1
                summary["disabled_optional_codes"].append(module.code)
    return summary


def apply_onboarding_feature_access(tenant, feature_codes, *, institution_type=None, actor=None):
    """Apply the platform-selected optional feature access for a tenant.

    Core modules remain enabled. Optional modules not selected for the current
    local website-builder scope remain disabled. This keeps ERP/LMS/payment
    modules from being accidentally exposed during institution onboarding.
    """
    from .models import Module, TenantModule

    if tenant is None:
        return []
    ensure_tenant_modules(tenant)
    selected_feature_codes = set(normalize_onboarding_feature_codes(feature_codes, institution_type or getattr(tenant, "institution_type", "other")))
    selected_module_codes = set(module_codes_for_website_features(selected_feature_codes))
    applied = []
    for tenant_module in TenantModule.objects.filter(tenant=tenant).select_related("module"):
        module = tenant_module.module
        if module.is_core:
            if not tenant_module.is_enabled:
                tenant_module.is_enabled = True
                tenant_module.enabled_at = timezone.now()
                tenant_module.enabled_by = actor
                tenant_module.save(update_fields=["is_enabled", "enabled_at", "enabled_by", "updated_at"])
            # Return only optional backend modules explicitly enabled by the
            # selected website-builder features. Core modules are foundation
            # access, not platform-selected features.
            continue
        should_enable = module.code in selected_module_codes and module.code in LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES
        if tenant_module.is_enabled != should_enable:
            tenant_module.is_enabled = should_enable
            tenant_module.enabled_at = timezone.now() if should_enable else None
            tenant_module.enabled_by = actor if should_enable else None
            tenant_module.save(update_fields=["is_enabled", "enabled_at", "enabled_by", "updated_at"])
        if should_enable:
            applied.append(module.code)
    return sorted(applied)
