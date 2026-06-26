from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.db import transaction

from apps.tenants.models import Tenant, TenantSettings

from .academic_features import (
    ACADEMIC_FEATURES,
    FEATURE_BY_KEY,
    academic_feature_catalog_payload,
    feature_selection_preview,
    generate_academic_website_features,
)
from .models import HomepageSection, WebsiteTemplatePreset
from .demo_blueprint_generator import apply_demo_blueprint_to_tenant
from .demo_blueprints import (
    DEMO_WEBSITE_BLUEPRINTS,
    demo_blueprint_catalog_payload,
    get_demo_blueprint,
    recommended_demo_blueprint_key,
)
from .sample_guidance import sample_website_guidance
from .services import (
    apply_preset_to_tenant,
    DEFAULT_TEMPLATE_PRESETS,
    ensure_system_presets,
    ensure_website_config,
    website_config_or_defaults,
    preset_preview_payload,
    website_onboarding_checklist,
    website_publish_readiness,
)


STARTER_MODE_BLANK = "blank"
STARTER_MODE_SAMPLE = "sample"
STARTER_MODES = (STARTER_MODE_BLANK, STARTER_MODE_SAMPLE)


def _starter_mode_payload() -> list[dict[str, Any]]:
    return [
        {
            "key": STARTER_MODE_SAMPLE,
            "name": "Edit a complete sample website",
            "description": "Create a realistic public HEI website with pages, notices, documents, gallery, contact directory, disclosures and informational admissions content. Everything remains editable.",
            "recommended": True,
        },
        {
            "key": STARTER_MODE_BLANK,
            "name": "Create my own website",
            "description": "Start with the selected design preset, selected public pages and homepage blocks only. Useful when the institution wants to enter content from scratch.",
            "recommended": False,
        },
    ]


def _normalise_starter_mode(value: str | None) -> str:
    mode = str(value or STARTER_MODE_BLANK).strip().lower()
    return mode if mode in STARTER_MODES else STARTER_MODE_BLANK


def _valid_demo_blueprint_key(value: str | None) -> bool:
    cleaned = str(value or "").strip()
    return not cleaned or cleaned in DEMO_WEBSITE_BLUEPRINTS


@dataclass(frozen=True)
class WizardPreset:
    key: str
    name: str
    institution_type: str
    description: str
    design_preset_key: str
    feature_keys: tuple[str, ...]
    homepage_section_keys: tuple[str, ...]
    languages: tuple[str, ...]
    default_language: str = "en"
    audience: str = "Public university website"

    def as_dict(self, tenant: Tenant | None = None) -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.name,
            "institution_type": self.institution_type,
            "description": self.description,
            "design_preset_key": self.design_preset_key,
            "feature_keys": list(self.feature_keys),
            "homepage_section_keys": list(self.homepage_section_keys),
            "languages": list(self.languages),
            "default_language": self.default_language,
            "audience": self.audience,
            "feature_count": len(self.feature_keys),
            "existing_feature_count": _existing_feature_count(tenant, self.feature_keys) if tenant else 0,
        }


CORE_FEATURES = (
    "about_institution",
    "authorities",
    "governance_bodies",
    "organogram",
    "contact_directory",
    "schools_departments_centres",
    "academic_programmes",
    "academic_calendar",
    "admission_information",
    "examination_information",
    "student_grievance",
    "anti_ragging",
    "ugc_public_self_disclosure",
    "iqac",
    "rti",
    "notice_board",
    "news_events",
    "gallery",
    "site_search",
    "sitemap",
    "quick_links",
    "accessibility_language",
    "feedback_helpdesk",
)

STATE_UNIVERSITY_FEATURES = CORE_FEATURES + (
    "act_statutes_moa",
    "institutional_development_plan",
    "constituent_units",
    "administrative_offices",
    "syllabus_curriculum",
    "prospectus_fee_structure",
    "scholarships",
    "library",
    "hostel",
    "placement_cell",
    "research_development_cell",
    "mou_collaboration",
    "annual_reports_accounts",
    "mandatory_committees",
    "approvals_recognitions",
    "recruitment",
    "tenders_procurement",
    "downloads",
    "newsletter_press",
)

