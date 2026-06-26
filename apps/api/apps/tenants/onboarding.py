from __future__ import annotations

import csv
import io
import json
import secrets
import zipfile
from types import SimpleNamespace
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.template.defaultfilters import slugify
from django.utils import timezone

from apps.audit.services import record
from apps.website_config.setup_wizard import apply_setup_wizard, setup_wizard_plan

from .models import Tenant, TenantActivationRequest, TenantOnboardingProfile


def ensure_onboarding_profile(tenant: Tenant, *, defaults: dict[str, Any] | None = None) -> TenantOnboardingProfile:
    """Create the production onboarding profile for a tenant if it is missing."""

    default_payload = {
        "onboarding_mode": TenantOnboardingProfile.OnboardingMode.PLATFORM_ASSISTED,
        "lifecycle_status": _initial_lifecycle_status(tenant),
        "requested_by_email": tenant.primary_email,
        "wizard_preset_key": getattr(settings, "TENANT_ONBOARDING_DEFAULT_WIZARD_PRESET", "state_university_complete"),
        "design_preset_key": getattr(settings, "TENANT_ONBOARDING_DEFAULT_DESIGN_PRESET", "university_classic"),
    }
    if defaults:
        default_payload.update({key: value for key, value in defaults.items() if value not in (None, "")})
    profile, created = TenantOnboardingProfile.objects.get_or_create(tenant=tenant, defaults=default_payload)
    if created:
        return profile
    changed = []
    for field in ["requested_by_email", "primary_admin_email", "wizard_preset_key", "design_preset_key"]:
        value = default_payload.get(field)
        if value and not getattr(profile, field):
            setattr(profile, field, value)
            changed.append(field)
    if changed:
        changed.append("updated_at")
        profile.save(update_fields=changed)
    return profile



def _profile_for_report(tenant: Tenant):
    from apps.accounts.models import TenantUserMembership
    profile = ensure_onboarding_profile(tenant)
    if not profile.primary_admin_email:
        membership = TenantUserMembership.objects.filter(
            tenant=tenant,
            membership_type=TenantUserMembership.MembershipType.ADMIN,
            status=TenantUserMembership.Status.ACTIVE
        ).first()
        if not membership:
            membership = TenantUserMembership.objects.filter(
                tenant=tenant,
                membership_type=TenantUserMembership.MembershipType.ADMIN,
                status=TenantUserMembership.Status.INVITED
            ).first()
        if membership:
            profile.primary_admin_email = membership.user.email
            profile.save(update_fields=["primary_admin_email"])
    return profile



def _initial_lifecycle_status(tenant: Tenant) -> str:
    if tenant.status == Tenant.Status.ACTIVE:
        return TenantOnboardingProfile.LifecycleStatus.ACTIVATED
    return TenantOnboardingProfile.LifecycleStatus.SETUP_IN_PROGRESS


def _frontend_base_url() -> str:
    return str(getattr(settings, "FRONTEND_BASE_URL", "http://localhost:3000") or "http://localhost:3000").rstrip("/")


def _frontend_url(path: str) -> str:
    normalized = path if path.startswith("/") else f"/{path}"
    return f"{_frontend_base_url()}{normalized}"


def _api_base_url() -> str:
    return str(getattr(settings, "API_PUBLIC_URL", "http://localhost:8000") or "http://localhost:8000").rstrip("/")


def _api_url(path: str) -> str:
    normalized = path if path.startswith("/") else f"/{path}"
    return f"{_api_base_url()}{normalized}"


def build_tenant_onboarding_handoff(tenant: Tenant, *, include_plan: bool = True) -> dict[str, Any]:
    """Read-only handoff payload for platform staff and tenant admins."""

    profile = _profile_for_report(tenant)
    onboarding = _read_only_onboarding_summary(tenant)
    launch = _read_only_launch_summary(tenant)
    domains = tenant.domains.order_by("-is_primary", "domain")
    primary_domain = domains.filter(is_primary=True).first()
    verified_domains = domains.filter(verification_status="verified").count()
    billing = None
    if include_plan:
        try:
            from apps.payments.services import tenant_billing_overview

            billing = tenant_billing_overview(tenant)
        except Exception as exc:  # pragma: no cover - defensive against optional billing setup gaps.
            billing = {"status": "unavailable", "warnings": [str(exc)], "blockers": []}

    handoff_status = _handoff_status(tenant, profile, onboarding, launch, billing)

    admin_login_url = _frontend_url("/auth/login")
    admin_dashboard_url = _frontend_url("/dashboard")
    admin_welcome_url = _frontend_url("/dashboard/welcome")
    public_preview_url = _frontend_url(f"/{tenant.slug}")

    return {
        "tenant": _tenant_payload(tenant),
        "profile": _profile_payload(profile),
        "handoff_status": handoff_status,
        "admin_login_url": admin_login_url,
        "admin_dashboard_url": admin_dashboard_url,
        "admin_welcome_url": admin_welcome_url,
        "public_preview_url": public_preview_url,
        "master_admin": {
            "email": getattr(profile, "primary_admin_email", "") or "",
            "role": "Tenant master admin",
            "login_url": admin_login_url,
            "dashboard_url": admin_dashboard_url,
            "welcome_url": admin_welcome_url,
            "password_note": "Use the initial password shared by the platform operator. Passwords are never returned in handoff reports.",
            "first_steps": [
                "Sign in from the HEI SaaS login page with email, password and institution access code when required.",
                "Open the dashboard welcome checklist.",
                "Start or review the website setup wizard.",
                "Update branding, homepage, navigation, media, notices, documents, contact details and disclosures.",
            ],
        },
        "handoff_links": {
            "summary_markdown_url": _api_url(f"/api/v1/platform/tenants/{tenant.slug}/onboarding/export/"),
            "starter_data_package_url": _api_url(f"/api/v1/platform/tenants/{tenant.slug}/starter-data-package/"),
        },
        "primary_domain": _domain_payload(primary_domain),
        "domain_summary": {
            "total": domains.count(),
            "verified": verified_domains,
            "has_primary": primary_domain is not None,
        },
        "onboarding": {
            "status": onboarding.get("status"),
            "score": onboarding.get("score"),
            "summary": onboarding.get("summary", {}),
            "next_actions": onboarding.get("next_actions", [])[:8],
        },
        "launch": {
            "status": launch.get("status"),
            "score": launch.get("score"),
            "blockers": launch.get("blockers", []),
            "warnings": launch.get("warnings", []),
            "canonical_base_url": launch.get("canonical_base_url"),
            "public_url": launch.get("public_url"),
        },
        "billing": _billing_summary(billing),
        "handoff_steps": _handoff_steps(tenant, profile, onboarding, launch, billing),
        "generated_at": timezone.now().isoformat(),
    }



