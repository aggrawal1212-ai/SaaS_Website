"""Institution hierarchy and feature profiles for platform-led onboarding.

The product hierarchy is intentionally explicit:
platform superuser -> institution master admin -> scoped sub-admins.
Platform staff first choose a broad institution category, then a subtype.  The
canonical subtype is stored in ``Tenant.institution_type`` for backward
compatibility with existing code.  Full ERP/workflow modules remain out of scope
for the local HEI website-builder pilot.
"""

from __future__ import annotations

from dataclasses import dataclass


# Optional website-builder feature codes that the platform superuser may grant.
# These are product features, not necessarily backend workflow modules.
LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES: set[str] = {
    "ADMISSIONS",  # informational admissions page only, not admission ERP
    "ACCREDITATION",
    "COMMUNICATION_GATEWAY",
}

LOCAL_WEBSITE_FEATURE_TO_MODULE_CODES: dict[str, tuple[str, ...]] = {
    "ADMISSIONS": (),
    "ACCREDITATION": ("ACCREDITATION",),
    "COMMUNICATION_GATEWAY": ("COMMUNICATION_GATEWAY",),
}

LOCAL_PLATFORM_ENABLEABLE_OPTIONAL_MODULE_CODES: set[str] = {
    module_code
    for module_codes in LOCAL_WEBSITE_FEATURE_TO_MODULE_CODES.values()
    for module_code in module_codes
}

LOCAL_INFORMATIONAL_ONLY_FEATURE_CODES: set[str] = {"ADMISSIONS"}

FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES: set[str] = {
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


@dataclass(frozen=True)
class InstitutionSubtypeProfile:
    institution_type: str
    category: str
    category_label: str
    subtype: str
    subtype_label: str
    label: str
    description: str
    default_optional_features: tuple[str, ...]
    allowed_optional_features: tuple[str, ...]
    recommended_demo_template: str
    legacy_alias_of: str | None = None


# Canonical hierarchy requested for the product.
CANONICAL_INSTITUTION_TYPES: tuple[str, ...] = (
    "research_institute",
    "central_university",
    "state_university",
    "affiliating_university",
    "non_affiliating_university",
    "deemed_university",
    "government_college",
    "autonomous_college",
    "private_college",
)

LEGACY_INSTITUTION_TYPE_ALIASES: dict[str, str] = {
    "university": "state_university",
    "private_university": "non_affiliating_university",
    "college": "government_college",
    "affiliated_college": "government_college",
    "other": "government_college",
}


def _profile(
    institution_type: str,
    category: str,
    category_label: str,
    subtype: str,
    subtype_label: str,
    label: str,
    description: str,
    default_optional_features: tuple[str, ...],
    recommended_demo_template: str,
    *,
    allowed_optional_features: tuple[str, ...] | None = None,
    legacy_alias_of: str | None = None,
) -> InstitutionSubtypeProfile:
    return InstitutionSubtypeProfile(
        institution_type=institution_type,
        category=category,
        category_label=category_label,
        subtype=subtype,
        subtype_label=subtype_label,
        label=label,
        description=description,
        default_optional_features=default_optional_features,
        allowed_optional_features=allowed_optional_features or tuple(sorted(LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES)),
        recommended_demo_template=recommended_demo_template,
        legacy_alias_of=legacy_alias_of,
    )


INSTITUTION_FEATURE_PROFILES: dict[str, InstitutionSubtypeProfile] = {
    "research_institute": _profile(
        "research_institute",
        "research_institute",
        "Research Institute",
        "research_institute",
        "Research institute",
        "Research institute public website",
        "Research-institute website builder with research groups, facilities, public documents, notices, gallery, contacts, disclosures and informational admissions/research-programme pages.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "research_institute_complete_demo",
    ),
    "central_university": _profile(
        "central_university",
        "university",
        "University",
        "central_university",
        "Central university",
        "Central university public website",
        "Public university website builder with schools/departments, statutory public information, programmes, admissions information, research, notices, disclosures and contact surfaces.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "central_university_complete_demo",
    ),
    "state_university": _profile(
        "state_university",
        "university",
        "University",
        "state_university",
        "State university",
        "State university public website",
        "State university website builder with academic units, affiliated/public information links, notices, documents, gallery, contact and informational admissions.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "state_university_complete_demo",
    ),
    "affiliating_university": _profile(
        "affiliating_university",
        "university",
        "University",
        "affiliating_university",
        "Affiliating university",
        "Affiliating university public website",
        "Affiliating university website builder with colleges/institutions information pages, academic programmes, public circulars, disclosures and admissions information.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "affiliating_university_complete_demo",
    ),
    "non_affiliating_university": _profile(
        "non_affiliating_university",
        "university",
        "University",
        "non_affiliating_university",
        "Non-affiliating university",
        "Non-affiliating/private university public website",
        "University website builder for campus-based non-affiliating institutions with programmes, research, admissions information, quality documents and public contacts.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "non_affiliating_university_complete_demo",
    ),
    "deemed_university": _profile(
        "deemed_university",
        "deemed_university",
        "Deemed University",
        "deemed_university",
        "Deemed university",
        "Deemed university public website",
        "Compliance-first deemed university website builder with statutory disclosures, academics, research profile and informational admissions.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "deemed_university_complete_demo",
    ),
    "government_college": _profile(
        "government_college",
        "college",
        "College",
        "government_college",
        "Government college",
        "Government college public website",
        "Government college website builder with principal profile, programmes, student support, public documents, notices, gallery, disclosures and admissions information.",
        ("ADMISSIONS", "ACCREDITATION"),
        "government_college_complete_demo",
        allowed_optional_features=("ADMISSIONS", "ACCREDITATION"),
    ),
    "autonomous_college": _profile(
        "autonomous_college",
        "college",
        "College",
        "autonomous_college",
        "Autonomous college",
        "Autonomous college public website",
        "Autonomous college website builder with academic pages, quality/accreditation pages, notices, documents, gallery, disclosures and informational admissions.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "autonomous_college_complete_demo",
    ),
    "private_college": _profile(
        "private_college",
        "college",
        "College",
        "private_college",
        "Private college",
        "Private college public website",
        "Private college website builder with programmes, approvals, admissions information, public documents, notices, gallery and contact pages.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "private_college_complete_demo",
    ),
    # Backward-compatible aliases retained for old tenants/data. New UI should
    # prefer canonical category/subtype values above.
    "university": _profile(
        "university",
        "university",
        "University",
        "state_university",
        "State university (legacy alias)",
        "State university public website",
        "Legacy alias for state university.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "state_university_complete_demo",
        legacy_alias_of="state_university",
    ),
    "private_university": _profile(
        "private_university",
        "university",
        "University",
        "non_affiliating_university",
        "Non-affiliating university (legacy alias)",
        "Non-affiliating/private university public website",
        "Legacy alias for non-affiliating university.",
        ("ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"),
        "non_affiliating_university_complete_demo",
        legacy_alias_of="non_affiliating_university",
    ),
    "college": _profile(
        "college",
        "college",
        "College",
        "government_college",
        "Government college (legacy alias)",
        "Government college public website",
        "Legacy alias for government college.",
        ("ADMISSIONS", "ACCREDITATION"),
        "government_college_complete_demo",
        allowed_optional_features=("ADMISSIONS", "ACCREDITATION"),
        legacy_alias_of="government_college",
    ),
    "affiliated_college": _profile(
        "affiliated_college",
        "college",
        "College",
        "government_college",
        "Government/affiliated college (legacy alias)",
        "Government college public website",
        "Legacy alias retained for older affiliated-college sample data.",
        ("ADMISSIONS", "ACCREDITATION"),
        "government_college_complete_demo",
        allowed_optional_features=("ADMISSIONS", "ACCREDITATION"),
        legacy_alias_of="government_college",
    ),
    "other": _profile(
        "other",
        "college",
        "College",
        "government_college",
        "General HEI (legacy fallback)",
        "General HEI public website",
        "Legacy fallback profile for pre-hierarchy tenants.",
        ("ADMISSIONS",),
        "general_hei_complete_demo",
        allowed_optional_features=("ADMISSIONS", "ACCREDITATION"),
        legacy_alias_of="government_college",
    ),
}

INSTITUTION_CATEGORY_PAYLOAD: tuple[dict[str, object], ...] = (
    {"key": "research_institute", "label": "Research Institute", "subtypes": ["research_institute"]},
    {"key": "university", "label": "University", "subtypes": ["central_university", "state_university", "affiliating_university", "non_affiliating_university"]},
    {"key": "college", "label": "College", "subtypes": ["government_college", "autonomous_college", "private_college"]},
    {"key": "deemed_university", "label": "Deemed University", "subtypes": ["deemed_university"]},
)


def canonical_institution_type(institution_type: str | None) -> str:
    cleaned = str(institution_type or "").strip().lower()
    return LEGACY_INSTITUTION_TYPE_ALIASES.get(cleaned, cleaned) if cleaned else "government_college"


def module_codes_for_website_features(feature_codes: list[str] | tuple[str, ...] | set[str] | None) -> list[str]:
    module_codes: list[str] = []
    for feature_code in feature_codes or []:
        cleaned = str(feature_code or "").strip().upper()
        for module_code in LOCAL_WEBSITE_FEATURE_TO_MODULE_CODES.get(cleaned, ()):
            if module_code not in module_codes:
                module_codes.append(module_code)
    return module_codes


def profile_for_institution_type(institution_type: str | None) -> InstitutionSubtypeProfile:
    cleaned = str(institution_type or "").strip().lower()
    return INSTITUTION_FEATURE_PROFILES.get(cleaned) or INSTITUTION_FEATURE_PROFILES.get(canonical_institution_type(cleaned)) or INSTITUTION_FEATURE_PROFILES["government_college"]


def allowed_feature_codes_for_institution_type(institution_type: str | None) -> tuple[str, ...]:
    return profile_for_institution_type(institution_type).allowed_optional_features


def normalize_onboarding_feature_codes(feature_codes: list[str] | tuple[str, ...] | None, institution_type: str) -> list[str]:
    profile = profile_for_institution_type(institution_type)
    allowed = set(profile.allowed_optional_features)
    if not feature_codes:
        feature_codes = profile.default_optional_features
    normalized: list[str] = []
    for code in feature_codes:
        cleaned = str(code or "").strip().upper()
        if cleaned and cleaned in allowed and cleaned not in normalized:
            normalized.append(cleaned)
    return normalized


def invalid_feature_codes_for_institution_type(feature_codes: list[str] | tuple[str, ...] | None, institution_type: str) -> list[str]:
    allowed = set(allowed_feature_codes_for_institution_type(institution_type))
    invalid: list[str] = []
    for raw_code in feature_codes or []:
        code = str(raw_code or "").strip().upper()
        if code and code not in allowed and code not in invalid:
            invalid.append(code)
    return invalid


def institution_feature_profile_payload() -> dict[str, dict[str, object]]:
    from apps.website_config.demo_blueprints import get_demo_blueprint

    payload: dict[str, dict[str, object]] = {}
    for key, profile in INSTITUTION_FEATURE_PROFILES.items():
        demo_blueprint = get_demo_blueprint(profile.recommended_demo_template)
        payload[key] = {
            "institution_type": profile.institution_type,
            "category": profile.category,
            "category_label": profile.category_label,
            "subtype": profile.subtype,
            "subtype_label": profile.subtype_label,
            "label": profile.label,
            "description": profile.description,
            "default_optional_features": list(profile.default_optional_features),
            "allowed_optional_features": list(profile.allowed_optional_features),
            "informational_only_features": sorted(LOCAL_INFORMATIONAL_ONLY_FEATURE_CODES),
            "enabled_backend_modules": module_codes_for_website_features(profile.default_optional_features),
            "recommended_demo_template": profile.recommended_demo_template,
            "recommended_demo_blueprint": demo_blueprint.summary_payload(),
            "legacy_alias_of": profile.legacy_alias_of,
        }
    return payload


def institution_hierarchy_payload() -> dict[str, object]:
    profiles = institution_feature_profile_payload()
    categories: list[dict[str, object]] = []
    for category in INSTITUTION_CATEGORY_PAYLOAD:
        subtypes = []
        for subtype in category["subtypes"]:
            subtype_profile = profiles[str(subtype)]
            subtypes.append(subtype_profile)
        categories.append({"key": category["key"], "label": category["label"], "subtypes": subtypes})
    return {
        "categories": categories,
        "profiles": profiles,
        "feature_options": [
            {"code": "ADMISSIONS", "label": "Admissions information", "helper": "Admission link, dates, brochure, notices and contacts only; no admission workflow."},
            {"code": "ACCREDITATION", "label": "Accreditation / IQAC information", "helper": "Quality, accreditation, disclosure and evidence-document website surfaces."},
            {"code": "COMMUNICATION_GATEWAY", "label": "Communication links", "helper": "Public contact, notices and announcement-readiness surfaces only."},
        ],
        "future_or_out_of_scope_features": sorted(FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES),
    }