COLLEGE_FEATURES = CORE_FEATURES + (
    "syllabus_curriculum",
    "prospectus_fee_structure",
    "scholarships",
    "library",
    "sports_facilities",
    "ncc_nss",
    "placement_cell",
    "mandatory_committees",
    "downloads",
)

RESEARCH_FEATURES = STATE_UNIVERSITY_FEATURES + (
    "publications_patents",
    "central_facilities",
    "incubation_startup",
)

WIZARD_PRESETS: tuple[WizardPreset, ...] = (
    WizardPreset(
        key="state_university_complete",
        name="State university complete website",
        institution_type="university",
        description="Broad structure for a state university with statutory, academic, student, research, disclosure, notices, tender, recruitment, and public utility pages.",
        design_preset_key="university_classic",
        feature_keys=STATE_UNIVERSITY_FEATURES,
        homepage_section_keys=("hero", "notice_ticker", "quick_links", "vc_message", "statistics", "departments_grid", "programs_grid", "news_events", "gallery_strip", "accreditation_badges"),
        languages=("en", "hi"),
        audience="State university / affiliating university",
    ),
    WizardPreset(
        key="affiliated_college_essential",
        name="Affiliated college essential website",
        institution_type="affiliated_college",
        description="Simpler college website with institution profile, departments, programmes, admission, exam, committees, student services, notices, gallery, and contact information.",
        design_preset_key="minimal_college",
        feature_keys=COLLEGE_FEATURES,
        homepage_section_keys=("hero", "notice_ticker", "quick_links", "principal_message", "departments_grid", "programs_grid", "news_events", "gallery_strip"),
        languages=("en", "hi"),
        audience="Affiliated or autonomous college",
    ),
    WizardPreset(
        key="research_university",
        name="Research university / institute website",
        institution_type="university",
        description="Adds research projects, publications, patents, MoUs, incubation, central facilities, and research highlights to the standard compliance website.",
        design_preset_key="research_university",
        feature_keys=RESEARCH_FEATURES,
        homepage_section_keys=("hero", "notice_ticker", "quick_links", "vc_message", "statistics", "research_highlights", "departments_grid", "news_events", "gallery_strip"),
        languages=("en",),
        audience="Research-focused university or institute",
    ),
    WizardPreset(
        key="hindi_bilingual_university",
        name="Hindi-English bilingual university website",
        institution_type="university",
        description="Bilingual-ready structure for Indian public universities where Hindi labels and public communication are important from day one.",
        design_preset_key="hindi_state_university",
        feature_keys=STATE_UNIVERSITY_FEATURES,
        homepage_section_keys=("hero", "notice_ticker", "quick_links", "vc_message", "statistics", "departments_grid", "news_events", "gallery_strip"),
        languages=("hi", "en"),
        default_language="hi",
        audience="Hindi-first state university",
    ),
)