def _read_only_onboarding_summary(tenant: Tenant) -> dict[str, Any]:
    from apps.public_site.models import ContactDirectoryEntry, PublicNavigationItem, PublicPage
    from apps.website_config.models import HomepageSection, WebsiteConfig

    config_exists = WebsiteConfig.objects.filter(tenant=tenant).exists()
    homepage_sections = HomepageSection.objects.filter(tenant=tenant, is_active=True).count()
    navigation_items = PublicNavigationItem.objects.filter(tenant=tenant, is_active=True).count()
    published_pages = PublicPage.objects.filter(tenant=tenant, status="published").count()
    contact_ready = bool(tenant.primary_email or tenant.primary_phone or ContactDirectoryEntry.objects.filter(tenant=tenant).exists())
    checks = [
        ("identity", bool(tenant.name and tenant.slug and contact_ready)),
        ("website_config", config_exists),
        ("homepage", homepage_sections >= 1),
        ("navigation", navigation_items >= 1),
        ("published_pages", published_pages >= 1),
    ]
    passed = sum(1 for _, ok in checks if ok)
    score = round((passed / len(checks)) * 100) if checks else 0
    status = "ready" if score >= 80 else "in_progress" if score >= 40 else "needs_setup"
    next_actions = []
    if not config_exists:
        next_actions.append({"key": "setup", "title": "Run Start Website", "detail": "Apply the starter setup wizard.", "url": "/dashboard/website/setup", "status": "blocked"})
    if homepage_sections < 1:
        next_actions.append({"key": "homepage", "title": "Create homepage sections", "detail": "Add at least one public homepage section.", "url": "/dashboard/website/homepage/sections", "status": "warning"})
    if navigation_items < 1:
        next_actions.append({"key": "navigation", "title": "Add public navigation", "detail": "Create the main visitor menu.", "url": "/dashboard/website/navigation", "status": "warning"})
    if published_pages < 1:
        next_actions.append({"key": "pages", "title": "Publish starter pages", "detail": "Review and publish at least one public page.", "url": "/dashboard/website/pages", "status": "warning"})
    if not contact_ready:
        next_actions.append({"key": "contact", "title": "Add official contact", "detail": "Provide a public official email or phone.", "url": "/dashboard/public-content", "status": "blocked"})
    return {
        "status": status,
        "score": score,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": passed,
            "website_config_exists": config_exists,
            "active_homepage_sections": homepage_sections,
            "active_navigation_items": navigation_items,
            "published_pages": published_pages,
            "contact_ready": contact_ready,
        },
        "next_actions": next_actions,
    }


def _read_only_launch_summary(tenant: Tenant) -> dict[str, Any]:
    from apps.public_site.models import PublicPage
    from apps.tenants.models import TenantDomain, TenantSettings
    from apps.website_config.models import WebsiteConfig

    blockers: list[str] = []
    warnings: list[str] = []
    settings_obj = TenantSettings.objects.filter(tenant=tenant).first()
    config = WebsiteConfig.objects.filter(tenant=tenant).first()
    if tenant.status == Tenant.Status.SUSPENDED:
        blockers.append("Institution is suspended.")
    if settings_obj and not settings_obj.public_site_enabled:
        blockers.append("Public site is disabled.")
    if config and config.maintenance_mode:
        warnings.append("Maintenance mode is enabled.")
    if not PublicPage.objects.filter(tenant=tenant, status="published").exists():
        warnings.append("No public pages are published yet.")
    if not TenantDomain.objects.filter(tenant=tenant, verification_status=TenantDomain.VerificationStatus.VERIFIED).exists():
        warnings.append("No verified preview/custom domain exists yet.")
    score = 100
    score -= min(len(blockers) * 35, 70)
    score -= min(len(warnings) * 10, 30)
    status = "blocked" if blockers else "warning" if warnings else "ready"
    primary = TenantDomain.objects.filter(tenant=tenant, is_primary=True).first()
    public_url = f"https://{primary.domain}" if primary else f"/{tenant.slug}"
    return {
        "status": status,
        "score": max(score, 0),
        "blockers": blockers,
        "warnings": warnings,
        "canonical_base_url": public_url,
        "public_url": public_url,
    }


def _handoff_status(tenant: Tenant, profile: TenantOnboardingProfile, onboarding: dict[str, Any], launch: dict[str, Any], billing: dict[str, Any] | None) -> str:
    if profile.lifecycle_status == TenantOnboardingProfile.LifecycleStatus.BLOCKED:
        return "blocked"
    if tenant.status == Tenant.Status.SUSPENDED:
        return "blocked"
    if profile.lifecycle_status == TenantOnboardingProfile.LifecycleStatus.ACTIVATED and tenant.status == Tenant.Status.ACTIVE:
        return "activated"
    launch_blockers = launch.get("blockers") or []
    billing_blockers = (billing or {}).get("blockers") or []
    if launch_blockers or billing_blockers:
        return "needs_setup"
    if int(onboarding.get("score") or 0) >= 70:
        return "ready_for_handoff"
    return "setup_in_progress"


def _handoff_steps(tenant: Tenant, profile: TenantOnboardingProfile, onboarding: dict[str, Any], launch: dict[str, Any], billing: dict[str, Any] | None) -> list[dict[str, Any]]:
    billing_status = (billing or {}).get("status") or "not_configured"
    return [
        {
            "key": "tenant_record",
            "title": "Institution record",
            "status": "done" if tenant.name and tenant.slug else "blocked",
            "detail": "Institution identity and slug exist.",
            "url": "/dashboard/platform/tenants",
        },
        {
            "key": "master_admin",
            "title": "Master admin login",
            "status": "done" if profile.primary_admin_email else "warning",
            "detail": profile.primary_admin_email or "Confirm the first administrator account before handoff.",
            "url": "/dashboard/users",
        },
        {
            "key": "starter_website",
            "title": "Starter website setup",
            "status": "done" if int(onboarding.get("score") or 0) >= 70 else "warning",
            "detail": f"Onboarding score: {onboarding.get('score', 0)}%.",
            "url": "/dashboard/website/setup",
        },
        {
            "key": "domain_preview",
            "title": "Preview URL / domain",
            "status": "done" if tenant.domains.filter(verification_status="verified").exists() else "warning",
            "detail": "Verified domain available." if tenant.domains.filter(verification_status="verified").exists() else "Automatic platform subdomain is available; custom domain can be connected later.",
            "url": "/dashboard/site-settings",
        },
        {
            "key": "billing_plan",
            "title": "Plan and billing record",
            "status": "done" if billing_status not in {"not_configured", "unavailable"} else "warning",
            "detail": f"Billing status: {billing_status}.",
            "url": "/dashboard/platform/billing",
        },
        {
            "key": "launch_readiness",
            "title": "Launch readiness",
            "status": "done" if not launch.get("blockers") else "blocked",
            "detail": f"{len(launch.get('blockers') or [])} blocker(s), {len(launch.get('warnings') or [])} warning(s).",
            "url": "/dashboard/website/launch",
        },
    ]


def _tenant_payload(tenant: Tenant) -> dict[str, Any]:
    return {
        "id": str(tenant.id),
        "name": tenant.name,
        "short_name": tenant.short_name,
        "slug": tenant.slug,
        "institution_type": tenant.institution_type,
        "status": tenant.status,
        "primary_email": tenant.primary_email,
        "city": tenant.city,
        "state": tenant.state,
        "created_at": tenant.created_at.isoformat() if tenant.created_at else None,
        "updated_at": tenant.updated_at.isoformat() if tenant.updated_at else None,
    }


