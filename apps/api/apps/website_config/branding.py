from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.documents.models import FileAsset
from apps.audit.services import record
from apps.tenants.models import Tenant, TenantTheme

from .models import WebsiteConfig
from .services import ensure_website_config, homepage_visual_preview_payload

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

COLOR_PALETTES: list[dict[str, Any]] = [
    {
        "key": "government_blue",
        "name": "Government blue",
        "description": "Formal blue palette suitable for public universities, statutory bodies, and compliance-heavy websites.",
        "primary_color": "#1d4ed8",
        "secondary_color": "#0f172a",
        "accent_color": "#f59e0b",
        "recommended_for": ["State universities", "Affiliating universities", "General HEI websites"],
    },
    {
        "key": "heritage_maroon",
        "name": "Heritage maroon",
        "description": "A traditional academic palette for older institutions, convocation-heavy branding, and formal authority pages.",
        "primary_color": "#7f1d1d",
        "secondary_color": "#1f2937",
        "accent_color": "#d97706",
        "recommended_for": ["Traditional universities", "Autonomous colleges", "Arts and humanities institutions"],
    },
    {
        "key": "campus_green",
        "name": "Campus green",
        "description": "A calm palette for institutions emphasizing sustainability, campus life, agriculture, or environmental sciences.",
        "primary_color": "#047857",
        "secondary_color": "#064e3b",
        "accent_color": "#eab308",
        "recommended_for": ["Agriculture universities", "Green campuses", "Student-life led websites"],
    },
    {
        "key": "research_indigo",
        "name": "Research indigo",
        "description": "A modern academic palette for research universities, technical institutes, innovation centres, and laboratories.",
        "primary_color": "#4338ca",
        "secondary_color": "#111827",
        "accent_color": "#06b6d4",
        "recommended_for": ["Research universities", "Technical institutes", "Innovation-focused HEIs"],
    },
    {
        "key": "college_classic",
        "name": "College classic",
        "description": "A simple, readable palette for affiliated and standalone colleges with broad public audiences.",
        "primary_color": "#2563eb",
        "secondary_color": "#334155",
        "accent_color": "#16a34a",
        "recommended_for": ["Affiliated colleges", "New institutions", "Simple public websites"],
    },
    {
        "key": "formal_slate",
        "name": "Formal slate",
        "description": "A restrained neutral design for institutions that want minimal colour and maximum readability.",
        "primary_color": "#334155",
        "secondary_color": "#020617",
        "accent_color": "#0ea5e9",
        "recommended_for": ["Compliance-heavy websites", "Minimal designs", "Administrative portals"],
    },
]

FONT_OPTIONS: list[dict[str, str]] = [
    {"key": "Inter, system-ui, sans-serif", "name": "Inter", "description": "Clean modern interface font."},
    {"key": "Noto Sans, system-ui, sans-serif", "name": "Noto Sans", "description": "Good multilingual support for Hindi and English."},
    {"key": "Hind, Noto Sans Devanagari, sans-serif", "name": "Hind", "description": "Useful for Hindi-heavy public pages."},
    {"key": "Roboto, system-ui, sans-serif", "name": "Roboto", "description": "Neutral and familiar public-sector style."},
    {"key": "Merriweather, Georgia, serif", "name": "Merriweather", "description": "Formal academic serif for institution pages."},
    {"key": "Lora, Georgia, serif", "name": "Lora", "description": "Readable serif suitable for long-form pages."},
]

HEADER_VARIANTS: list[dict[str, str]] = [
    {"key": "standard", "name": "Standard institutional header", "description": "Logo, institution name, search, and main menu."},
    {"key": "compact", "name": "Compact header", "description": "Smaller header for colleges with fewer top-level links."},
    {"key": "emblem_centered", "name": "Centred emblem header", "description": "Formal logo/emblem-first header for official university appearance."},
    {"key": "civic_topbar", "name": "Government-style topbar", "description": "Top strip for language, accessibility, login, and important links."},
    {"key": "mega_menu", "name": "Mega-menu header", "description": "Best for large universities with many academic and administrative sections."},
]