HOMEPAGE_SECTION_CATALOG: tuple[dict[str, Any], ...] = (
    {"key": "hero", "name": "Hero banner", "description": "Main identity banner with institution name, tagline, and action links.", "source": "design_preset", "recommended": True},
    {"key": "notice_ticker", "name": "Latest notices ticker", "description": "Fast public strip for urgent notices, circulars, admission and examination updates.", "source": "design_preset", "recommended": True},
    {"key": "quick_links", "name": "Quick links", "description": "Shortcut cards for admissions, exams, syllabus, student services, RTI, grievance, and contact.", "source": "design_preset", "recommended": True},
    {"key": "vc_message", "name": "Head of institution message", "description": "Vice-Chancellor / Principal profile or message block.", "source": "academic_feature", "recommended": True},
    {"key": "principal_message", "name": "Principal message", "description": "College principal message block.", "source": "academic_feature", "recommended": False},
    {"key": "statistics", "name": "Institution statistics", "description": "Programmes, departments, faculty, students, research, and achievements counters.", "source": "design_preset", "recommended": True},
    {"key": "departments_grid", "name": "Departments / schools grid", "description": "Auto-linked grid of departments, schools, centres, and faculties.", "source": "academic_feature", "recommended": True},
    {"key": "programs_grid", "name": "Programmes grid", "description": "Public cards for programmes, courses, syllabus and academic structure.", "source": "academic_feature", "recommended": True},
    {"key": "admission_panel", "name": "Admission panel", "description": "Admission links, fee structure, prospectus, eligibility and important dates.", "source": "academic_feature", "recommended": True},
    {"key": "exam_panel", "name": "Examination panel", "description": "Timetable, results, forms, ordinances and examination help links.", "source": "academic_feature", "recommended": True},
    {"key": "research_highlights", "name": "Research highlights", "description": "Projects, publications, patents, MoUs, incubation and research facilities.", "source": "academic_feature", "recommended": False},
    {"key": "news_events", "name": "News and events", "description": "Recent events, seminars, workshops and institutional achievements.", "source": "academic_feature", "recommended": True},
    {"key": "gallery_strip", "name": "Gallery strip", "description": "Homepage gallery preview with event and campus photographs.", "source": "design_preset", "recommended": True},
    {"key": "accreditation_badges", "name": "Accreditation badges", "description": "NAAC/NIRF/IQAC/approval badges and compliance links.", "source": "design_preset", "recommended": True},
)


def _preset_by_key(key: str | None) -> WizardPreset:
    if key:
        for preset in WIZARD_PRESETS:
            if preset.key == key:
                return preset
    return WIZARD_PRESETS[0]


def _existing_feature_count(tenant: Tenant | None, feature_keys: tuple[str, ...] | list[str]) -> int:
    if tenant is None:
        return 0
    slugs = [FEATURE_BY_KEY[key].slug for key in feature_keys if key in FEATURE_BY_KEY]
    from apps.public_site.models import PublicPage

    return PublicPage.objects.for_tenant(tenant).filter(slug__in=slugs).count()


def _design_preset_catalog_payload() -> list[dict[str, Any]]:
    """Return setup design presets without seeding from a read endpoint."""

    rows = list(WebsiteTemplatePreset.objects.filter(is_active=True).order_by("institution_type", "name"))
    if rows:
        return [
            {
                "key": preset.key,
                "name": preset.name,
                "institution_type": preset.institution_type,
                "description": preset.description,
            }
            for preset in rows
        ]
    return [
        {
            "key": row["key"],
            "name": row["name"],
            "institution_type": row["institution_type"],
            "description": row.get("description", ""),
        }
        for row in sorted(DEFAULT_TEMPLATE_PRESETS, key=lambda item: (item.get("institution_type", ""), item.get("name", "")))
    ]


def _setup_state_payload(tenant: Tenant, config) -> dict[str, Any]:
    from apps.public_site.models import PublicNavigationItem, PublicPage

    pages = PublicPage.objects.for_tenant(tenant)
    homepage_sections = HomepageSection.objects.for_tenant(tenant)
    navigation_roots = PublicNavigationItem.objects.for_tenant(tenant).filter(parent__isnull=True, is_active=True)
    applied = bool(config.default_template_key and homepage_sections.exists() and navigation_roots.exists())
    return {
        "applied": applied,
        "status": "applied" if applied else "not_started",
        "dashboard_url": "/dashboard/website",
        "setup_url": "/dashboard/website/setup",
        "public_preview_url": f"/{tenant.slug}",
        "counts": {
            "pages": pages.count(),
            "published_pages": pages.filter(status="published").count(),
            "draft_pages": pages.exclude(status="published").count(),
            "homepage_sections": homepage_sections.count(),
            "active_homepage_sections": homepage_sections.filter(is_active=True).count(),
            "navigation_roots": navigation_roots.count(),
        },
    }