def _profile_payload(profile: TenantOnboardingProfile) -> dict[str, Any]:
    return {
        "id": str(profile.id),
        "onboarding_mode": profile.onboarding_mode,
        "lifecycle_status": profile.lifecycle_status,
        "requested_by_name": profile.requested_by_name,
        "requested_by_email": profile.requested_by_email,
        "requested_by_phone": profile.requested_by_phone,
        "primary_admin_email": profile.primary_admin_email,
        "wizard_preset_key": profile.wizard_preset_key,
        "design_preset_key": profile.design_preset_key,
        "selected_feature_codes": list(getattr(profile, "selected_feature_codes", []) or []),
        "login_access_code_required": bool(getattr(profile, "login_access_code_required", False)),
        "target_launch_date": profile.target_launch_date.isoformat() if profile.target_launch_date else None,
        "activated_at": profile.activated_at.isoformat() if profile.activated_at else None,
        "last_handoff_at": profile.last_handoff_at.isoformat() if profile.last_handoff_at else None,
        "last_checklist_at": profile.last_checklist_at.isoformat() if profile.last_checklist_at else None,
        "notes": profile.notes,
    }


def _domain_payload(domain) -> dict[str, Any] | None:
    if domain is None:
        return None
    return {
        "id": str(domain.id),
        "domain": domain.domain,
        "domain_type": domain.domain_type,
        "is_primary": domain.is_primary,
        "verification_status": domain.verification_status,
        "ssl_status": domain.ssl_status,
    }


def _billing_summary(billing: dict[str, Any] | None) -> dict[str, Any]:
    if not billing:
        return {"status": "not_configured", "subscription": None, "plan": None, "warnings": [], "blockers": []}
    plan = billing.get("plan") or {}
    subscription = billing.get("subscription") or {}
    return {
        "status": billing.get("status", "not_configured"),
        "plan": {"code": plan.get("code"), "name": plan.get("name")} if plan else None,
        "subscription": {"status": subscription.get("status"), "billing_cycle": subscription.get("billing_cycle")} if subscription else None,
        "warnings": billing.get("warnings", []),
        "blockers": billing.get("blockers", []),
    }


def _fallback_onboarding_handoff(tenant: Tenant, exc: Exception) -> dict[str, Any]:
    profile = ensure_onboarding_profile(tenant)
    status = profile.lifecycle_status or (TenantOnboardingProfile.LifecycleStatus.ACTIVATED if tenant.status == Tenant.Status.ACTIVE else TenantOnboardingProfile.LifecycleStatus.SETUP_IN_PROGRESS)
    public_preview_url = _frontend_url(f"/{tenant.slug}")
    return {
        "tenant": _tenant_payload(tenant),
        "profile": _profile_payload(profile),
        "handoff_status": status,
        "admin_login_url": _frontend_url("/auth/login"),
        "admin_dashboard_url": _frontend_url("/dashboard"),
        "admin_welcome_url": _frontend_url("/dashboard/welcome"),
        "public_preview_url": public_preview_url,
        "master_admin": {
            "email": profile.primary_admin_email or "",
            "role": "Tenant master admin",
            "login_url": _frontend_url("/auth/login"),
            "dashboard_url": _frontend_url("/dashboard"),
            "welcome_url": _frontend_url("/dashboard/welcome"),
            "password_note": "Use the initial password shared by the platform operator.",
            "first_steps": [],
        },
        "handoff_links": {},
        "primary_domain": None,
        "domain_summary": {"total": 0, "verified": 0, "has_primary": False},
        "onboarding": {"status": status, "score": 0, "summary": {"warning": str(exc)}, "next_actions": []},
        "launch": {"status": "not_checked", "score": 0, "blockers": [], "warnings": ["Detailed handoff could not be generated; basic institution record is still available."], "public_url": public_preview_url},
        "billing": {"status": "not_configured", "plan": None, "subscription": None, "warnings": [], "blockers": []},
        "handoff_steps": [],
        "generated_at": timezone.now().isoformat(),
    }


def platform_onboarding_overview(*, limit: int = 100) -> dict[str, Any]:
    tenants = Tenant.objects.order_by("-created_at", "name")[:limit]
    rows = []
    for tenant in tenants:
        try:
            rows.append(build_tenant_onboarding_handoff(tenant, include_plan=True))
        except Exception as exc:  # Keep the platform institution list usable even if one tenant has incomplete handoff data.
            rows.append(_fallback_onboarding_handoff(tenant, exc))
    summary = {
        "tenant_count": len(rows),
        "setup_in_progress": 0,
        "ready_for_handoff": 0,
        "activated": 0,
        "blocked": 0,
        "needs_setup": 0,
    }
    for row in rows:
        status = row["handoff_status"]
        summary[status] = summary.get(status, 0) + 1
    profile_counts = dict(
        TenantOnboardingProfile.objects.values("lifecycle_status").annotate(count=Count("id")).values_list("lifecycle_status", "count")
    )
    return {"summary": summary, "profile_counts": profile_counts, "tenants": rows, "generated_at": timezone.now().isoformat()}


@transaction.atomic
def apply_starter_setup_for_tenant(tenant: Tenant, payload: dict[str, Any], *, actor=None, dry_run: bool = False) -> dict[str, Any]:
    profile = ensure_onboarding_profile(tenant)
    wizard_payload = {
        "wizard_preset_key": payload.get("wizard_preset_key") or profile.wizard_preset_key or getattr(settings, "TENANT_ONBOARDING_DEFAULT_WIZARD_PRESET", "state_university_complete"),
        "design_preset_key": payload.get("design_preset_key") or profile.design_preset_key or getattr(settings, "TENANT_ONBOARDING_DEFAULT_DESIGN_PRESET", "university_classic"),
        "site_title": payload.get("site_title") or tenant.name,
        "tagline": payload.get("tagline") or tenant.short_name or "Official website",
        "default_language": payload.get("default_language") or "en",
        "enabled_languages": payload.get("enabled_languages") or ["en", "hi"],
        "create_navigation": payload.get("create_navigation", True),
        "create_homepage_sections": payload.get("create_homepage_sections", True),
        "apply_design_preset": payload.get("apply_design_preset", True),
        "publish_pages": payload.get("publish_pages", False),
        "mark_active": payload.get("mark_active", tenant.status == Tenant.Status.ONBOARDING),
        "enable_search": payload.get("enable_search", True),
        "enable_language_switch": payload.get("enable_language_switch", True),
    }
    if dry_run:
        return {"dry_run": True, "plan": setup_wizard_plan(tenant, wizard_payload, dry_run=True)}
    result = apply_setup_wizard(tenant, wizard_payload, actor=actor, dry_run=False)
    profile.wizard_preset_key = wizard_payload["wizard_preset_key"]
    profile.design_preset_key = wizard_payload["design_preset_key"]
    if profile.lifecycle_status == TenantOnboardingProfile.LifecycleStatus.DRAFT:
        profile.lifecycle_status = TenantOnboardingProfile.LifecycleStatus.SETUP_IN_PROGRESS
    profile.save(update_fields=["wizard_preset_key", "design_preset_key", "lifecycle_status", "updated_at"])
    record("tenant.onboarding_starter_setup_applied", tenant=tenant, actor=actor, obj=profile, after=result.as_dict())
    return {"dry_run": False, "result": result.as_dict(), "handoff": build_tenant_onboarding_handoff(tenant)}


