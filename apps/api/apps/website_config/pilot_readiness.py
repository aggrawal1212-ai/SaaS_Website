"""Read-only local pilot-readiness reporting for HEI website-builder demos.

The report checks whether the L6 institution-type sample website experience is
ready to demonstrate locally.  It deliberately does not create tenants, seed
content, mutate GET/read endpoints, or enable any ERP/admission workflow scope.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from apps.modules.access_profiles import INSTITUTION_FEATURE_PROFILES
from apps.public_site.models import ContactDirectoryEntry, GalleryAlbum, Notice, PublicPage
from apps.tenants.models import Tenant, TenantSettings

from .demo_blueprints import DEMO_WEBSITE_BLUEPRINTS, validate_demo_blueprint_catalog
from .models import HomepageSection, WebsiteConfig
from .sample_guidance import sample_website_acceptance
from .sample_sites import INSTITUTION_TYPE_SAMPLE_SITES, InstitutionTypeSampleSite


@dataclass(frozen=True)
class PilotReadinessCheck:
    key: str
    title: str
    passed: bool
    severity: str
    detail: str
    action: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _check(key: str, title: str, passed: bool, detail: str, *, severity: str = "critical", action: str = "") -> PilotReadinessCheck:
    return PilotReadinessCheck(key=key, title=title, passed=passed, severity=severity, detail=detail, action=action)


def _tenant_counts(tenant: Tenant) -> dict[str, int]:
    return {
        "published_pages": PublicPage.objects.filter(tenant=tenant, status="published").count(),
        "homepage_sections": HomepageSection.objects.filter(tenant=tenant, is_active=True).count(),
        "published_notices": Notice.objects.filter(tenant=tenant, status="published").count(),
        "published_gallery_albums": GalleryAlbum.objects.filter(tenant=tenant, status="published").count(),
        "contact_entries": ContactDirectoryEntry.objects.filter(tenant=tenant).count(),
    }


def _sample_site_checks(sample: InstitutionTypeSampleSite) -> tuple[dict[str, Any], list[PilotReadinessCheck]]:
    checks: list[PilotReadinessCheck] = []
    tenant = Tenant.objects.filter(slug=sample.slug).first()
    checks.append(
        _check(
            f"sample:{sample.slug}:exists",
            f"{sample.label} tenant exists",
            tenant is not None,
            f"Found tenant {sample.slug}." if tenant else f"Missing tenant {sample.slug}.",
            action="python manage.py prepare_institution_type_sample_sites --apply",
        )
    )
    if tenant is None:
        return (
            {
                "slug": sample.slug,
                "institution_type": sample.institution_type,
                "blueprint_key": sample.blueprint_key,
                "exists": False,
                "public_url": f"/{sample.slug}",
                "counts": {},
                "sample_acceptance": {"status": "missing", "passed": False},
            },
            checks,
        )

    checks.append(
        _check(
            f"sample:{sample.slug}:active",
            f"{sample.label} tenant is active",
            tenant.status == Tenant.Status.ACTIVE,
            f"Tenant status is {tenant.status}.",
            action=f"Open platform tenant settings for {sample.slug}",
        )
    )
    settings = TenantSettings.objects.filter(tenant=tenant).first()
    checks.append(
        _check(
            f"sample:{sample.slug}:public-enabled",
            f"{sample.label} public website is enabled",
            bool(settings and settings.public_site_enabled),
            "Public website is enabled." if settings and settings.public_site_enabled else "Public website is disabled or tenant settings are missing.",
            action="python manage.py prepare_institution_type_sample_sites --apply",
        )
    )
    config = WebsiteConfig.objects.filter(tenant=tenant).first()
    metadata = getattr(config, "sample_content_metadata", {}) if config else {}
    blueprint_matches = bool(
        config
        and isinstance(metadata, dict)
        and metadata.get("source") == "l6_demo_blueprint"
        and metadata.get("blueprint_key") == sample.blueprint_key
    )
    checks.append(
        _check(
            f"sample:{sample.slug}:blueprint",
            f"{sample.label} blueprint is applied",
            blueprint_matches,
            f"Expected blueprint {sample.blueprint_key}." if not blueprint_matches else f"Blueprint {sample.blueprint_key} is applied.",
            action=f"python manage.py apply_demo_blueprint --tenant {sample.slug} --blueprint {sample.blueprint_key} --apply --format markdown",
        )
    )
    counts = _tenant_counts(tenant)
    checks.append(
        _check(
            f"sample:{sample.slug}:pages",
            f"{sample.label} has core pages",
            PublicPage.objects.filter(tenant=tenant, status="published", slug="about").exists()
            and PublicPage.objects.filter(tenant=tenant, status="published", slug="admissions").exists()
            and counts["published_pages"] >= 5,
            f"{counts['published_pages']} published pages found; About and Admissions are required.",
            action=f"python manage.py apply_demo_blueprint --tenant {sample.slug} --blueprint {sample.blueprint_key} --apply --format markdown",
        )
    )
    checks.append(
        _check(
            f"sample:{sample.slug}:content-depth",
            f"{sample.label} has public content depth",
            counts["homepage_sections"] >= 6 and counts["published_notices"] >= 3 and counts["published_gallery_albums"] >= 1 and counts["contact_entries"] >= 2,
            (
                f"Sections={counts['homepage_sections']}, notices={counts['published_notices']}, "
                f"gallery albums={counts['published_gallery_albums']}, contacts={counts['contact_entries']}."
            ),
            action=f"python manage.py apply_demo_blueprint --tenant {sample.slug} --blueprint {sample.blueprint_key} --apply --format markdown",
        )
    )
    acceptance = sample_website_acceptance(tenant)
    open_markers = int(acceptance.get("guidance", {}).get("open_sample_marker_count", 0) or 0)
    checks.append(
        _check(
            f"sample:{sample.slug}:sample-markers",
            f"{sample.label} sample markers are understood",
            True,
            (
                f"{open_markers} sample marker(s) remain open. This is acceptable for demo sample tenants; "
                "real institution tenants should replace or mark reviewed before handover."
            ),
            severity="recommended",
            action=f"python manage.py check_sample_website_acceptance --tenant {sample.slug}",
        )
    )
    return (
        {
            "slug": sample.slug,
            "institution_type": sample.institution_type,
            "blueprint_key": sample.blueprint_key,
            "exists": True,
            "status": tenant.status,
            "public_url": f"/{sample.slug}",
            "counts": counts,
            "sample_acceptance": {"status": acceptance.get("status"), "passed": acceptance.get("passed"), "open_markers": open_markers},
        },
        checks,
    )


def local_pilot_readiness_report() -> dict[str, Any]:
    """Build a read-only local pilot-readiness report for the L6/L7 demo path."""

    checks: list[PilotReadinessCheck] = []
    catalog_problems = validate_demo_blueprint_catalog()
    checks.append(
        _check(
            "catalog:valid",
            "Demo blueprint catalog validates",
            not catalog_problems,
            "Demo blueprint catalog is valid." if not catalog_problems else "; ".join(catalog_problems[:5]),
            action="python manage.py list_demo_blueprints --validate",
        )
    )
    expected_profile_keys = {site.institution_type for site in INSTITUTION_TYPE_SAMPLE_SITES}
    missing_profiles = sorted(expected_profile_keys - set(INSTITUTION_FEATURE_PROFILES))
    checks.append(
        _check(
            "profiles:complete",
            "Institution-type feature profiles cover all sample sites",
            not missing_profiles,
            "All institution-type sample sites have feature profiles." if not missing_profiles else f"Missing profiles: {', '.join(missing_profiles)}.",
            action="Review apps/api/apps/modules/access_profiles.py",
        )
    )
    missing_blueprints = [site.blueprint_key for site in INSTITUTION_TYPE_SAMPLE_SITES if site.blueprint_key not in DEMO_WEBSITE_BLUEPRINTS]
    checks.append(
        _check(
            "samples:blueprint-map",
            "Every institution-type sample site has a blueprint",
            not missing_blueprints,
            "All institution-type sample-site blueprints are present." if not missing_blueprints else f"Missing blueprints: {', '.join(missing_blueprints)}.",
            action="Review apps/api/apps/website_config/demo_blueprints.py",
        )
    )

    sample_payloads: list[dict[str, Any]] = []
    for sample in INSTITUTION_TYPE_SAMPLE_SITES:
        payload, sample_checks = _sample_site_checks(sample)
        sample_payloads.append(payload)
        checks.extend(sample_checks)

    critical_failed = sum(1 for item in checks if not item.passed and item.severity == "critical")
    recommended_failed = sum(1 for item in checks if not item.passed and item.severity != "critical")
    status = "blocked" if critical_failed else "warning" if recommended_failed else "ready"
    passed = sum(1 for item in checks if item.passed)
    next_actions = [item.as_dict() for item in checks if not item.passed][:12]
    if not next_actions and any(not item["exists"] for item in sample_payloads):
        next_actions.append(
            {
                "key": "samples:prepare",
                "title": "Generate institution-type sample sites",
                "severity": "critical",
                "detail": "Run prepare_institution_type_sample_sites --apply before pilot demonstration.",
                "action": "python manage.py prepare_institution_type_sample_sites --apply",
                "passed": False,
            }
        )

    return {
        "status": status,
        "summary": {
            "total": len(checks),
            "passed": passed,
            "critical_failed": critical_failed,
            "recommended_failed": recommended_failed,
            "sample_site_count": len(sample_payloads),
            "sample_sites_ready": sum(1 for item in sample_payloads if item.get("exists")),
        },
        "scope_note": "Local pilot-readiness checks cover website-builder, institution-type access and editable public sample sites only. They do not create or validate ERP/admission workflow modules.",
        "sample_sites": sample_payloads,
        "checks": [item.as_dict() for item in checks],
        "next_actions": next_actions,
        "commands": {
            "prepare_samples": "python manage.py prepare_institution_type_sample_sites --apply",
            "browser_smoke": "npm run e2e:sample-sites",
            "l6_acceptance": "bash infra/scripts/local_l6_acceptance.sh",
        },
    }


def render_pilot_readiness_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# Local Pilot Readiness Report",
        "",
        f"Status: **{report['status']}**",
        "",
        f"Checks passed: {summary['passed']}/{summary['total']}",
        f"Critical failed: {summary['critical_failed']}",
        f"Recommended failed: {summary['recommended_failed']}",
        f"Sample sites ready: {summary['sample_sites_ready']}/{summary['sample_site_count']}",
        "",
        report["scope_note"],
        "",
        "## Sample sites",
    ]
    for item in report["sample_sites"]:
        counts = item.get("counts") or {}
        lines.append(
            f"- `{item['slug']}` — {item['institution_type']} — "
            f"{'present' if item.get('exists') else 'missing'} — "
            f"pages={counts.get('published_pages', 0)}, notices={counts.get('published_notices', 0)}, gallery={counts.get('published_gallery_albums', 0)}"
        )
    lines.extend(["", "## Open actions"])
    if report["next_actions"]:
        for item in report["next_actions"]:
            lines.append(f"- [{item['severity']}] {item['title']}: {item['detail']} Action: `{item.get('action') or 'manual review'}`")
    else:
        lines.append("- No blocking action. Proceed with manual pilot walkthrough.")
    lines.extend(
        [
            "",
            "## Commands",
            "```cmd",
            report["commands"]["prepare_samples"],
            "```",
            "```cmd",
            report["commands"]["browser_smoke"],
            "```",
        ]
    )
    return "\n".join(lines) + "\n"
