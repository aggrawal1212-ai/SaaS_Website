"""Read-only hierarchy and feature-access audit helpers.

This module formalises the intended SaaS hierarchy:
platform superuser -> institution master admin -> scoped sub-admins.  It is
used by local checks and API payloads only; it never provisions tenant content
or changes access from a read/report path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.tenants.models import TenantOnboardingProfile

from .access_profiles import (
    FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES,
    LOCAL_INFORMATIONAL_ONLY_FEATURE_CODES,
    LOCAL_PLATFORM_ENABLEABLE_OPTIONAL_MODULE_CODES,
    institution_hierarchy_payload,
    module_codes_for_website_features,
    normalize_onboarding_feature_codes,
    profile_for_institution_type,
)
from .models import TenantModule
from .services import tenant_module_summary


@dataclass(frozen=True)
class FeatureSurface:
    key: str
    label: str
    selected_feature_code: str | None
    backend_module_code: str | None
    admin_routes: tuple[str, ...]
    public_routes: tuple[str, ...]
    note: str


FEATURE_SURFACES: tuple[FeatureSurface, ...] = (
    FeatureSurface(
        key="core_public_website",
        label="Core public website builder",
        selected_feature_code=None,
        backend_module_code="WEBSITE_BUILDER",
        admin_routes=("/dashboard/website", "/dashboard/website/setup", "/dashboard/website/pages"),
        public_routes=("/{tenantSlug}", "/{tenantSlug}/pages", "/{tenantSlug}/notices", "/{tenantSlug}/documents", "/{tenantSlug}/gallery", "/{tenantSlug}/contact"),
        note="Always available to active institution admins through core website-builder modules.",
    ),
    FeatureSurface(
        key="admissions_information",
        label="Admissions information page",
        selected_feature_code="ADMISSIONS",
        backend_module_code=None,
        admin_routes=("/dashboard/website/setup", "/dashboard/website/pages", "/dashboard/public-content", "/dashboard/documents"),
        public_routes=("/{tenantSlug}/admissions",),
        note="Informational only: external link, dates, notices, brochure/document links and contact details. It does not enable the admission application workflow.",
    ),
    FeatureSurface(
        key="accreditation_disclosures",
        label="Accreditation and disclosure support",
        selected_feature_code="ACCREDITATION",
        backend_module_code="ACCREDITATION",
        admin_routes=("/dashboard/disclosures", "/dashboard/website/review"),
        public_routes=("/{tenantSlug}/disclosures",),
        note="Public disclosure, IQAC/accreditation content and evidence-document presentation.",
    ),
    FeatureSurface(
        key="communication_gateway",
        label="Communication gateway hooks",
        selected_feature_code="COMMUNICATION_GATEWAY",
        backend_module_code="COMMUNICATION_GATEWAY",
        admin_routes=("/dashboard/public-content", "/dashboard/notifications"),
        public_routes=("/{tenantSlug}/notices",),
        note="Website notice/notification-facing communication hooks only in this local phase.",
    ),
)

# Optional workflow modules that must stay off for the website-builder pilot.
WORKFLOW_MODULES_BLOCKED_IN_LOCAL_WEBSITE_PHASE = {
    "ADMISSIONS",
    "PAYMENTS",
    "EXAM_MANAGEMENT",
    "STUDENT_ERP",
    "FACULTY_ERP",
    "ATTENDANCE",
    "LMS",
    "HOSTEL",
    "LIBRARY",
    "PLACEMENT",
    "ALUMNI_PORTAL",
    "GRIEVANCE",
    "INVENTORY_ASSETS",
}


def selected_feature_codes_for_tenant(tenant) -> list[str]:
    profile = TenantOnboardingProfile.objects.filter(tenant=tenant).first()
    if profile and profile.selected_feature_codes:
        return normalize_onboarding_feature_codes(list(profile.selected_feature_codes), tenant.institution_type)
    return normalize_onboarding_feature_codes(None, tenant.institution_type)


def enabled_module_codes_for_tenant(tenant) -> set[str]:
    return set(
        TenantModule.objects.filter(tenant=tenant, is_enabled=True, module__is_active=True)
        .select_related("module")
        .values_list("module__code", flat=True)
    )


def hierarchy_feature_access_payload(tenant, *, user=None) -> dict[str, Any]:
    selected_features = selected_feature_codes_for_tenant(tenant)
    enabled_modules = enabled_module_codes_for_tenant(tenant)
    profile = profile_for_institution_type(tenant.institution_type)
    expected_backend_modules = set(module_codes_for_website_features(selected_features))
    surfaces = []
    for surface in FEATURE_SURFACES:
        if surface.selected_feature_code is None:
            enabled = True
            reason = "core"
        elif surface.selected_feature_code in selected_features:
            if surface.backend_module_code:
                enabled = surface.backend_module_code in enabled_modules
                reason = "selected and backend module enabled" if enabled else "selected but backend module is not enabled"
            else:
                enabled = True
                reason = "selected informational website feature"
        else:
            enabled = False
            reason = "not selected by platform superuser"
        surfaces.append({
            "key": surface.key,
            "label": surface.label,
            "enabled": enabled,
            "reason": reason,
            "selected_feature_code": surface.selected_feature_code,
            "backend_module_code": surface.backend_module_code,
            "admin_routes": list(surface.admin_routes),
            "public_routes": list(surface.public_routes),
            "note": surface.note,
        })

    workflow_modules_enabled = sorted(enabled_modules.intersection(WORKFLOW_MODULES_BLOCKED_IN_LOCAL_WEBSITE_PHASE))
    unexpected_enabled_optional = sorted(
        code for code in enabled_modules
        if code in FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES or code in {"PAYMENTS", "EXAM_MANAGEMENT", "STUDENT_ERP", "FACULTY_ERP", "ATTENDANCE", "LMS", "HOSTEL", "LIBRARY", "PLACEMENT", "ALUMNI_PORTAL", "GRIEVANCE", "INVENTORY_ASSETS"}
    )
    backend_mismatch = sorted(expected_backend_modules - enabled_modules)

    blockers = []
    warnings = []
    if workflow_modules_enabled:
        blockers.append(f"Workflow/ERP modules are enabled during website-builder pilot: {', '.join(workflow_modules_enabled)}")
    if unexpected_enabled_optional:
        blockers.append(f"Future/not-enabled optional modules are enabled: {', '.join(unexpected_enabled_optional)}")
    if backend_mismatch:
        warnings.append(f"Selected features are missing backend module support: {', '.join(backend_mismatch)}")

    return {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name, "institution_type": tenant.institution_type},
        "institution_profile": {
            "category": profile.category,
            "category_label": profile.category_label,
            "subtype": profile.subtype,
            "subtype_label": profile.subtype_label,
            "label": profile.label,
            "description": profile.description,
            "default_optional_features": list(profile.default_optional_features),
            "allowed_optional_features": list(profile.allowed_optional_features),
            "recommended_demo_template": profile.recommended_demo_template,
            "legacy_alias_of": profile.legacy_alias_of,
        },
        "selected_feature_codes": selected_features,
        "enabled_module_codes": sorted(enabled_modules),
        "expected_backend_module_codes": sorted(expected_backend_modules),
        "informational_only_features": sorted(LOCAL_INFORMATIONAL_ONLY_FEATURE_CODES),
        "platform_enableable_optional_modules": sorted(LOCAL_PLATFORM_ENABLEABLE_OPTIONAL_MODULE_CODES),
        "workflow_modules_blocked_in_local_phase": sorted(WORKFLOW_MODULES_BLOCKED_IN_LOCAL_WEBSITE_PHASE),
        "surfaces": surfaces,
        "module_summary": tenant_module_summary(tenant),
        "blockers": blockers,
        "warnings": warnings,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "hierarchy_catalog": institution_hierarchy_payload(),
        "hierarchy": [
            "Platform superuser selects category and subtype: Research Institute; University/Central/State/Affiliating/Non-affiliating; College/Government/Autonomous/Private; or Deemed University.",
            "Platform superuser selects only the website-builder features associated with that subtype and assigns the unique institution access code.",
            "Platform superuser may later edit institution subtype, allowed features and access-code policy for any created institution.",
            "Institution master admin logs in with tenant credentials and access code, sees only tenant website-builder surfaces enabled by the platform superuser.",
            "Institution master admin creates scoped sub-admins only within platform-enabled feature surfaces.",
        ],
    }


def render_hierarchy_access_markdown(payload: dict[str, Any]) -> str:
    tenant = payload["tenant"]
    lines = [
        "# Institution Hierarchy Feature Access Report",
        "",
        f"Tenant: **{tenant['name']}** (`{tenant['slug']}`)",
        f"Institution type: `{tenant['institution_type']}`",
        f"Category/subtype: `{payload['institution_profile']['category']}` / `{payload['institution_profile']['subtype']}`",
        f"Status: **{payload['status']}**",
        "",
        f"Selected website-builder features: {', '.join(payload['selected_feature_codes']) or 'none'}",
        f"Enabled backend modules: {', '.join(payload['enabled_module_codes']) or 'none'}",
        "",
        "## Feature surfaces",
    ]
    for surface in payload["surfaces"]:
        marker = "yes" if surface["enabled"] else "no"
        lines.append(f"- {surface['label']} — enabled: {marker} — {surface['reason']}")
    lines.extend(["", "## Blockers"])
    lines.extend([f"- {item}" for item in payload["blockers"]] or ["- None"])
    lines.extend(["", "## Warnings"])
    lines.extend([f"- {item}" for item in payload["warnings"]] or ["- None"])
    return "\n".join(lines) + "\n"