@transaction.atomic
def update_onboarding_lifecycle(tenant: Tenant, *, action: str, actor=None, notes: str = "") -> dict[str, Any]:
    profile = ensure_onboarding_profile(tenant)
    before = _profile_payload(profile)
    now = timezone.now()
    action = str(action or "").strip().lower()
    if action == "mark_ready":
        profile.lifecycle_status = TenantOnboardingProfile.LifecycleStatus.READY_FOR_HANDOFF
        profile.last_handoff_at = now
    elif action == "activate":
        tenant.status = Tenant.Status.ACTIVE
        tenant.save(update_fields=["status", "updated_at"])
        profile.lifecycle_status = TenantOnboardingProfile.LifecycleStatus.ACTIVATED
        profile.activated_at = profile.activated_at or now
        profile.last_handoff_at = now
    elif action == "reopen":
        profile.lifecycle_status = TenantOnboardingProfile.LifecycleStatus.SETUP_IN_PROGRESS
    elif action == "block":
        profile.lifecycle_status = TenantOnboardingProfile.LifecycleStatus.BLOCKED
    else:
        raise ValueError("Unsupported onboarding action.")
    if notes:
        profile.notes = (profile.notes + "\n" if profile.notes else "") + notes.strip()
    profile.save(update_fields=["lifecycle_status", "activated_at", "last_handoff_at", "notes", "updated_at"])
    after = _profile_payload(profile)
    record(f"tenant.onboarding_{action}", tenant=tenant, actor=actor, obj=profile, before=before, after=after)
    return build_tenant_onboarding_handoff(tenant)



@transaction.atomic
def update_platform_tenant_feature_access(tenant: Tenant, payload: dict[str, Any], *, actor=None) -> dict[str, Any]:
    """Platform-only correction of institution subtype, selected features and access code.

    This is an explicit write-side service.  It is not called from any GET/read
    path.  Existing tenants can be corrected after creation by the platform
    superuser without giving the institution admin authority to self-enable
    hidden features.
    """

    from apps.modules.access_profiles import profile_for_institution_type
    from apps.modules.services import apply_onboarding_feature_access

    profile = ensure_onboarding_profile(tenant)
    before = {
        "tenant": _tenant_payload(tenant),
        "profile": _profile_payload(profile),
    }

    if payload.get("institution_type"):
        tenant.institution_type = payload["institution_type"]
        tenant.save(update_fields=["institution_type", "updated_at"])

    institution_profile = profile_for_institution_type(tenant.institution_type)
    selected_features = payload.get("selected_feature_codes")
    if selected_features is None:
        selected_features = profile.selected_feature_codes or list(institution_profile.default_optional_features)

    applied_backend_module_codes = apply_onboarding_feature_access(
        tenant,
        selected_features,
        institution_type=tenant.institution_type,
        actor=actor,
    )

    profile.selected_feature_codes = list(selected_features)
    if payload.get("wizard_preset_key"):
        profile.wizard_preset_key = payload["wizard_preset_key"]
    elif not profile.wizard_preset_key or payload.get("institution_type"):
        profile.wizard_preset_key = institution_profile.recommended_demo_template
    if payload.get("design_preset_key"):
        profile.design_preset_key = payload["design_preset_key"]

    if "admin_access_code_required" in payload:
        if payload.get("admin_access_code_required"):
            raw_code = (payload.get("admin_access_code") or "").strip()
            if raw_code:
                profile.set_login_access_code(raw_code)
            elif not profile.login_access_code_hash:
                raise ValueError("Enter a new institution access code when enabling access-code login for an existing institution.")
            else:
                profile.login_access_code_required = True
        else:
            profile.set_login_access_code("")
    elif payload.get("admin_access_code"):
        profile.set_login_access_code(payload.get("admin_access_code"))

    if payload.get("notes"):
        profile.notes = (profile.notes + "\n" if profile.notes else "") + str(payload["notes"]).strip()

    profile.save(update_fields=[
        "selected_feature_codes",
        "wizard_preset_key",
        "design_preset_key",
        "login_access_code_required",
        "login_access_code_hash",
        "notes",
        "updated_at",
    ])
    after = {
        "tenant": _tenant_payload(tenant),
        "profile": _profile_payload(profile),
        "applied_backend_module_codes": list(applied_backend_module_codes),
    }
    record("tenant.feature_access_updated", tenant=tenant, actor=actor, obj=profile, before=before, after=after)
    return build_tenant_onboarding_handoff(tenant)


def build_tenant_welcome_package(tenant: Tenant) -> dict[str, Any]:
    """Read-only first-login package for tenant administrators.

    This must remain side-effect free. It intentionally does not call
    ensure_onboarding_profile(), ensure_website_config(), or domain fallback
    helpers because welcome/dashboard reads must not seed or mutate data.
    """

    handoff = build_tenant_onboarding_handoff(tenant, include_plan=True)
    checklist = _first_login_checklist(tenant, handoff)
    done_count = sum(1 for item in checklist if item["status"] == "done")
    required = [item for item in checklist if item.get("required")]
    required_done = sum(1 for item in required if item["status"] == "done")
    blockers = [item for item in checklist if item["status"] == "blocked"]
    warnings = [item for item in checklist if item["status"] == "warning"]
    progress = round((done_count / len(checklist)) * 100) if checklist else 0
    required_progress = round((required_done / len(required)) * 100) if required else 100
    overall_status = "blocked" if blockers else "warning" if warnings else "ready"
    profile = _profile_for_report(tenant)
    return {
        "tenant": _tenant_payload(tenant),
        "profile": _profile_payload(profile),
        "status": overall_status,
        "progress": progress,
        "required_progress": required_progress,
        "summary": {
            "total_items": len(checklist),
            "done": done_count,
            "warnings": len(warnings),
            "blockers": len(blockers),
            "required_total": len(required),
            "required_done": required_done,
        },
        "checklist": checklist,
        "help_cards": tenant_admin_help_cards(tenant, handoff),
        "starter_data_package": starter_data_package_manifest(tenant),
        "handoff": handoff,
        "generated_at": timezone.now().isoformat(),
    }


def save_tenant_welcome_snapshot(tenant: Tenant, *, actor=None, request=None) -> dict[str, Any]:
    """Persist the current explicit onboarding snapshot for handoff/audit."""

    package = build_tenant_welcome_package(tenant)
    profile = ensure_onboarding_profile(tenant)
    before = _profile_payload(profile)
    snapshot = {
        "status": package["status"],
        "progress": package["progress"],
        "required_progress": package["required_progress"],
        "summary": package["summary"],
        "checklist": package["checklist"],
        "generated_at": package["generated_at"],
    }
    profile.checklist_snapshot = snapshot
    profile.last_checklist_at = timezone.now()
    profile.save(update_fields=["checklist_snapshot", "last_checklist_at", "updated_at"])
    record(
        "tenant.onboarding_welcome_snapshot_saved",
        tenant=tenant,
        actor=actor,
        obj=profile,
        before=before,
        after={"last_checklist_at": profile.last_checklist_at.isoformat(), "summary": snapshot["summary"]},
        request=request,
    )
    package["profile"] = _profile_payload(profile)
    package["snapshot_saved"] = True
    return package


