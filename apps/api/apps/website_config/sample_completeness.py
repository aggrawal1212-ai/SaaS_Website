"""Read-only completeness audit for editable sample HEI websites.

The audit is deliberately source/data oriented.  It checks whether each demo
blueprint can generate a complete public website that is realistic enough for a
local pilot while remaining inside the website-builder scope.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .demo_blueprints import (
    CORE_PUBLIC_ROUTE_KEYS,
    DEMO_KNOWN_PAGE_TYPE_KEYS,
    DEMO_WEBSITE_BLUEPRINTS,
    OUT_OF_SCOPE_SAMPLE_TERMS,
    WEBSITE_BUILDER_SAMPLE_SCOPE,
    DemoWebsiteBlueprint,
)
from .services import page_type_schema, validate_structured_page_fields


REQUIRED_SAMPLE_PAGE_SLUGS: tuple[str, ...] = (
    "about",
    "vision-mission",
    "administration",
    "governance",
    "academics",
    "departments",
    "programmes",
    "academic-calendar",
    "admissions",
    "student-support",
    "iqac",
    "facilities",
    "library",
    "downloads",
    "public-information-rti",
    "policies",
    "notices-circulars",
    "tenders-recruitment",
    "naac-nirf-aqar",
)

REQUIRED_RESEARCH_PAGE_SLUGS: tuple[str, ...] = (
    "research",
    "central-facilities",
    "innovation-incubation",
)

REQUIRED_NON_COLLEGE_PAGE_SLUGS: tuple[str, ...] = (
    "international-collaboration",
)

REQUIRED_COLLEGE_PAGE_SLUGS: tuple[str, ...] = (
    "activities",
)

REQUIRED_DOCUMENT_KEYS: tuple[str, ...] = (
    "prospectus",
    "admission-schedule",
    "academic-calendar",
    "syllabus-index",
    "fee-structure",
    "annual-report",
    "iqac-aqar",
    "mandatory-committee-list",
    "recognition-approval",
    "disclosure-index",
    "student-support",
    "rti-handbook",
    "anti-ragging-policy",
    "equal-opportunity-policy",
    "naac-ssr",
    "nirf-data",
    "library-rules",
    "tender-notice",
    "recruitment-notice",
)

REQUIRED_NOTICE_KEYS: tuple[str, ...] = (
    "welcome",
    "admission-info",
    "academic-calendar",
    "quality-cell",
    "public-documents",
    "research-seminar",
    "scholarship-helpdesk",
    "public-feedback",
    "rti-info",
    "anti-ragging",
    "tender-recruitment",
    "naac-nirf",
)

REQUIRED_CONTACT_KEYWORDS: tuple[str, ...] = (
    "Head of Institution",
    "Registrar",
    "Public Information",
    "Admissions",
    "Quality",
    "Academic",
    "Research",
    "Website",
)


@dataclass(frozen=True)
class SampleFeatureCheck:
    key: str
    title: str
    passed: bool
    detail: str
    expected: str = ""
    actual: str = ""
    severity: str = "critical"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SampleBlueprintAudit:
    blueprint_key: str
    institution_type: str
    label: str
    passed: bool = True
    checks: list[SampleFeatureCheck] = field(default_factory=list)

    def add_check(self, key: str, title: str, passed: bool, detail: str, *, expected: str = "", actual: str = "", severity: str = "critical") -> None:
        self.checks.append(SampleFeatureCheck(key, title, passed, detail, expected, actual, severity))
        if not passed and severity == "critical":
            self.passed = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "blueprint_key": self.blueprint_key,
            "institution_type": self.institution_type,
            "label": self.label,
            "passed": self.passed,
            "checks": [check.as_dict() for check in self.checks],
            "summary": self.summary(),
        }

    def summary(self) -> dict[str, int]:
        total = len(self.checks)
        passed = sum(1 for item in self.checks if item.passed)
        critical_failed = sum(1 for item in self.checks if not item.passed and item.severity == "critical")
        warning_failed = sum(1 for item in self.checks if not item.passed and item.severity != "critical")
        return {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "critical_failed": critical_failed,
            "warning_failed": warning_failed,
        }


def audit_demo_sample_websites() -> list[SampleBlueprintAudit]:
    return [audit_demo_blueprint_completeness(blueprint) for blueprint in DEMO_WEBSITE_BLUEPRINTS.values()]


def audit_demo_blueprint_completeness(blueprint: DemoWebsiteBlueprint) -> SampleBlueprintAudit:
    audit = SampleBlueprintAudit(blueprint.key, blueprint.institution_type, blueprint.label)
    pages = {page.slug: page for page in blueprint.pages}
    page_slugs = set(pages)
    document_keys = {doc.key for doc in blueprint.documents}
    notice_keys = {notice.key for notice in blueprint.notices}
    disclosure_document_keys = {item.document_key for item in blueprint.disclosures if item.document_key}
    linked_slugs = _linked_page_slugs(blueprint)
    research_oriented = "research" in page_slugs
    college_sample = blueprint.institution_type in {"college", "government_college", "autonomous_college", "private_college", "affiliated_college"}

    _check(audit, "editable_scope", "Editable website-builder scope", set(WEBSITE_BUILDER_SAMPLE_SCOPE).issubset(set(blueprint.editable_scope)), "All website-builder sample feature groups are present.", expected=str(sorted(WEBSITE_BUILDER_SAMPLE_SCOPE)), actual=str(sorted(blueprint.editable_scope)))
    _check(audit, "route_scope", "Core public route scope", set(CORE_PUBLIC_ROUTE_KEYS).issubset(set(blueprint.route_keys)), "Home, pages, notices, documents, gallery, admissions, contact, disclosures, search, sitemap and robots routes are declared.")
    _check(audit, "homepage_depth", "Homepage section depth", len(blueprint.homepage_sections) >= 10, "Homepage contains enough sections for a pilot demo.", expected=">= 10", actual=str(len(blueprint.homepage_sections)))
    _check(audit, "navigation_depth", "Navigation and public menu depth", _navigation_count(blueprint.navigation) >= 20, "Navigation has top-level and child links for important public areas.", expected=">= 20", actual=str(_navigation_count(blueprint.navigation)))
    _check(audit, "quick_links", "Quick links coverage", sum(len(group.links) for group in blueprint.quick_link_groups) >= 12, "Quick links cover visitor and academic shortcuts.", expected=">= 12", actual=str(sum(len(group.links) for group in blueprint.quick_link_groups)))
    _check(audit, "footer_links", "Footer link coverage", sum(len(column.links) for column in blueprint.footer_columns) >= 20, "Footer exposes institution, public information, academic and utility links.", expected=">= 20", actual=str(sum(len(column.links) for column in blueprint.footer_columns)))

    required_slugs = set(REQUIRED_SAMPLE_PAGE_SLUGS)
    if research_oriented:
        required_slugs.update(REQUIRED_RESEARCH_PAGE_SLUGS)
    if college_sample:
        required_slugs.update(REQUIRED_COLLEGE_PAGE_SLUGS)
    else:
        required_slugs.update(REQUIRED_NON_COLLEGE_PAGE_SLUGS)
    missing_pages = sorted(required_slugs - page_slugs)
    _check(audit, "page_set", "Page-by-page sample coverage", not missing_pages, "All required public sample pages exist.", expected=str(sorted(required_slugs)), actual="missing=" + str(missing_pages))
    _check(audit, "page_depth", "Total page depth", len(blueprint.pages) >= (23 if research_oriented else 20), "Sample contains enough editable pages for a complete pilot website.", expected=">= 23 research / >= 20 non-research", actual=str(len(blueprint.pages)))

    unknown_page_types = sorted({page.page_type_key for page in blueprint.pages} - set(DEMO_KNOWN_PAGE_TYPE_KEYS))
    _check(audit, "page_type_keys", "Page type catalog compatibility", not unknown_page_types, "Every sample page uses a real website-builder page type key.", actual=str(unknown_page_types))
    unresolved_links = sorted(link for link in linked_slugs if link not in page_slugs)
    _check(audit, "page_links", "Navigation/quick/footer/page-section links resolve", not unresolved_links, "All internal /pages/... links point to generated sample pages.", actual=str(unresolved_links))

    schema_gaps = _page_schema_gaps(blueprint)
    _check(audit, "page_schema_readiness", "Editor schema readiness for every page", not schema_gaps, "Each page has the required structured fields for its page type.", actual="; ".join(schema_gaps[:10]))

    missing_documents = sorted(set(REQUIRED_DOCUMENT_KEYS) - document_keys)
    _check(audit, "documents", "Document placeholder coverage", not missing_documents and len(blueprint.documents) >= 20, "Documents cover admissions, academics, disclosures, quality, research/public opportunities and support.", expected=">= 20 and required keys", actual=f"count={len(blueprint.documents)} missing={missing_documents}")
    missing_notices = sorted(set(REQUIRED_NOTICE_KEYS) - notice_keys)
    _check(audit, "notices", "Notice coverage", not missing_notices and len(blueprint.notices) >= 12, "Notices cover announcements, admissions, academic calendar, quality, documents, support, RTI and public opportunities.", expected=">= 12 and required keys", actual=f"count={len(blueprint.notices)} missing={missing_notices}")
    _check(audit, "gallery", "Gallery coverage", len(blueprint.gallery_albums) >= 3 and sum(len(album.images) for album in blueprint.gallery_albums) >= 12 and all(image.alt_text.strip() for album in blueprint.gallery_albums for image in album.images), "Gallery has enough albums/images and alt text.", expected=">= 3 albums and >= 12 images", actual=f"albums={len(blueprint.gallery_albums)} images={sum(len(album.images) for album in blueprint.gallery_albums)}")

    contact_text = " ".join(f"{entry.designation} {entry.department_name}" for entry in blueprint.contact_directory)
    missing_contacts = [keyword for keyword in REQUIRED_CONTACT_KEYWORDS if keyword.lower() not in contact_text.lower()]
    _check(audit, "contacts", "Contact directory coverage", len(blueprint.contact_directory) >= 8 and not missing_contacts, "Contact directory covers leadership, registrar, PIO, admissions, quality, academic, research and website offices.", expected=">= 8 and office coverage", actual=f"count={len(blueprint.contact_directory)} missing={missing_contacts}")
    _check(audit, "disclosures", "Disclosure coverage", len(blueprint.disclosures) >= 8 and disclosure_document_keys.issubset(document_keys), "Disclosure examples are mapped and their document placeholders exist.", expected=">= 8 and valid document keys", actual=f"count={len(blueprint.disclosures)} docs_missing={sorted(disclosure_document_keys - document_keys)}")
    _check(audit, "admissions_info", "Admissions information remains complete and informational", _admissions_ready(blueprint, document_keys, notice_keys), "Admissions has public link, dates, notice/document references and contact data only.", severity="critical")

    forbidden_terms = _forbidden_terms(blueprint)
    _check(audit, "scope_guard", "No ERP/admission workflow terms", not forbidden_terms, "Sample content remains a public website-builder sample and not an ERP workflow.", actual=str(forbidden_terms))
    return audit


def _check(audit: SampleBlueprintAudit, key: str, title: str, passed: bool, detail: str, *, expected: str = "", actual: str = "", severity: str = "critical") -> None:
    audit.add_check(key, title, bool(passed), detail, expected=expected, actual=actual, severity=severity)


def _navigation_count(items) -> int:
    return sum(1 + _navigation_count(item.children) for item in items)


def _linked_page_slugs(blueprint: DemoWebsiteBlueprint) -> set[str]:
    slugs: set[str] = set()

    def collect(url: str) -> None:
        raw = (url or "").strip()
        if raw.startswith("/pages/"):
            slugs.add(raw.split("/pages/", 1)[1].strip("/").split("/", 1)[0])

    def walk(items) -> None:
        for item in items:
            collect(item.url)
            walk(item.children)

    walk(blueprint.navigation)
    for group in blueprint.quick_link_groups:
        for link in group.links:
            collect(link.url)
    for column in blueprint.footer_columns:
        for link in column.links:
            collect(link.url)
    for section in blueprint.homepage_sections:
        content = section.content or {}
        collect(str(content.get("link") or ""))
        for action in content.get("actions") or []:
            if isinstance(action, dict):
                collect(str(action.get("url") or ""))
        for link in content.get("links") or []:
            if isinstance(link, dict):
                collect(str(link.get("url") or ""))
    return slugs


def _page_schema_gaps(blueprint: DemoWebsiteBlueprint) -> list[str]:
    gaps: list[str] = []
    for page in blueprint.pages:
        readiness = validate_structured_page_fields(
            page.page_type_key,
            page.structured_content,
            content_body=page.content_body,
            ensure_catalog=False,
        )
        if readiness.get("missing_required_fields") or readiness.get("field_errors"):
            gaps.append(
                f"{blueprint.key}/{page.slug}: missing={readiness.get('missing_required_fields')} errors={readiness.get('field_errors')}"
            )
        schema = page_type_schema(page.page_type_key, ensure=False)
        if schema.get("key") != page.page_type_key:
            gaps.append(f"{blueprint.key}/{page.slug}: unknown page type {page.page_type_key}")
    return gaps


def _admissions_ready(blueprint: DemoWebsiteBlueprint, document_keys: set[str], notice_keys: set[str]) -> bool:
    admissions = blueprint.admissions
    return bool(
        admissions.admission_link
        and len(admissions.important_dates) >= 3
        and admissions.contact_email
        and admissions.contact_phone
        and set(admissions.document_keys).issubset(document_keys)
        and set(admissions.notice_keys).issubset(notice_keys)
    )


def _flatten(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_flatten(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return " ".join(_flatten(item) for item in value)
    return str(value or "")


def _forbidden_terms(blueprint: DemoWebsiteBlueprint) -> list[str]:
    serialized = _flatten(blueprint.as_dict()).lower()
    return [term for term in OUT_OF_SCOPE_SAMPLE_TERMS if term in serialized]


def sample_audit_payload() -> dict[str, Any]:
    audits = audit_demo_sample_websites()
    total_checks = sum(len(audit.checks) for audit in audits)
    passed_checks = sum(sum(1 for check in audit.checks if check.passed) for audit in audits)
    critical_failed = sum(sum(1 for check in audit.checks if not check.passed and check.severity == "critical") for audit in audits)
    return {
        "status": "ready" if critical_failed == 0 else "blocked",
        "total_blueprints": len(audits),
        "ready_blueprints": sum(1 for audit in audits if audit.passed),
        "total_checks": total_checks,
        "passed_checks": passed_checks,
        "critical_failed": critical_failed,
        "audits": [audit.as_dict() for audit in audits],
    }


__all__ = [
    "REQUIRED_SAMPLE_PAGE_SLUGS",
    "SampleBlueprintAudit",
    "SampleFeatureCheck",
    "audit_demo_blueprint_completeness",
    "audit_demo_sample_websites",
    "sample_audit_payload",
]