FOOTER_VARIANTS: list[dict[str, str]] = [
    {"key": "standard", "name": "Standard footer", "description": "Contact, important links, and disclosure links."},
    {"key": "disclosure_heavy", "name": "Disclosure-heavy footer", "description": "Prominent UGC, RTI, IQAC, NAAC, NIRF, and grievance links."},
    {"key": "mega_footer", "name": "Mega footer", "description": "Multiple grouped link columns for large universities."},
    {"key": "compact", "name": "Compact footer", "description": "Short footer for simple college websites."},
]

HOMEPAGE_LAYOUTS: list[dict[str, str]] = [
    {"key": "default", "name": "Classic homepage", "description": "Balanced hero, notices, quick links, messages, and sections."},
    {"key": "formal", "name": "Formal public university", "description": "Disclosure and notice-forward layout for public institutions."},
    {"key": "modern_cards", "name": "Modern cards", "description": "Card-based layout for admissions, departments, events, and updates."},
    {"key": "research", "name": "Research-led", "description": "Highlights research, publications, collaborations, patents, and facilities."},
    {"key": "college_simple", "name": "College simple", "description": "Simpler layout for affiliated or autonomous colleges."},
]

DESIGN_TOKEN_OPTIONS: dict[str, list[dict[str, str]]] = {
    "button_radius": [
        {"key": "rounded", "name": "Rounded"},
        {"key": "pill", "name": "Pill shaped"},
        {"key": "square", "name": "Square"},
    ],
    "card_radius": [
        {"key": "soft", "name": "Soft rounded"},
        {"key": "large", "name": "Large rounded"},
        {"key": "sharp", "name": "Sharp formal"},
    ],
    "header_density": [
        {"key": "comfortable", "name": "Comfortable"},
        {"key": "compact", "name": "Compact"},
        {"key": "spacious", "name": "Spacious"},
    ],
    "background_tone": [
        {"key": "light", "name": "Light"},
        {"key": "warm", "name": "Warm paper"},
        {"key": "cool", "name": "Cool slate"},
    ],
}

DEFAULT_DESIGN_TOKENS = {
    "button_radius": "rounded",
    "card_radius": "soft",
    "header_density": "comfortable",
    "background_tone": "light",
    "show_emblem_border": True,
    "show_topbar": True,
}


def _file_url(asset: FileAsset | None) -> str:
    if not asset:
        return ""
    return asset.public_url or asset.local_admin_url or ""


def _media_payload(asset: FileAsset | None) -> dict[str, Any] | None:
    if asset is None:
        return None
    return {
        "id": str(asset.id),
        "original_filename": asset.original_filename,
        "mime_type": asset.mime_type,
        "visibility": asset.visibility,
        "url": _file_url(asset),
    }


def _available_media_assets(tenant: Tenant) -> list[dict[str, Any]]:
    assets = (
        FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC)
        .order_by("-created_at")[:50]
    )
    return [_media_payload(asset) for asset in assets if asset is not None]


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    if not HEX_RE.match(value or ""):
        raise ValueError("Invalid hex colour")
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _relative_luminance(hex_value: str) -> float:
    def convert(channel: int) -> float:
        c = channel / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _hex_to_rgb(hex_value)
    return 0.2126 * convert(r) + 0.7152 * convert(g) + 0.0722 * convert(b)


def _contrast_ratio(foreground: str, background: str) -> float:
    l1 = _relative_luminance(foreground)
    l2 = _relative_luminance(background)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _field_choice_set(items: list[dict[str, str]]) -> set[str]:
    return {item["key"] for item in items}


def _normalise_tokens(raw: dict[str, Any] | None) -> dict[str, Any]:
    tokens = {**DEFAULT_DESIGN_TOKENS}
    if isinstance(raw, dict):
        source = raw.get("design_tokens") if isinstance(raw.get("design_tokens"), dict) else raw
        for key in DEFAULT_DESIGN_TOKENS:
            if key in source:
                tokens[key] = source[key]
    for option_key, options in DESIGN_TOKEN_OPTIONS.items():
        valid = _field_choice_set(options)
        if tokens.get(option_key) not in valid:
            tokens[option_key] = DEFAULT_DESIGN_TOKENS[option_key]
    tokens["show_emblem_border"] = bool(tokens.get("show_emblem_border", True))
    tokens["show_topbar"] = bool(tokens.get("show_topbar", True))
    return tokens