def setup_wizard_catalog_payload(tenant: Tenant) -> dict[str, Any]:
    # Read-only: local setup/seed commands and explicit onboarding/apply POSTs
    # create records. Opening Start Website must not silently seed or mutate.
    config = website_config_or_defaults(tenant)
    settings = TenantSettings.objects.filter(tenant=tenant).first()
    settings_default_language = settings.default_language if settings else "en"
    settings_languages = settings.supported_languages if settings else ["en", "hi"]
    presets = []
    for preset in WIZARD_PRESETS:
        payload = preset.as_dict(tenant)
        payload["selected"] = preset.design_preset_key == config.default_template_key
        presets.append(payload)

    return {
        "tenant": {
            "slug": tenant.slug,
            "name": tenant.name,
            "short_name": tenant.short_name,
            "institution_type": tenant.institution_type,
            "status": tenant.status,
            "primary_email": tenant.primary_email,
            "primary_phone": tenant.primary_phone,
            "address": tenant.address,
            "city": tenant.city,
            "state": tenant.state,
            "country": tenant.country,
        },
        "current_config": {
            "site_title": config.site_title,
            "tagline": config.tagline,
            "default_template_key": config.default_template_key,
            "homepage_template_key": config.homepage_template_key,
            "default_language": config.default_language or settings_default_language or "en",
            "enabled_languages": config.enabled_languages or settings_languages or ["en", "hi"],
            "enable_language_switch": config.enable_language_switch,
            "enable_search": config.enable_search,
            "enable_accessibility_toolbar": config.enable_accessibility_toolbar,
            "enable_notice_ticker": config.enable_notice_ticker,
            "enable_breadcrumbs": config.enable_breadcrumbs,
        },
        "setup_state": _setup_state_payload(tenant, config),
        "wizard_presets": presets,
        "design_presets": _design_preset_catalog_payload(),
        "homepage_sections": list(HOMEPAGE_SECTION_CATALOG),
        "academic_feature_catalog": academic_feature_catalog_payload(tenant),
        "starter_modes": _starter_mode_payload(),
        "demo_blueprints": demo_blueprint_catalog_payload(),
        "recommended_demo_blueprint": get_demo_blueprint(recommended_demo_blueprint_key(tenant.institution_type)).summary_payload(),
        "recommended": WIZARD_PRESETS[0].as_dict(tenant),
        "onboarding": website_onboarding_checklist(tenant, mutate=False),
        "publish_readiness": website_publish_readiness(tenant, mutate=False),
        "sample_content_guidance": sample_website_guidance(tenant),
    }


def _normalise_languages(default_language: str, enabled_languages: list[str]) -> tuple[str, list[str]]:
    cleaned = []
    for language in enabled_languages or []:
        value = str(language).strip().lower()
        if value and value not in cleaned:
            cleaned.append(value)
    default = (default_language or cleaned[0] if cleaned else "en").strip().lower()
    if default not in cleaned:
        cleaned.insert(0, default)
    return default, cleaned


