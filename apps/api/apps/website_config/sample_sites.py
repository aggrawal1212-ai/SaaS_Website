"""Local institution-type sample website preparation helpers.

These helpers are explicit write-side utilities for local acceptance testing.
They create one deterministic public sample tenant per HEI institution type and
apply the corresponding L6 demo blueprint as ordinary editable website content.
They must not be called from GET/read endpoints.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

from django.db import transaction
from django.utils import timezone

from apps.disclosures.services import ensure_checklist
from apps.modules.access_profiles import profile_for_institution_type
from apps.modules.services import apply_onboarding_feature_access, ensure_tenant_modules
from apps.tenants.models import Tenant, TenantDomain, TenantOnboardingProfile, TenantSettings, TenantTheme

from .demo_blueprint_generator import DemoBlueprintApplyResult, apply_demo_blueprint_to_tenant
from .demo_blueprints import DEMO_WEBSITE_BLUEPRINTS, DemoWebsiteBlueprint, validate_demo_blueprint_catalog
from .services import ensure_website_config


@dataclass(frozen=True)
class InstitutionTypeSampleSite:
    institution_type: str
    blueprint_key: str
    slug: str
    label: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class PreparedSampleSite:
    institution_type: str
    blueprint_key: str
    slug: str
    name: str
    public_path: str
    dry_run: bool
    created_tenant: bool = False
    updated_tenant: bool = False
    blueprint_result: dict[str, object] | None = None
    enabled_features: list[str] | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "institution_type": self.institution_type,
            "blueprint_key": self.blueprint_key,
            "slug": self.slug,
            "name": self.name,
            "public_path": self.public_path,
            "dry_run": self.dry_run,
            "created_tenant": self.created_tenant,
            "updated_tenant": self.updated_tenant,
            "enabled_features": self.enabled_features or [],
            "blueprint_result": self.blueprint_result or {},
        }


INSTITUTION_TYPE_SAMPLE_SITES: tuple[InstitutionTypeSampleSite, ...] = (
    InstitutionTypeSampleSite("research_institute", "research_institute_complete_demo", "sample-research-institute", "Research institute sample"),
    InstitutionTypeSampleSite("central_university", "central_university_complete_demo", "sample-central-university", "Central university sample"),
    InstitutionTypeSampleSite("state_university", "state_university_complete_demo", "sample-state-university", "State university sample"),
    InstitutionTypeSampleSite("affiliating_university", "affiliating_university_complete_demo", "sample-affiliating-university", "Affiliating university sample"),
    InstitutionTypeSampleSite("non_affiliating_university", "non_affiliating_university_complete_demo", "sample-non-affiliating-university", "Non-affiliating university sample"),
    InstitutionTypeSampleSite("deemed_university", "deemed_university_complete_demo", "sample-deemed-university", "Deemed university sample"),
    InstitutionTypeSampleSite("government_college", "government_college_complete_demo", "sample-government-college", "Government college sample"),
    InstitutionTypeSampleSite("autonomous_college", "autonomous_college_complete_demo", "sample-autonomous-college", "Autonomous college sample"),
    InstitutionTypeSampleSite("private_college", "private_college_complete_demo", "sample-private-college", "Private college sample"),
)


def sample_site_slugs() -> list[str]:
    return [site.slug for site in INSTITUTION_TYPE_SAMPLE_SITES]


def sample_site_payload() -> list[dict[str, str]]:
    return [site.as_dict() for site in INSTITUTION_TYPE_SAMPLE_SITES]


def _selected_sites(only_types: Iterable[str] | None = None) -> tuple[InstitutionTypeSampleSite, ...]:
    allowed = {str(item).strip() for item in (only_types or []) if str(item).strip()}
    if not allowed:
        return INSTITUTION_TYPE_SAMPLE_SITES
    return tuple(site for site in INSTITUTION_TYPE_SAMPLE_SITES if site.institution_type in allowed or site.slug in allowed or site.blueprint_key in allowed)


def _blueprint_result_payload(result: DemoBlueprintApplyResult) -> dict[str, object]:
    return {
        "blueprint_key": result.blueprint_key,
        "tenant_slug": result.tenant_slug,
        "dry_run": result.dry_run,
        "force_update_existing": result.force_update_existing,
        "use_tenant_identity": result.use_tenant_identity,
        "public_preview_url": result.public_preview_url,
        "created": dict(result.created),
        "updated": dict(result.updated),
        "skipped": dict(result.skipped),
        "warnings": list(result.warnings),
    }


def _tenant_defaults(blueprint: DemoWebsiteBlueprint, sample: InstitutionTypeSampleSite) -> dict[str, object]:
    return {
        "name": blueprint.sample_institution_name,
        "short_name": blueprint.sample_short_name,
        "institution_type": sample.institution_type,
        "status": Tenant.Status.ACTIVE,
        "primary_email": f"contact@{sample.slug}.local",
        "primary_phone": "+91-7000000000",
        "address": f"{blueprint.sample_institution_name}, Demo Campus Road",
        "city": blueprint.city,
        "state": blueprint.state,
        "country": "India",
    }


@transaction.atomic
def prepare_institution_type_sample_sites(
    *,
    apply: bool = False,
    force_update_existing: bool = False,
    only_types: Iterable[str] | None = None,
) -> list[PreparedSampleSite]:
    """Create/apply local sample public websites for supported institution types.

    Dry-run mode is read-only.  Write mode is explicit through ``apply=True``.
    The generated content is public website-builder content only.
    """

    catalog_problems = validate_demo_blueprint_catalog()
    if catalog_problems:
        raise ValueError("Demo blueprint catalog is invalid: " + "; ".join(catalog_problems[:5]))

    results: list[PreparedSampleSite] = []
    for sample in _selected_sites(only_types):
        blueprint = DEMO_WEBSITE_BLUEPRINTS[sample.blueprint_key]
        defaults = _tenant_defaults(blueprint, sample)
        if not apply:
            results.append(
                PreparedSampleSite(
                    institution_type=sample.institution_type,
                    blueprint_key=sample.blueprint_key,
                    slug=sample.slug,
                    name=str(defaults["name"]),
                    public_path=f"/{sample.slug}",
                    dry_run=True,
                    blueprint_result=_blueprint_result_payload(
                        apply_demo_blueprint_to_tenant(
                            Tenant(slug=sample.slug, institution_type=sample.institution_type, **{k: v for k, v in defaults.items() if k not in {"institution_type"}}),
                            sample.blueprint_key,
                            dry_run=True,
                            use_tenant_identity=False,
                            force_update_existing=force_update_existing,
                        )
                    ),
                    enabled_features=list(profile_for_institution_type(sample.institution_type).default_optional_features),
                )
            )
            continue

        tenant, created = Tenant.objects.update_or_create(slug=sample.slug, defaults=defaults)
        TenantDomain.objects.update_or_create(
            domain=f"{sample.slug}.heiplatform.local",
            defaults={
                "tenant": tenant,
                "domain_type": TenantDomain.DomainType.SUBDOMAIN,
                "is_primary": True,
                "verification_status": TenantDomain.VerificationStatus.VERIFIED,
            },
        )
        TenantSettings.objects.update_or_create(
            tenant=tenant,
            defaults={
                "default_language": "en",
                "supported_languages": ["en", "hi"],
                "timezone": "Asia/Kolkata",
                "public_site_enabled": True,
                "search_enabled": True,
            },
        )
        TenantTheme.objects.get_or_create(tenant=tenant)
        TenantOnboardingProfile.objects.update_or_create(
            tenant=tenant,
            defaults={
                "onboarding_mode": TenantOnboardingProfile.OnboardingMode.DEMO,
                "lifecycle_status": TenantOnboardingProfile.LifecycleStatus.ACTIVATED,
                "requested_by_name": "Local Institution-Type Sample",
                "requested_by_email": f"sample-admin@{sample.slug}.local",
                "primary_admin_email": f"sample-admin@{sample.slug}.local",
                "wizard_preset_key": sample.blueprint_key,
                "design_preset_key": blueprint.theme_hint if blueprint.theme_hint in {"university_classic", "hindi_state_university", "minimal_college"} else "university_classic",
                "selected_feature_codes": list(profile_for_institution_type(sample.institution_type).default_optional_features),
                "login_access_code_required": False,
                "login_access_code_hash": "",
                "activated_at": timezone.now(),
                "notes": "Local sample tenant generated for institution-type public website acceptance smoke.",
            },
        )
        ensure_tenant_modules(tenant)
        enabled_features = apply_onboarding_feature_access(
            tenant,
            profile_for_institution_type(sample.institution_type).default_optional_features,
            institution_type=sample.institution_type,
        )
        ensure_checklist(tenant)
        ensure_website_config(tenant)
        blueprint_result = apply_demo_blueprint_to_tenant(
            tenant,
            sample.blueprint_key,
            dry_run=False,
            force_update_existing=force_update_existing,
            use_tenant_identity=False,
        )
        results.append(
            PreparedSampleSite(
                institution_type=sample.institution_type,
                blueprint_key=sample.blueprint_key,
                slug=sample.slug,
                name=tenant.name,
                public_path=f"/{sample.slug}",
                dry_run=False,
                created_tenant=created,
                updated_tenant=not created,
                blueprint_result=_blueprint_result_payload(blueprint_result),
                enabled_features=enabled_features,
            )
        )
    return results