def branding_catalog_payload() -> dict[str, Any]:
    return {
        "color_palettes": COLOR_PALETTES,
        "font_options": FONT_OPTIONS,
        "header_variants": HEADER_VARIANTS,
        "footer_variants": FOOTER_VARIANTS,
        "homepage_layouts": HOMEPAGE_LAYOUTS,
        "design_token_options": DESIGN_TOKEN_OPTIONS,
        "help": {
            "identity": "Keep the official institution name, short name, email, phone, and address correct before publishing.",
            "logo": "Use a public image asset for logo/favicon. Recommended logo format: PNG or SVG with transparent background.",
            "colours": "Choose a palette first, then fine-tune colours only when necessary. The contrast check helps avoid unreadable text.",
            "advanced": "Raw CSS is intentionally not part of the normal workflow. Use controlled design tokens for safer branding.",
        },
    }


def current_branding_payload(tenant: Tenant) -> dict[str, Any]:
    theme, _ = TenantTheme.objects.get_or_create(tenant=tenant)
    config = ensure_website_config(tenant)
    return {
        "tenant": {
            "id": str(tenant.id),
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
        "website": {
            "site_title": config.site_title,
            "tagline": config.tagline,
            "homepage_meta_title": config.homepage_meta_title,
            "homepage_meta_description": config.homepage_meta_description,
            "header_variant": config.header_variant,
            "footer_variant": config.footer_variant,
            "enable_accessibility_toolbar": config.enable_accessibility_toolbar,
            "enable_dark_mode_toggle": config.enable_dark_mode_toggle,
            "enable_search": config.enable_search,
            "enable_language_switch": config.enable_language_switch,
        },
        "theme": {
            "logo_file": str(theme.logo_file_id) if theme.logo_file_id else None,
            "favicon_file": str(theme.favicon_file_id) if theme.favicon_file_id else None,
            "logo": _media_payload(theme.logo_file),
            "favicon": _media_payload(theme.favicon_file),
            "primary_color": theme.primary_color,
            "secondary_color": theme.secondary_color,
            "accent_color": theme.accent_color,
            "font_family": theme.font_family,
            "homepage_layout_key": theme.homepage_layout_key,
            "design_tokens": _normalise_tokens(theme.custom_css),
            "custom_css": theme.custom_css,
        },
    }


def _merged_branding(tenant: Tenant, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    current = current_branding_payload(tenant)
    data = payload or {}
    merged = {
        **current,
        "tenant": {**current["tenant"], **{k: v for k, v in data.items() if k in current["tenant"]}},
        "website": {**current["website"], **{k: v for k, v in data.items() if k in current["website"]}},
        "theme": {
            **current["theme"],
            **{k: v for k, v in data.items() if k in current["theme"] or k in {"logo_file", "favicon_file", "design_tokens"}},
        },
    }
    merged["theme"]["design_tokens"] = _normalise_tokens(merged["theme"].get("design_tokens"))
    return merged


def validate_branding_payload(tenant: Tenant, payload: dict[str, Any], *, partial: bool = True) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}

    def add_error(field: str, message: str) -> None:
        errors.setdefault(field, []).append(message)

    for field in ["primary_color", "secondary_color", "accent_color"]:
        if field in payload and not HEX_RE.match(str(payload.get(field) or "")):
            add_error(field, "Use a 6-digit hex colour such as #1d4ed8.")

    if "font_family" in payload and payload.get("font_family") not in _field_choice_set(FONT_OPTIONS):
        add_error("font_family", "Choose one of the supported font options.")
    if "header_variant" in payload and payload.get("header_variant") not in _field_choice_set(HEADER_VARIANTS):
        add_error("header_variant", "Choose one of the supported header variants.")
    if "footer_variant" in payload and payload.get("footer_variant") not in _field_choice_set(FOOTER_VARIANTS):
        add_error("footer_variant", "Choose one of the supported footer variants.")
    if "homepage_layout_key" in payload and payload.get("homepage_layout_key") not in _field_choice_set(HOMEPAGE_LAYOUTS):
        add_error("homepage_layout_key", "Choose one of the supported homepage layouts.")

    for file_field in ["logo_file", "favicon_file"]:
        if file_field in payload and payload.get(file_field):
            asset = FileAsset.objects.filter(id=payload[file_field], tenant=tenant).first()
            if asset is None:
                add_error(file_field, "Selected file was not found for this tenant.")
            elif asset.visibility != FileAsset.Visibility.PUBLIC:
                add_error(file_field, "Logo and favicon should use public media assets so they render on the public website.")
            elif not (asset.mime_type or "").startswith("image/"):
                add_error(file_field, "Select an image asset for logo/favicon.")

    tokens = payload.get("design_tokens")
    if tokens is not None and not isinstance(tokens, dict):
        add_error("design_tokens", "Design tokens must be a simple object created by the no-code form.")
    if isinstance(tokens, dict):
        for token_key, options in DESIGN_TOKEN_OPTIONS.items():
            if token_key in tokens and tokens[token_key] not in _field_choice_set(options):
                add_error(f"design_tokens.{token_key}", "Choose one of the supported design token values.")

    if not partial:
        for field in ["name", "site_title"]:
            if not str(payload.get(field) or "").strip():
                add_error(field, "This field is required.")

    return errors


def branding_readiness_payload(tenant: Tenant, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    merged = _merged_branding(tenant, payload)
    validation_errors = validate_branding_payload(tenant, payload or {})
    criteria: list[dict[str, Any]] = []

    def add(key: str, title: str, category: str, severity: str, passed: bool, detail: str) -> None:
        criteria.append({
            "key": key,
            "title": title,
            "category": category,
            "severity": severity,
            "passed": bool(passed),
            "detail": detail,
        })

    tenant_data = merged["tenant"]
    website = merged["website"]
    theme = merged["theme"]
    add("institution_name", "Institution name", "identity", "critical", bool(str(tenant_data.get("name") or "").strip()), "Official institution name should be present.")
    add("site_title", "Website title", "identity", "critical", bool(str(website.get("site_title") or "").strip()), "Website title appears in the public header and browser snippets.")
    add("tagline", "Short tagline", "identity", "warning", bool(str(website.get("tagline") or "").strip()), "A short tagline helps users understand the institution quickly.")
    add("contact_email", "Public email", "identity", "warning", bool(str(tenant_data.get("primary_email") or "").strip()), "Add a public email for contact and compliance pages.")
    add("contact_phone", "Public phone", "identity", "warning", bool(str(tenant_data.get("primary_phone") or "").strip()), "Add a public phone number for the footer and contact page.")
    add("address", "Address", "identity", "critical", bool(str(tenant_data.get("address") or "").strip() or str(tenant_data.get("city") or "").strip()), "Add institution address or city/state for public credibility.")
    add("logo", "Logo selected", "branding", "warning", bool(theme.get("logo_file") or theme.get("logo")), "Upload/select a public logo before final launch.")
    add("favicon", "Favicon selected", "branding", "warning", bool(theme.get("favicon_file") or theme.get("favicon")), "A favicon improves browser identity.")

    for field, messages in validation_errors.items():
        add(f"valid_{field}", f"Valid {field}", "validation", "critical", False, "; ".join(messages))

    try:
        primary_white = _contrast_ratio(theme.get("primary_color") or "#1d4ed8", "#ffffff")
        secondary_white = _contrast_ratio(theme.get("secondary_color") or "#0f172a", "#ffffff")
        accent_dark = _contrast_ratio(theme.get("accent_color") or "#f59e0b", "#111827")
    except ValueError:
        primary_white = secondary_white = accent_dark = 0
    add("primary_contrast", "Primary colour contrast", "accessibility", "critical", primary_white >= 4.5, f"Primary colour contrast against white is {primary_white}:1. Target: at least 4.5:1 for normal text.")
    add("secondary_contrast", "Secondary colour contrast", "accessibility", "warning", secondary_white >= 4.5, f"Secondary colour contrast against white is {secondary_white}:1. Target: at least 4.5:1 where used for text.")
    add("accent_contrast", "Accent colour contrast", "accessibility", "warning", accent_dark >= 3, f"Accent colour contrast against dark text is {accent_dark}:1. Target: at least 3:1 for UI elements.")
    add("accessibility_toolbar", "Accessibility toolbar", "accessibility", "warning", bool(website.get("enable_accessibility_toolbar")), "Keep accessibility toolbar enabled for public HEI websites.")
    add("header_variant", "Header layout selected", "layout", "warning", bool(website.get("header_variant")), "Choose a header layout suitable for institution size.")
    add("footer_variant", "Footer layout selected", "layout", "warning", bool(website.get("footer_variant")), "Choose a footer layout suitable for disclosure links.")
    add("homepage_layout", "Homepage layout selected", "layout", "warning", bool(theme.get("homepage_layout_key")), "Choose a homepage layout preset.")

    total = len(criteria)
    passed = sum(1 for item in criteria if item["passed"])
    critical_failed = sum(1 for item in criteria if not item["passed"] and item["severity"] == "critical")
    warning_failed = sum(1 for item in criteria if not item["passed"] and item["severity"] != "critical")
    score = round((passed / total) * 100) if total else 100
    status = "ready" if critical_failed == 0 and warning_failed <= 2 else "warning" if critical_failed == 0 else "blocked"
    return {
        "tenant": tenant.slug,
        "status": status,
        "score": score,
        "summary": {"total": total, "passed": passed, "critical_failed": critical_failed, "warning_failed": warning_failed},
        "criteria": criteria,
        "contrast": {
            "primary_on_white": primary_white,
            "secondary_on_white": secondary_white,
            "accent_on_dark": accent_dark,
        },
    }


def branding_preview_payload(tenant: Tenant, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    merged = _merged_branding(tenant, payload)
    readiness = branding_readiness_payload(tenant, payload)
    return {
        "tenant": tenant.slug,
        "catalog": branding_catalog_payload(),
        "branding": merged,
        "readiness": readiness,
        "media_assets": _available_media_assets(tenant),
        "public_preview_url": f"/{tenant.slug}",
        "homepage_preview": homepage_visual_preview_payload(tenant, include_inactive=True),
        "preview_note": "Dashboard preview only. Save branding to update the public website.",
    }


@transaction.atomic
def apply_branding_payload(tenant: Tenant, payload: dict[str, Any], *, actor=None) -> dict[str, Any]:
    errors = validate_branding_payload(tenant, payload)
    if errors:
        raise ValidationError(errors)

    before = current_branding_payload(tenant)
    config = ensure_website_config(tenant)
    theme, _ = TenantTheme.objects.get_or_create(tenant=tenant)

    tenant_fields = ["name", "short_name", "primary_email", "primary_phone", "address", "city", "state", "country"]
    website_fields = [
        "site_title", "tagline", "homepage_meta_title", "homepage_meta_description",
        "header_variant", "footer_variant", "enable_accessibility_toolbar", "enable_dark_mode_toggle",
        "enable_search", "enable_language_switch",
    ]
    theme_fields = ["primary_color", "secondary_color", "accent_color", "font_family", "homepage_layout_key"]

    tenant_updates = []
    for field in tenant_fields:
        if field in payload:
            setattr(tenant, field, payload[field] or "")
            tenant_updates.append(field)
    if tenant_updates:
        tenant_updates.append("updated_at")
        tenant.full_clean()
        tenant.save(update_fields=tenant_updates)

    config_updates = []
    for field in website_fields:
        if field in payload:
            setattr(config, field, payload[field])
            config_updates.append(field)
    if config_updates:
        config_updates.append("updated_at")
        config.full_clean()
        config.save(update_fields=config_updates)

    theme_updates = []
    for field in theme_fields:
        if field in payload:
            setattr(theme, field, payload[field])
            theme_updates.append(field)
    if "logo_file" in payload:
        theme.logo_file = FileAsset.objects.filter(id=payload.get("logo_file"), tenant=tenant).first() if payload.get("logo_file") else None
        theme_updates.append("logo_file")
    if "favicon_file" in payload:
        theme.favicon_file = FileAsset.objects.filter(id=payload.get("favicon_file"), tenant=tenant).first() if payload.get("favicon_file") else None
        theme_updates.append("favicon_file")
    if "design_tokens" in payload:
        theme.custom_css = {"design_tokens": _normalise_tokens(payload.get("design_tokens"))}
        theme_updates.append("custom_css")
    if theme_updates:
        theme_updates.append("updated_at")
        theme.full_clean()
        theme.save(update_fields=sorted(set(theme_updates)))

    after = current_branding_payload(tenant)
    record(
        "website.branding_updated",
        tenant=tenant,
        actor=actor,
        obj=config,
        before=before,
        after={"changed_fields": sorted(payload.keys()), "branding": after},
    )
    return branding_preview_payload(tenant, {})