def setup_wizard_plan(tenant: Tenant, payload: dict[str, Any], *, dry_run: bool = True) -> dict[str, Any]:
    preset = _preset_by_key(payload.get("wizard_preset_key"))
    selected_features = payload.get("feature_keys") or list(preset.feature_keys)
    selected_sections = payload.get("homepage_section_keys") or list(preset.homepage_section_keys)
    design_preset_key = payload.get("design_preset_key") or preset.design_preset_key
    feature_preview = feature_selection_preview(tenant, selected_features)
    invalid_features = [key for key in selected_features if key not in FEATURE_BY_KEY]
    known_section_keys = {section["key"] for section in HOMEPAGE_SECTION_CATALOG}
    invalid_sections = [key for key in selected_sections if key not in known_section_keys]
    existing_sections = set(HomepageSection.objects.for_tenant(tenant).values_list("section_key", flat=True))

    try:
        preset_preview = preset_preview_payload(tenant, design_preset_key)
        valid_design_preset = True
    except Exception:
        preset_preview = None
        valid_design_preset = False

    create_navigation = bool(payload.get("create_navigation", True))
    create_homepage_sections = bool(payload.get("create_homepage_sections", True))
    apply_design_preset = bool(payload.get("apply_design_preset", True))
    publish_pages = bool(payload.get("publish_pages", False))
    starter_mode = _normalise_starter_mode(payload.get("starter_mode"))
    demo_blueprint_key = str(payload.get("demo_blueprint_key") or recommended_demo_blueprint_key(tenant.institution_type)).strip()
    demo_blueprint_valid = _valid_demo_blueprint_key(demo_blueprint_key)
    demo_blueprint = get_demo_blueprint(demo_blueprint_key)
    demo_blueprint_result = None
    if starter_mode == STARTER_MODE_SAMPLE and demo_blueprint_valid:
        demo_blueprint_result = apply_demo_blueprint_to_tenant(
            tenant,
            demo_blueprint.key,
            actor=None,
            force_update_existing=bool(payload.get("force_update_existing", False)),
            dry_run=True,
            use_tenant_identity=True,
        ).as_dict()

    return {
        "dry_run": dry_run,
        "wizard_preset": preset.as_dict(tenant),
        "design_preset_key": design_preset_key,
        "valid_design_preset": valid_design_preset,
        "starter": {
            "mode": starter_mode,
            "demo_blueprint_key": demo_blueprint.key,
            "demo_blueprint_valid": demo_blueprint_valid,
            "demo_blueprint": demo_blueprint.summary_payload(),
            "demo_blueprint_result": demo_blueprint_result,
        },
        "site_identity": {
            "site_title": payload.get("site_title") or tenant.name,
            "tagline": payload.get("tagline") or tenant.short_name or "",
            "default_language": payload.get("default_language") or preset.default_language,
            "enabled_languages": payload.get("enabled_languages") or list(preset.languages),
        },
        "selected": {
            "feature_keys": selected_features,
            "homepage_section_keys": selected_sections,
            "feature_count": len(selected_features),
            "homepage_section_count": len(selected_sections),
            "invalid_feature_keys": invalid_features,
            "invalid_homepage_section_keys": invalid_sections,
        },
        "actions": {
            "apply_design_preset": apply_design_preset,
            "create_pages": True,
            "create_navigation": create_navigation,
            "create_homepage_sections": create_homepage_sections,
            "publish_pages": publish_pages,
            "force_update_existing": bool(payload.get("force_update_existing", False)),
        },
        "planned_records": {
            "design_navigation": len(preset_preview.get("navigation", [])) if preset_preview else 0,
            "design_homepage_sections": len(preset_preview.get("homepage_sections", [])) if preset_preview else 0,
            "academic_feature_pages": feature_preview["selected_count"],
            "academic_feature_homepage_sections": len([key for key in selected_features if FEATURE_BY_KEY.get(key) and FEATURE_BY_KEY[key].homepage_section_type]),
            "selected_homepage_sections": len(selected_sections),
            "new_selected_homepage_sections": len([key for key in selected_sections if key not in existing_sections]),
            "sample_website_records": sum((demo_blueprint_result or {}).get("created", {}).values()) if demo_blueprint_result else 0,
            "sample_pages": (demo_blueprint_result or {}).get("created", {}).get("pages", 0) if demo_blueprint_result else 0,
            "sample_documents": (demo_blueprint_result or {}).get("created", {}).get("documents", 0) if demo_blueprint_result else 0,
            "sample_gallery_images": (demo_blueprint_result or {}).get("created", {}).get("gallery_images", 0) if demo_blueprint_result else 0,
        },
        "feature_preview": feature_preview,
        "preset_preview": preset_preview,
        "warnings": _setup_wizard_warnings(payload, valid_design_preset, invalid_features, invalid_sections, starter_mode, demo_blueprint_valid),
    }


def _setup_wizard_warnings(
    payload: dict[str, Any],
    valid_design_preset: bool,
    invalid_features: list[str],
    invalid_sections: list[str],
    starter_mode: str,
    demo_blueprint_valid: bool,
) -> list[str]:
    warnings: list[str] = []
    if not valid_design_preset:
        warnings.append("Selected design preset is not available.")
    if invalid_features:
        warnings.append("Some selected academic features are not recognised: " + ", ".join(invalid_features))
    if invalid_sections:
        warnings.append("Some selected homepage sections are not recognised: " + ", ".join(invalid_sections))
    if starter_mode == STARTER_MODE_SAMPLE and not demo_blueprint_valid:
        warnings.append("Selected demo blueprint is not available.")
    if starter_mode == STARTER_MODE_SAMPLE:
        warnings.append("Complete sample website mode creates published sample public content. Review and edit every sample item before launch.")
    if payload.get("publish_pages"):
        warnings.append("Publishing generated pages immediately is not recommended unless content has already been verified.")
    return warnings


