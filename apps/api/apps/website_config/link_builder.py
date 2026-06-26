from __future__ import annotations

from typing import Any

from apps.public_site.models import PublicNavigationItem
from apps.website_config.models import FooterLink, PublicLinkGroup

ACADEMIC_ICON_OPTIONS: list[dict[str, str]] = [
    {"key": "home", "label": "Home"},
    {"key": "building", "label": "Institution / campus"},
    {"key": "book", "label": "Academics"},
    {"key": "users", "label": "People / faculty"},
    {"key": "graduation-cap", "label": "Students"},
    {"key": "file-text", "label": "Documents"},
    {"key": "bell", "label": "Notices"},
    {"key": "calendar", "label": "Events / calendar"},
    {"key": "award", "label": "Accreditation"},
    {"key": "shield", "label": "Compliance / RTI"},
    {"key": "image", "label": "Gallery"},
    {"key": "phone", "label": "Contact"},
    {"key": "external-link", "label": "External portal"},
]

RECOMMENDED_NAVIGATION_ITEMS: list[dict[str, Any]] = [
    {"label": "Home", "url": "/{tenant}", "menu_area": "main", "link_type": "internal", "sequence": 10, "icon_key": "home"},
    {"label": "About", "url": "/{tenant}/pages/about", "menu_area": "main", "link_type": "internal", "sequence": 20, "icon_key": "building"},
    {"label": "Administration", "url": "/{tenant}/search?q=administration", "menu_area": "main", "link_type": "internal", "sequence": 30, "icon_key": "users"},
    {"label": "Academics", "url": "/{tenant}/search?q=academics", "menu_area": "main", "link_type": "internal", "sequence": 40, "icon_key": "book"},
    {"label": "Departments", "url": "/{tenant}/search?q=department", "menu_area": "main", "link_type": "internal", "sequence": 50, "icon_key": "building"},
    {"label": "Admissions", "url": "/{tenant}/admissions", "menu_area": "main", "link_type": "internal", "sequence": 60, "icon_key": "graduation-cap"},
    {"label": "Examinations", "url": "/{tenant}/pages/examinations", "menu_area": "main", "link_type": "internal", "sequence": 70, "icon_key": "file-text"},
    {"label": "Research", "url": "/{tenant}/pages/research", "menu_area": "main", "link_type": "internal", "sequence": 80, "icon_key": "award"},
    {"label": "Student Corner", "url": "/{tenant}/search?q=student", "menu_area": "main", "link_type": "internal", "sequence": 90, "icon_key": "graduation-cap"},
    {"label": "UGC Disclosures", "url": "/{tenant}/disclosures", "menu_area": "main", "link_type": "internal", "sequence": 100, "icon_key": "shield"},
    {"label": "Notices", "url": "/{tenant}/notices", "menu_area": "topbar", "link_type": "internal", "sequence": 10, "icon_key": "bell"},
    {"label": "Documents", "url": "/{tenant}/documents", "menu_area": "topbar", "link_type": "internal", "sequence": 20, "icon_key": "file-text"},
    {"label": "Gallery", "url": "/{tenant}/gallery", "menu_area": "topbar", "link_type": "internal", "sequence": 30, "icon_key": "image"},
    {"label": "Contact", "url": "/{tenant}/contact", "menu_area": "topbar", "link_type": "internal", "sequence": 40, "icon_key": "phone"},
    {"label": "Search", "url": "/{tenant}/search", "menu_area": "mobile_quick", "link_type": "internal", "sequence": 10, "icon_key": "external-link"},
]

RECOMMENDED_FOOTER_COLUMNS: list[dict[str, Any]] = [
    {
        "title": "Institution",
        "sequence": 10,
        "links": [
            {"label": "About", "url": "/{tenant}/pages/about", "link_type": "internal_page", "sequence": 10},
            {"label": "Administration", "url": "/{tenant}/search?q=administration", "link_type": "internal_page", "sequence": 20},
            {"label": "Departments", "url": "/{tenant}/search?q=department", "link_type": "internal_page", "sequence": 30},
        ],
    },
    {
        "title": "Student Information",
        "sequence": 20,
        "links": [
            {"label": "Admissions", "url": "/{tenant}/admissions", "link_type": "internal_page", "sequence": 10},
            {"label": "Examinations", "url": "/{tenant}/pages/examinations", "link_type": "internal_page", "sequence": 20},
            {"label": "Scholarships", "url": "/{tenant}/search?q=scholarship", "link_type": "internal_page", "sequence": 30},
        ],
    },
    {
        "title": "Public Information",
        "sequence": 30,
        "links": [
            {"label": "UGC Public Self Disclosure", "url": "/{tenant}/disclosures", "link_type": "internal_page", "sequence": 10},
            {"label": "RTI", "url": "/{tenant}/pages/rti", "link_type": "internal_page", "sequence": 20},
            {"label": "Tenders", "url": "/{tenant}/notices?notice_type=tender", "link_type": "internal_page", "sequence": 30},
            {"label": "Contact", "url": "/{tenant}/contact", "link_type": "internal_page", "sequence": 40},
        ],
    },
]