def _first_login_checklist(tenant: Tenant, handoff: dict[str, Any]) -> list[dict[str, Any]]:
    from apps.academics.models import Department, Program
    from apps.disclosures.models import TenantDisclosureItem
    from apps.documents.models import FileAsset
    from apps.public_site.models import ContactDirectoryEntry, Notice, PublicNavigationItem, PublicPage
    from apps.website_config.models import HomepageSection, WebsiteConfig

    config_exists = WebsiteConfig.objects.filter(tenant=tenant).exists()
    homepage_sections = HomepageSection.objects.filter(tenant=tenant, is_active=True).count()
    navigation_items = PublicNavigationItem.objects.filter(tenant=tenant, is_active=True).count()
    published_pages = PublicPage.objects.filter(tenant=tenant, status="published").count()
    contact_ready = bool(
        tenant.primary_email
        or tenant.primary_phone
        or ContactDirectoryEntry.objects.filter(tenant=tenant).exists()
    )
    departments = Department.objects.filter(tenant=tenant, status="active").count()
    programs = Program.objects.filter(tenant=tenant, status="active").count()
    notices = Notice.objects.filter(tenant=tenant, status="published").count()
    public_files = FileAsset.objects.filter(tenant=tenant, visibility="public").count()
    disclosure_items = TenantDisclosureItem.objects.filter(tenant=tenant).count()
    completed_disclosures = TenantDisclosureItem.objects.filter(tenant=tenant, status="published").count()
    verified_domains = handoff.get("domain_summary", {}).get("verified", 0) or 0
    launch_blockers = len(handoff.get("launch", {}).get("blockers") or [])
    billing_status = handoff.get("billing", {}).get("status") or "not_configured"

    return [
        _welcome_item(
            key="confirm-institution-identity",
            title="Confirm institution identity",
            category="identity",
            status="done" if tenant.name and tenant.slug and contact_ready else "blocked",
            detail="Institution name, public slug and official contact are available." if contact_ready else "Add at least one official email, phone or contact directory entry.",
            action_url="/dashboard/site-settings",
            required=True,
            owner_role="Master admin",
        ),
        _welcome_item(
            key="run-start-website",
            title="Run Start Website",
            category="website",
            status="done" if config_exists and homepage_sections and navigation_items else "blocked",
            detail=f"Website config: {'yes' if config_exists else 'no'}, homepage sections: {homepage_sections}, active navigation items: {navigation_items}.",
            action_url="/dashboard/website/setup",
            required=True,
            owner_role="Website admin",
        ),
        _welcome_item(
            key="publish-starter-pages",
            title="Review and publish starter pages",
            category="website",
            status="done" if published_pages >= 3 else "warning" if published_pages else "blocked",
            detail=f"{published_pages} public page(s) are published. Recommended minimum before handoff: 3.",
            action_url="/dashboard/website/pages",
            required=True,
            owner_role="Content editor",
        ),
        _welcome_item(
            key="import-academic-directory",
            title="Add academic directory basics",
            category="master_data",
            status="done" if departments and programs else "warning" if departments else "blocked",
            detail=f"{departments} active department(s) and {programs} active programme(s) found. This is basic website directory content, not a full Faculty or Student ERP.",
            action_url="/dashboard/master-data",
            required=True,
            owner_role="Academic admin",
        ),
        _welcome_item(
            key="publish-notices-documents",
            title="Add public notices and documents",
            category="content",
            status="done" if notices and public_files else "warning",
            detail=f"{notices} published notice(s) and {public_files} public media/file record(s) found.",
            action_url="/dashboard/public-content",
            required=False,
            owner_role="Content editor",
        ),
        _welcome_item(
            key="complete-compliance-disclosures",
            title="Review compliance disclosures",
            category="compliance",
            status="done" if disclosure_items and completed_disclosures >= max(1, disclosure_items // 2) else "warning" if disclosure_items else "blocked",
            detail=f"{completed_disclosures} of {disclosure_items} disclosure checklist item(s) are published.",
            action_url="/dashboard/disclosures",
            required=True,
            owner_role="Disclosure officer",
        ),
        _welcome_item(
            key="create-sub-admins",
            title="Create sub-admins with assigned access",
            category="access",
            status="warning",
            detail="Create limited staff accounts before sharing website work with departments or cells.",
            action_url="/dashboard/users/sub-admins",
            required=False,
            owner_role="Master admin",
        ),
        _welcome_item(
            key="connect-domain-or-preview",
            title="Confirm preview URL / custom domain",
            category="launch",
            status="done" if verified_domains else "warning",
            detail=f"{verified_domains} verified domain(s) available. The platform preview URL remains usable during setup.",
            action_url="/dashboard/site-settings",
            required=False,
            owner_role="Master admin",
        ),
        _welcome_item(
            key="confirm-plan-usage",
            title="Confirm plan and usage note",
            category="billing",
            status="done" if billing_status not in {"not_configured", "unavailable"} else "warning",
            detail=f"Billing status: {billing_status}. Platform billing screens are not part of the tenant website-builder dashboard.",
            action_url="/dashboard/modules",
            required=False,
            owner_role="Platform support",
        ),
        _welcome_item(
            key="run-launch-centre",
            title="Run Launch Centre readiness",
            category="launch",
            status="done" if launch_blockers == 0 and handoff.get("launch", {}).get("status") == "ready" else "warning" if launch_blockers == 0 else "blocked",
            detail=f"Launch Centre currently reports {launch_blockers} blocker(s).",
            action_url="/dashboard/website/launch",
            required=True,
            owner_role="Master admin",
        ),
    ]


def _welcome_item(*, key: str, title: str, category: str, status: str, detail: str, action_url: str, required: bool, owner_role: str) -> dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "category": category,
        "status": status,
        "detail": detail,
        "action_url": action_url,
        "required": required,
        "owner_role": owner_role,
    }