@dataclass
class SetupWizardApplyResult:
    wizard_preset_key: str
    dry_run: bool = False
    updated: dict[str, int] = field(default_factory=lambda: {"tenant": 0, "settings": 0, "website_config": 0})
    preset_result: dict[str, Any] | None = None
    feature_result: dict[str, Any] | None = None
    demo_blueprint_result: dict[str, Any] | None = None
    selected_homepage_sections: dict[str, int] = field(default_factory=lambda: {"activated": 0, "missing": 0})
    warnings: list[str] = field(default_factory=list)
    next_actions: list[dict[str, str]] = field(default_factory=list)
    public_preview_url: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "wizard_preset_key": self.wizard_preset_key,
            "dry_run": self.dry_run,
            "updated": self.updated,
            "preset_result": self.preset_result,
            "feature_result": self.feature_result,
            "demo_blueprint_result": self.demo_blueprint_result,
            "selected_homepage_sections": self.selected_homepage_sections,
            "warnings": self.warnings,
            "next_actions": self.next_actions,
            "public_preview_url": self.public_preview_url,
        }


@transaction.atomic
def apply_setup_wizard(tenant: Tenant, payload: dict[str, Any], *, actor=None, dry_run: bool = False) -> SetupWizardApplyResult:
    plan = setup_wizard_plan(tenant, payload, dry_run=dry_run)
    preset = _preset_by_key(payload.get("wizard_preset_key"))
    result = SetupWizardApplyResult(wizard_preset_key=preset.key, dry_run=dry_run, warnings=list(plan["warnings"]), public_preview_url=f"/{tenant.slug}")
    if dry_run:
        result.next_actions = _next_actions_after_wizard(tenant)
        return result

    if (
        plan["selected"]["invalid_feature_keys"]
        or plan["selected"]["invalid_homepage_section_keys"]
        or not plan["valid_design_preset"]
        or (plan["starter"]["mode"] == STARTER_MODE_SAMPLE and not plan["starter"]["demo_blueprint_valid"])
    ):
        result.warnings.append("Wizard was not applied because the submitted selection contains invalid values.")
        return result

    site_title = str(payload.get("site_title") or tenant.name).strip()
    tagline = str(payload.get("tagline") or tenant.short_name or "").strip()
    default_language, enabled_languages = _normalise_languages(
        str(payload.get("default_language") or preset.default_language),
        payload.get("enabled_languages") or list(preset.languages),
    )

    tenant_fields: list[str] = []
    institution_type = payload.get("institution_type")
    if institution_type and institution_type != tenant.institution_type:
        tenant.institution_type = institution_type
        tenant_fields.append("institution_type")
    if payload.get("primary_email") is not None:
        tenant.primary_email = str(payload.get("primary_email") or "")
        tenant_fields.append("primary_email")
    if payload.get("primary_phone") is not None:
        tenant.primary_phone = str(payload.get("primary_phone") or "")
        tenant_fields.append("primary_phone")
    if payload.get("city") is not None:
        tenant.city = str(payload.get("city") or "")
        tenant_fields.append("city")
    if payload.get("state") is not None:
        tenant.state = str(payload.get("state") or "")
        tenant_fields.append("state")
    if payload.get("address") is not None:
        tenant.address = str(payload.get("address") or "")
        tenant_fields.append("address")
    if tenant.status == Tenant.Status.ONBOARDING and payload.get("mark_active", True):
        tenant.status = Tenant.Status.ACTIVE
        tenant_fields.append("status")
    if tenant_fields:
        tenant_fields.append("updated_at")
        tenant.save(update_fields=sorted(set(tenant_fields)))
        result.updated["tenant"] = 1

    settings, _ = TenantSettings.objects.get_or_create(tenant=tenant)
    settings.default_language = default_language
    settings.supported_languages = enabled_languages
    settings.search_enabled = bool(payload.get("enable_search", True))
    settings.public_site_enabled = True
    settings.save(update_fields=["default_language", "supported_languages", "search_enabled", "public_site_enabled", "updated_at"])
    result.updated["settings"] = 1

    config = ensure_website_config(tenant)
    config.site_title = site_title
    config.tagline = tagline
    config.default_template_key = plan["design_preset_key"]
    config.homepage_template_key = config.homepage_template_key or "classic_homepage"
    config.default_language = default_language
    config.enabled_languages = enabled_languages
    config.enable_language_switch = bool(payload.get("enable_language_switch", len(enabled_languages) > 1))
    config.enable_search = bool(payload.get("enable_search", True))
    config.enable_accessibility_toolbar = bool(payload.get("enable_accessibility_toolbar", True))
    config.enable_notice_ticker = bool(payload.get("enable_notice_ticker", True))
    config.enable_breadcrumbs = bool(payload.get("enable_breadcrumbs", True))
    config.homepage_meta_title = payload.get("homepage_meta_title") or site_title
    config.homepage_meta_description = payload.get("homepage_meta_description") or tagline or tenant.address
    config.save()
    result.updated["website_config"] = 1

    if plan["starter"]["mode"] == STARTER_MODE_SAMPLE:
        demo_result = apply_demo_blueprint_to_tenant(
            tenant,
            plan["starter"]["demo_blueprint_key"],
            actor=actor,
            force_update_existing=plan["actions"]["force_update_existing"],
            dry_run=False,
            use_tenant_identity=True,
        )
        result.demo_blueprint_result = demo_result.as_dict()
        result.next_actions = _next_actions_after_wizard(tenant)
        result.public_preview_url = demo_result.public_preview_url or f"/{tenant.slug}"
        return result

    if plan["actions"]["apply_design_preset"]:
        preset_result = apply_preset_to_tenant(
            tenant,
            plan["design_preset_key"],
            force_update_existing=plan["actions"]["force_update_existing"],
        )
        result.preset_result = preset_result.as_dict()

    feature_result = generate_academic_website_features(
        tenant,
        plan["selected"]["feature_keys"],
        actor=actor,
        publish_pages=plan["actions"]["publish_pages"],
        create_navigation=plan["actions"]["create_navigation"],
        create_homepage_sections=plan["actions"]["create_homepage_sections"],
        force_update_existing=plan["actions"]["force_update_existing"],
        dry_run=False,
    )
    result.feature_result = feature_result.as_dict()

    selected_sections = set(plan["selected"]["homepage_section_keys"])
    if selected_sections:
        existing = HomepageSection.objects.for_tenant(tenant)
        for section in existing:
            should_activate = section.section_key in selected_sections
            if section.is_active != should_activate and (section.section_key in selected_sections or payload.get("deactivate_unselected_homepage_sections", False)):
                section.is_active = should_activate
                section.save(update_fields=["is_active", "updated_at"])
                result.selected_homepage_sections["activated" if should_activate else "missing"] += 1
        existing_keys = set(existing.values_list("section_key", flat=True))
        result.selected_homepage_sections["missing"] += len([key for key in selected_sections if key not in existing_keys])

    result.next_actions = _next_actions_after_wizard(tenant)
    return result


def _next_actions_after_wizard(tenant: Tenant) -> list[dict[str, str]]:
    return [
        {"title": "Upload master data", "detail": "Upload departments, faculty, staff, employee codes, contact details and teaching years.", "url": "/dashboard/master-data"},
        {"title": "Edit generated pages", "detail": "Open generated draft pages and replace sample text with verified content.", "url": "/dashboard/website/pages"},
        {"title": "Assign sub-admins", "detail": "Create users for departments, notices, gallery, documents and compliance responsibilities.", "url": "/dashboard/users"},
        {"title": "Review publication readiness", "detail": "Run readiness, accessibility, broken-link and disclosure checks before publishing.", "url": "/dashboard/website/review"},
        {"title": "Preview public site", "detail": "Check the actual public website as students, faculty and citizens will see it.", "url": f"/{tenant.slug}"},
    ]