RECOMMENDED_QUICK_LINK_GROUPS: list[dict[str, Any]] = [
    {
        "name": "Homepage shortcuts",
        "area": "homepage",
        "audience": "public",
        "sequence": 10,
        "links": [
            {"label": "Admission", "url": "/{tenant}/admissions", "icon_key": "graduation-cap", "sequence": 10},
            {"label": "Examination", "url": "/{tenant}/pages/examinations", "icon_key": "file-text", "sequence": 20},
            {"label": "Syllabus", "url": "/{tenant}/search?q=syllabus", "icon_key": "book", "sequence": 30},
            {"label": "UGC Disclosure", "url": "/{tenant}/disclosures", "icon_key": "shield", "sequence": 40},
            {"label": "Notices", "url": "/{tenant}/notices", "icon_key": "bell", "sequence": 50},
            {"label": "Contact", "url": "/{tenant}/contact", "icon_key": "phone", "sequence": 60},
        ],
    },
    {
        "name": "Student zone",
        "area": "student_zone",
        "audience": "student",
        "sequence": 20,
        "links": [
            {"label": "Academic Calendar", "url": "/{tenant}/pages/academic-calendar", "icon_key": "calendar", "sequence": 10},
            {"label": "Timetable", "url": "/{tenant}/search?q=timetable", "icon_key": "calendar", "sequence": 20},
            {"label": "Library", "url": "/{tenant}/pages/library", "icon_key": "book", "sequence": 30},
            {"label": "Grievance", "url": "/{tenant}/pages/grievance", "icon_key": "shield", "sequence": 40},
        ],
    },
]


def _choice_payload(choices) -> list[dict[str, str]]:
    return [{"key": key, "label": label} for key, label in choices]


def _tokenize(items: list[dict[str, Any]], tenant_slug: str) -> list[dict[str, Any]]:
    tokenized: list[dict[str, Any]] = []
    for item in items:
        row = {}
        for key, value in item.items():
            if isinstance(value, str):
                row[key] = value.replace("/{tenant}", f"/{tenant_slug}").replace("{tenant}", tenant_slug)
            elif isinstance(value, list):
                row[key] = _tokenize(value, tenant_slug)
            else:
                row[key] = value
        tokenized.append(row)
    return tokenized


def link_builder_catalog_payload(tenant) -> dict[str, Any]:
    """No-code menu/footer/shortcut editor metadata for the dashboard.

    This intentionally returns plain labels, samples, and recommended academic
    structures so non-technical master admins can build menus without JSON.
    """

    return {
        "menu_areas": _choice_payload(PublicNavigationItem.MenuArea.choices),
        "navigation_link_types": _choice_payload(PublicNavigationItem.LinkType.choices),
        "footer_link_types": _choice_payload(FooterLink.LinkType.choices),
        "quick_link_areas": _choice_payload(PublicLinkGroup.Area.choices),
        "audiences": _choice_payload(PublicLinkGroup.Audience.choices),
        "icons": ACADEMIC_ICON_OPTIONS,
        "recommended_navigation": _tokenize(RECOMMENDED_NAVIGATION_ITEMS, tenant.slug),
        "recommended_footer": _tokenize(RECOMMENDED_FOOTER_COLUMNS, tenant.slug),
        "recommended_quick_link_groups": _tokenize(RECOMMENDED_QUICK_LINK_GROUPS, tenant.slug),
        "help": {
            "main_menu": "Use 6 to 9 main menu roots. Put detailed items below parent menus.",
            "topbar": "Use for urgent public links such as notices, contact, downloads, and gallery.",
            "footer": "Use grouped public information, student information, compliance, and contact links.",
            "quick_links": "Use short action-oriented links for the homepage and mobile users.",
        },
    }