def tenant_admin_help_cards(tenant: Tenant, handoff: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Stable first-login help cards shown to the institution administrator."""

    slug = tenant.slug
    return [
        {
            "key": "start-website",
            "title": "Start Website first",
            "audience": "Master admin",
            "summary": "Apply or review the starter website structure before editing individual pages.",
            "action_label": "Open Start Website",
            "action_url": "/dashboard/website/setup",
        },
        {
            "key": "sample-data",
            "title": "Use the starter data package",
            "audience": "Academic admin",
            "summary": "Download sample CSV/JSON files for departments, programmes, people, contacts, notices and starter pages.",
            "action_label": "Download starter package",
            "action_url": "/api/v1/onboarding/starter-data-package/",
        },
        {
            "key": "assigned-access",
            "title": "Do not share the master login",
            "audience": "Master admin",
            "summary": "Create sub-admins and grant access only to the sections they maintain.",
            "action_label": "Create sub-admins",
            "action_url": "/dashboard/users/sub-admins",
        },
        {
            "key": "public-preview",
            "title": "Preview public pages before launch",
            "audience": "Content editor",
            "summary": "Use the preview website to validate menu labels, homepage content, documents and notices.",
            "action_label": "Open preview",
            "action_url": f"/{slug}",
        },
        {
            "key": "launch-centre",
            "title": "Launch only from Launch Centre",
            "audience": "Master admin",
            "summary": "Run readiness checks and clear blockers before enabling the final public launch state.",
            "action_label": "Open Launch Centre",
            "action_url": "/dashboard/website/launch",
        },
    ]


def starter_data_package_manifest(tenant: Tenant) -> dict[str, Any]:
    files = [
        {"name": "README.md", "type": "guide", "description": "How to use the starter data package."},
        {"name": "manifest.json", "type": "manifest", "description": "Machine-readable package metadata."},
        {"name": "departments.csv", "type": "csv", "description": "Starter department/school/centre records."},
        {"name": "programmes.csv", "type": "csv", "description": "Starter programme records linked by department code."},
        {"name": "faculty_staff.csv", "type": "csv", "description": "Faculty, staff and officer records for directory import."},
        {"name": "contact_directory.csv", "type": "csv", "description": "Public contact directory seed rows."},
        {"name": "notices.csv", "type": "csv", "description": "Sample notice/circular records."},
        {"name": "starter_pages.json", "type": "json", "description": "Starter page titles and slug suggestions."},
    ]
    return {
        "package_key": "hei-starter-data-v1",
        "tenant_slug": tenant.slug,
        "tenant_name": tenant.name,
        "filename": f"{tenant.slug or 'institution'}_starter_data_package.zip",
        "files": files,
        "generated_at": timezone.now().isoformat(),
    }


def build_starter_data_package_zip(tenant: Tenant) -> bytes:
    manifest = starter_data_package_manifest(tenant)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README.md", _starter_readme(tenant, manifest))
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        for filename, rows in _starter_csv_rows(tenant).items():
            zf.writestr(filename, _csv_text(rows))
        zf.writestr("starter_pages.json", json.dumps(_starter_pages_payload(tenant), indent=2))
    return buffer.getvalue()


def render_handoff_summary_markdown(tenant: Tenant) -> str:
    package = build_tenant_welcome_package(tenant)
    handoff = package["handoff"]
    lines = [
        f"# Institution Activation Handoff: {tenant.name}",
        "",
        f"- Institution slug: `{tenant.slug}`",
        f"- Status: `{tenant.status}`",
        f"- Activation status: `{handoff.get('handoff_status')}`",
        f"- First admin: `{handoff.get('profile', {}).get('primary_admin_email') or 'not recorded'}`",
        f"- Login URL: `{handoff.get('admin_login_url')}`",
        f"- Master-admin dashboard: `{handoff.get('admin_dashboard_url')}`",
        f"- Master-admin welcome checklist: `{handoff.get('admin_welcome_url')}`",
        f"- Public preview URL: `{handoff.get('public_preview_url')}`",
        f"- Canonical public URL: `{handoff.get('launch', {}).get('canonical_base_url') or handoff.get('public_preview_url')}`",
        "- Password note: `Use the initial password shared by the platform operator. Passwords are never returned in handoff reports.`",
        "",
        "## Master-admin first login",
        "",
    ]
    for step in handoff.get("master_admin", {}).get("first_steps", []):
        lines.append(f"- {step}")
    lines.extend(["", "## First-login checklist", ""])
    for item in package["checklist"]:
        required = "required" if item.get("required") else "optional"
        lines.append(f"- [{item['status']}] {item['title']} ({required}) — {item['detail']}")
    lines.extend(["", "## Handoff steps", ""])
    for step in handoff.get("handoff_steps", []):
        lines.append(f"- [{step.get('status')}] {step.get('title')} — {step.get('detail')}")
    lines.extend(["", "## Launch blockers", ""])
    blockers = handoff.get("launch", {}).get("blockers") or []
    if blockers:
        lines.extend([f"- {blocker}" for blocker in blockers])
    else:
        lines.append("- No launch blockers reported in the handoff summary.")
    lines.extend(["", "## Help cards", ""])
    for card in package["help_cards"]:
        lines.append(f"- {card['title']}: {card['summary']} ({card['action_url']})")
    lines.extend(["", f"Generated at: {package['generated_at']}", ""])
    return "\n".join(lines)


def _starter_readme(tenant: Tenant, manifest: dict[str, Any]) -> str:
    return f"""# Starter Data Package for {tenant.name}

This package contains sample files for first setup. Edit these files locally, then use the relevant dashboard import/upload screens.

Recommended order:
1. departments.csv
2. programmes.csv
3. faculty_staff.csv
4. contact_directory.csv
5. notices.csv
6. starter_pages.json

Package key: {manifest['package_key']}
Generated at: {manifest['generated_at']}
"""


def _starter_csv_rows(tenant: Tenant) -> dict[str, list[dict[str, str]]]:
    short = tenant.short_name or tenant.name[:24]
    return {
        "departments.csv": [
            {"department_name": "Department of Physics", "department_code": "PHY", "department_type": "Teaching Department", "email": "physics@example.edu", "phone": "", "overview": f"{short} physics department overview."},
            {"department_name": "Department of Computer Science", "department_code": "CS", "department_type": "Teaching Department", "email": "cs@example.edu", "phone": "", "overview": f"{short} computer science department overview."},
        ],
        "programmes.csv": [
            {"department_code": "PHY", "programme_name": "B.Sc. Physics", "programme_code": "BSC-PHY", "level": "ug", "duration": "3 years", "mode": "regular"},
            {"department_code": "CS", "programme_name": "B.Sc. Computer Science", "programme_code": "BSC-CS", "level": "ug", "duration": "3 years", "mode": "regular"},
        ],
        "faculty_staff.csv": [
            {"department_code": "PHY", "name": "Sample Faculty One", "designation": "Assistant Professor", "email": "faculty1@example.edu", "mobile": "", "profile_type": "faculty", "qualification": "Ph.D.", "specialization": "Condensed Matter Physics"},
            {"department_code": "CS", "name": "Sample Faculty Two", "designation": "Assistant Professor", "email": "faculty2@example.edu", "mobile": "", "profile_type": "faculty", "qualification": "Ph.D.", "specialization": "Computer Science"},
        ],
        "contact_directory.csv": [
            {"name": "Registrar Office", "designation": "Registrar", "department": "Administration", "phone": tenant.primary_phone or "", "email": tenant.primary_email or "registrar@example.edu"},
            {"name": "Website Cell", "designation": "Website Coordinator", "department": "IT Cell", "phone": "", "email": "website@example.edu"},
        ],
        "notices.csv": [
            {"title": "Welcome to the new official website", "notice_type": "announcement", "audience": "public", "body": "This is a sample announcement. Edit before publishing.", "publish_status": "draft"},
            {"title": "Academic calendar information", "notice_type": "notice", "audience": "student", "body": "Upload the approved academic calendar and publish when final.", "publish_status": "draft"},
        ],
    }


def _csv_text(rows: list[dict[str, str]]) -> str:
    if not rows:
        return ""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def _starter_pages_payload(tenant: Tenant) -> list[dict[str, Any]]:
    return [
        {"title": "About the Institution", "slug": "about", "status": "draft", "sections": ["overview", "vision", "mission"]},
        {"title": "Administration", "slug": "administration", "status": "draft", "sections": ["officers", "statutory bodies"]},
        {"title": "Departments", "slug": "departments", "status": "draft", "sections": ["department list", "school list"]},
        {"title": "Admissions", "slug": "admissions", "status": "draft", "sections": ["programmes", "admission notices", "contact"]},
        {"title": "Contact", "slug": "contact", "status": "draft", "sections": ["address", "email", "phone", "map"]},
    ]


# P11 Part 3: self-service activation request intake.
OPEN_ACTIVATION_STATUSES = {
    TenantActivationRequest.Status.SUBMITTED,
    TenantActivationRequest.Status.NEEDS_REVIEW,
    TenantActivationRequest.Status.SHORTLISTED,
    TenantActivationRequest.Status.APPROVED,
}


def create_activation_request(payload: dict[str, Any], *, request=None) -> dict[str, Any]:
    """Create a public self-service activation request without creating a tenant.

    The raw lookup token is returned once and only its salted hash is stored.
    """

    if not getattr(settings, "SELF_SERVICE_TENANT_SIGNUP_ENABLED", False):
        raise ValueError("Self-service activation requests are not enabled for this deployment.")

    honeypot = str(payload.get("honeypot") or "").strip()
    if honeypot:
        # Return a fake accepted result to avoid giving bots useful feedback.
        return {
            "accepted": True,
            "status": TenantActivationRequest.Status.SUBMITTED,
            "public_reference": "received",
            "message": "Activation request received.",
            "created": False,
        }

    email = _normalize_email(payload.get("contact_email"))
    contact_hash = _hash_identifier(email, salt=getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", settings.SECRET_KEY))
    preferred_slug = slugify(payload.get("preferred_slug") or payload.get("institution_name") or "")[:100]
    reference = _activation_reference()
    token = secrets.token_urlsafe(24)
    token_hash = _hash_identifier(token, salt=getattr(settings, "TENANT_ACTIVATION_STATUS_TOKEN_SALT", settings.SECRET_KEY))
    duplicate_exists = TenantActivationRequest.objects.filter(
        contact_email_hash=contact_hash,
        status__in=OPEN_ACTIVATION_STATUSES,
    ).exists()
    slug_conflict = bool(preferred_slug and Tenant.objects.filter(slug=preferred_slug).exists())
    status_value = TenantActivationRequest.Status.NEEDS_REVIEW if duplicate_exists or slug_conflict else TenantActivationRequest.Status.SUBMITTED
    meta = {
        "duplicate_open_contact": duplicate_exists,
        "preferred_slug_conflict": slug_conflict,
        "request_path": getattr(request, "path", "") if request is not None else "",
    }
    activation = TenantActivationRequest.objects.create(
        public_reference=reference,
        status=status_value,
        source_channel=TenantActivationRequest.SourceChannel.SELF_SERVICE,
        institution_name=str(payload.get("institution_name") or "").strip(),
        institution_type=payload.get("institution_type") or Tenant.InstitutionType.COLLEGE,
        preferred_slug=preferred_slug,
        website_url=str(payload.get("website_url") or "").strip(),
        city=str(payload.get("city") or "").strip(),
        state=str(payload.get("state") or "").strip(),
        country=str(payload.get("country") or "India").strip() or "India",
        contact_name=str(payload.get("contact_name") or "").strip(),
        contact_designation=str(payload.get("contact_designation") or "").strip(),
        contact_email=email,
        contact_email_hash=contact_hash,
        contact_phone=str(payload.get("contact_phone") or "").strip(),
        requested_plan_code=str(payload.get("requested_plan_code") or "").strip(),
        onboarding_mode=TenantOnboardingProfile.OnboardingMode.SELF_SERVICE,
        wizard_preset_key=payload.get("wizard_preset_key") or getattr(settings, "TENANT_ONBOARDING_DEFAULT_WIZARD_PRESET", "state_university_complete"),
        design_preset_key=payload.get("design_preset_key") or getattr(settings, "TENANT_ONBOARDING_DEFAULT_DESIGN_PRESET", "university_classic"),
        target_launch_date=payload.get("target_launch_date"),
        message=str(payload.get("message") or "").strip(),
        consent_contact=bool(payload.get("consent_contact")),
        consent_terms=bool(payload.get("consent_terms")),
        requester_ip_hash=_request_ip_hash(request),
        user_agent_hash=_request_user_agent_hash(request),
        status_lookup_token_hash=token_hash,
        metadata=meta,
    )
    record(
        "tenant.activation_request.submitted",
        tenant=None,
        actor=None,
        obj=activation,
        after=_activation_request_audit_payload(activation),
        request=request,
    )
    return {
        "accepted": True,
        "created": True,
        "public_reference": activation.public_reference,
        "status": activation.status,
        "status_lookup_token": token,
        "message": "Activation request received. Keep the reference and lookup token to check status.",
        "request": activation_request_payload(activation, include_private=False),
    }


def activation_request_payload(item: TenantActivationRequest, *, include_private: bool = False) -> dict[str, Any]:
    data = {
        "id": str(item.id) if include_private else None,
        "public_reference": item.public_reference,
        "status": item.status,
        "priority": item.priority if include_private else None,
        "source_channel": item.source_channel,
        "institution_name": item.institution_name,
        "institution_type": item.institution_type,
        "preferred_slug": item.preferred_slug,
        "website_url": item.website_url if include_private else "",
        "city": item.city,
        "state": item.state,
        "country": item.country,
        "contact_name": item.contact_name if include_private else _mask_name(item.contact_name),
        "contact_designation": item.contact_designation if include_private else "",
        "contact_email": item.contact_email if include_private else _mask_email(item.contact_email),
        "contact_phone": item.contact_phone if include_private else "",
        "requested_plan_code": item.requested_plan_code,
        "onboarding_mode": item.onboarding_mode,
        "wizard_preset_key": item.wizard_preset_key,
        "design_preset_key": item.design_preset_key,
        "target_launch_date": item.target_launch_date.isoformat() if item.target_launch_date else None,
        "message": item.message if include_private else "",
        "consent_contact": item.consent_contact if include_private else None,
        "consent_terms": item.consent_terms if include_private else None,
        "review_notes": item.review_notes if include_private else _public_review_note(item),
        "platform_notes": item.platform_notes if include_private else "",
        "reviewed_by_email": item.reviewed_by_email if include_private else "",
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
        "converted_tenant": _tenant_payload(item.converted_tenant) if item.converted_tenant_id else None,
        "converted_at": item.converted_at.isoformat() if item.converted_at else None,
        "metadata": item.metadata if include_private else {},
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }
    if not include_private:
        data = {key: value for key, value in data.items() if value is not None}
    return data


def get_activation_request_public_status(*, public_reference: str, lookup_token: str) -> dict[str, Any]:
    token_hash = _hash_identifier(lookup_token, salt=getattr(settings, "TENANT_ACTIVATION_STATUS_TOKEN_SALT", settings.SECRET_KEY))
    item = TenantActivationRequest.objects.filter(
        public_reference=str(public_reference or "").strip(),
        status_lookup_token_hash=token_hash,
    ).first()
    if item is None:
        raise ValueError("Activation request reference or lookup token is invalid.")
    return activation_request_payload(item, include_private=False)


def platform_activation_request_overview(*, status_filter: str = "", limit: int = 100) -> dict[str, Any]:
    qs = TenantActivationRequest.objects.order_by("-created_at")
    if status_filter:
        qs = qs.filter(status=status_filter)
    rows = [activation_request_payload(item, include_private=True) for item in qs[:limit]]
    status_counts = dict(
        TenantActivationRequest.objects.values("status").annotate(count=Count("id")).values_list("status", "count")
    )
    open_count = TenantActivationRequest.objects.filter(status__in=OPEN_ACTIVATION_STATUSES).count()
    return {
        "summary": {
            "total": TenantActivationRequest.objects.count(),
            "open": open_count,
            "submitted": status_counts.get(TenantActivationRequest.Status.SUBMITTED, 0),
            "needs_review": status_counts.get(TenantActivationRequest.Status.NEEDS_REVIEW, 0),
            "shortlisted": status_counts.get(TenantActivationRequest.Status.SHORTLISTED, 0),
            "approved": status_counts.get(TenantActivationRequest.Status.APPROVED, 0),
            "converted": status_counts.get(TenantActivationRequest.Status.CONVERTED, 0),
            "rejected": status_counts.get(TenantActivationRequest.Status.REJECTED, 0),
        },
        "status_counts": status_counts,
        "requests": rows,
        "generated_at": timezone.now().isoformat(),
    }


@transaction.atomic
def update_activation_request_lifecycle(item: TenantActivationRequest, *, action: str, actor=None, notes: str = "", tenant_slug: str = "") -> dict[str, Any]:
    before = _activation_request_audit_payload(item)
    action = str(action or "").strip().lower()
    now = timezone.now()
    if action == "mark_review":
        item.status = TenantActivationRequest.Status.NEEDS_REVIEW
    elif action == "shortlist":
        item.status = TenantActivationRequest.Status.SHORTLISTED
    elif action == "approve":
        item.status = TenantActivationRequest.Status.APPROVED
    elif action == "reject":
        item.status = TenantActivationRequest.Status.REJECTED
    elif action == "duplicate":
        item.status = TenantActivationRequest.Status.DUPLICATE
    elif action == "spam":
        item.status = TenantActivationRequest.Status.SPAM
    elif action == "link_tenant":
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            raise ValueError("A valid tenant_slug is required to link an activation request.")
        item.converted_tenant = tenant
        item.converted_at = now
        item.status = TenantActivationRequest.Status.CONVERTED
        ensure_onboarding_profile(
            tenant,
            defaults={
                "onboarding_mode": TenantOnboardingProfile.OnboardingMode.SELF_SERVICE,
                "requested_by_name": item.contact_name,
                "requested_by_email": item.contact_email,
                "requested_by_phone": item.contact_phone,
                "wizard_preset_key": item.wizard_preset_key,
                "design_preset_key": item.design_preset_key,
                "target_launch_date": item.target_launch_date,
            },
        )
    else:
        raise ValueError("Unsupported activation request action.")
    if notes:
        item.review_notes = notes if not item.review_notes else f"{item.review_notes}\n\n{timezone.now().isoformat()} — {notes}"
    if actor is not None and getattr(actor, "is_authenticated", False):
        item.reviewed_by_email = getattr(actor, "email", "") or item.reviewed_by_email
    item.reviewed_at = now
    item.save()
    record(
        f"tenant.activation_request.{action}",
        tenant=item.converted_tenant,
        actor=actor,
        obj=item,
        before=before,
        after=_activation_request_audit_payload(item),
    )
    return activation_request_payload(item, include_private=True)


def activation_request_intake_summary() -> dict[str, Any]:
    return {
        "enabled": bool(getattr(settings, "SELF_SERVICE_TENANT_SIGNUP_ENABLED", False)),
        "review_required": bool(getattr(settings, "TENANT_ONBOARDING_REQUIRE_PLATFORM_REVIEW", True)),
        "default_wizard_preset": getattr(settings, "TENANT_ONBOARDING_DEFAULT_WIZARD_PRESET", "state_university_complete"),
        "default_design_preset": getattr(settings, "TENANT_ONBOARDING_DEFAULT_DESIGN_PRESET", "university_classic"),
        "status_lookup": "reference_and_one_time_token_hash",
        "creates_tenant_automatically": False,
    }


def _activation_reference() -> str:
    for _ in range(20):
        value = f"ACT-{timezone.now().strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"
        if not TenantActivationRequest.objects.filter(public_reference=value).exists():
            return value
    return f"ACT-{secrets.token_urlsafe(10).replace('-', '').replace('_', '')[:12].upper()}"


def _hash_identifier(value: str | None, *, salt: str | None = None) -> str:
    try:
        from apps.security.services import hash_identifier

        return hash_identifier(value, salt=salt)
    except Exception:  # pragma: no cover - security app exists in production tree, fallback keeps source portable.
        import hashlib

        normalized = (value or "").strip().lower()
        return hashlib.sha256(f"{salt or settings.SECRET_KEY}:{normalized}".encode("utf-8")).hexdigest()


def _normalize_email(value: str | None) -> str:
    return (value or "").strip().lower()


def _request_ip_hash(request) -> str:
    if request is None:
        return ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    ip = forwarded or request.META.get("REMOTE_ADDR", "")
    return _hash_identifier(ip, salt=getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", settings.SECRET_KEY)) if ip else ""


def _request_user_agent_hash(request) -> str:
    if request is None:
        return ""
    ua = request.META.get("HTTP_USER_AGENT", "")
    return _hash_identifier(ua, salt=getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", settings.SECRET_KEY)) if ua else ""


def _mask_email(email: str) -> str:
    if not email or "@" not in email:
        return ""
    name, domain = email.split("@", 1)
    if len(name) <= 2:
        masked = name[:1] + "*"
    else:
        masked = f"{name[:2]}***"
    return f"{masked}@{domain}"


def _mask_name(name: str) -> str:
    parts = [part for part in str(name or "").split() if part]
    if not parts:
        return ""
    return f"{parts[0]} {' '.join('*' * len(part) for part in parts[1:])}".strip()


def _public_review_note(item: TenantActivationRequest) -> str:
    if item.status == TenantActivationRequest.Status.APPROVED:
        return "Approved by platform team. A platform representative will complete onboarding next."
    if item.status == TenantActivationRequest.Status.REJECTED:
        return "Reviewed by platform team. Contact support for more information."
    if item.status == TenantActivationRequest.Status.CONVERTED:
        return "Converted to an institution onboarding record."
    if item.status == TenantActivationRequest.Status.NEEDS_REVIEW:
        return "Queued for platform review."
    return "Request received."


def _activation_request_audit_payload(item: TenantActivationRequest) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "public_reference": item.public_reference,
        "status": item.status,
        "institution_name": item.institution_name,
        "preferred_slug": item.preferred_slug,
        "contact_email_hash": item.contact_email_hash,
        "reviewed_by_email": item.reviewed_by_email,
        "converted_tenant": item.converted_tenant.slug if item.converted_tenant_id else "",
    }
