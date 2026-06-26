from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import re
from typing import Any
from urllib.parse import unquote, urlparse

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Max
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from apps.documents.models import FileAsset
from apps.public_site.models import ContactDirectoryEntry, ContentStatus as PublicContentStatus, GalleryAlbum, GalleryImage, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant, TenantSettings, TenantTheme

from .models import (
    FooterColumn,
    FooterLink,
    HomepageSection,
    PageTypeCatalog,
    PublicLinkGroup,
    PublicPageTemplateField,
    PublicQuickLink,
    ReusableContentBlock,
    ContentTranslation,
    ContentVersion,
    ContentStatus,
    WebsiteConfig,
    WebsiteTemplatePreset,
)

DEFAULT_PRESET_KEY = "university_classic"

DEFAULT_TEMPLATE_PRESETS: list[dict[str, Any]] = [
    {
        "key": "university_classic",
        "name": "University Classic",
        "institution_type": WebsiteTemplatePreset.InstitutionType.UNIVERSITY,
        "description": "A broad university website structure with UGC disclosure, academics, notices, gallery, and contact blocks.",
        "default_theme": {"primary_color": "#1d4ed8", "secondary_color": "#0f172a", "accent_color": "#f59e0b", "font_family": "Inter"},
        "default_navigation": [
            {"label": "Home", "url": "/{tenant}", "sequence": 1, "link_type": "internal"},
            {"label": "About", "url": "/{tenant}/pages/about", "sequence": 2, "link_type": "internal"},
            {"label": "Academics", "url": "/{tenant}/search?q=academics", "sequence": 3, "link_type": "internal"},
            {"label": "UGC Disclosures", "url": "/{tenant}/disclosures", "sequence": 4, "link_type": "internal"},
            {"label": "Notices", "url": "/{tenant}/notices", "sequence": 5, "link_type": "internal"},
            {"label": "Gallery", "url": "/{tenant}/gallery", "sequence": 6, "link_type": "internal"},
            {"label": "Search", "url": "/{tenant}/search", "sequence": 7, "link_type": "internal"},
        ],
        "default_homepage_sections": [
            {
                "section_key": "hero",
                "title": "Welcome to {tenant_name}",
                "subtitle": "A configurable public website for institutional identity, compliance, and student information.",
                "section_type": HomepageSection.SectionType.HERO_SLIDER,
                "source_type": HomepageSection.SourceType.MANUAL,
                "sequence": 1,
                "content": {"slides": [{"title": "{tenant_name}", "summary": "Configure this hero section from the website builder."}]},
            },
            {
                "section_key": "notice_ticker",
                "title": "Latest notices",
                "section_type": HomepageSection.SectionType.NOTICE_TICKER,
                "source_type": HomepageSection.SourceType.NOTICES,
                "sequence": 2,
                "source_query": {"limit": 8, "status": "published"},
            },
            {
                "section_key": "quick_links",
                "title": "Quick links",
                "section_type": HomepageSection.SectionType.QUICK_LINKS,
                "source_type": HomepageSection.SourceType.MANUAL,
                "sequence": 3,
            },
            {
                "section_key": "ugc_disclosure",
                "title": "UGC Public Self Disclosure",
                "section_type": HomepageSection.SectionType.DOCUMENT_LIST,
                "source_type": HomepageSection.SourceType.DISCLOSURES,
                "sequence": 4,
                "source_query": {"limit": 10},
            },
            {
                "section_key": "gallery_strip",
                "title": "Campus gallery",
                "section_type": HomepageSection.SectionType.GALLERY_STRIP,
                "source_type": HomepageSection.SourceType.GALLERY,
                "sequence": 5,
                "source_query": {"limit": 6},
            },
        ],
        "default_footer": [
            {
                "title": "Important Links",
                "sequence": 1,
                "links": [
                    {"label": "UGC Self Disclosure", "url": "/{tenant}/disclosures", "sequence": 1},
                    {"label": "Notices", "url": "/{tenant}/notices", "sequence": 2},
                    {"label": "Contact", "url": "/{tenant}/contact", "sequence": 3, "link_type": FooterLink.LinkType.ANCHOR},
                ],
            },
            {
                "title": "Student Corner",
                "sequence": 2,
                "links": [
                    {"label": "Admissions", "url": "/{tenant}/notices", "sequence": 1},
                    {"label": "Examination", "url": "/{tenant}/search?q=exam", "sequence": 2},
                    {"label": "Syllabus", "url": "/{tenant}/search?q=syllabus", "sequence": 3},
                ],
            },
        ],
        "default_page_types": ["generic_page", "about_institution", "contact_page", "admission_page", "examination_page"],
    },
    {
        "key": "hindi_state_university",
        "name": "Hindi State University",
        "institution_type": WebsiteTemplatePreset.InstitutionType.STATE_UNIVERSITY,
        "description": "A bilingual-ready preset for Indian state universities where Hindi is a first-class public website language.",
        "default_theme": {"primary_color": "#b45309", "secondary_color": "#111827", "accent_color": "#facc15", "font_family": "Inter"},
        "default_navigation": [
            {"label": "मुख्य पृष्ठ", "url": "/{tenant}", "sequence": 1, "link_type": "internal"},
            {"label": "विश्वविद्यालय", "url": "/{tenant}/pages/about", "sequence": 2, "link_type": "internal"},
            {"label": "UGC प्रकटीकरण", "url": "/{tenant}/disclosures", "sequence": 3, "link_type": "internal"},
            {"label": "सूचनाएँ", "url": "/{tenant}/notices", "sequence": 4, "link_type": "internal"},
            {"label": "संपर्क", "url": "/{tenant}/contact", "sequence": 5, "link_type": "anchor"},
        ],
        "default_homepage_sections": [
            {"section_key": "hero", "title": "{tenant_name}", "subtitle": "हिंदी और अंग्रेज़ी के लिए तैयार सार्वजनिक वेबसाइट", "section_type": HomepageSection.SectionType.HERO_SLIDER, "source_type": HomepageSection.SourceType.MANUAL, "sequence": 1},
            {"section_key": "notice_ticker", "title": "ताज़ा सूचनाएँ", "section_type": HomepageSection.SectionType.NOTICE_TICKER, "source_type": HomepageSection.SourceType.NOTICES, "sequence": 2},
            {"section_key": "quick_links", "title": "त्वरित लिंक", "section_type": HomepageSection.SectionType.QUICK_LINKS, "source_type": HomepageSection.SourceType.MANUAL, "sequence": 3},
        ],
        "default_footer": [{"title": "महत्वपूर्ण लिंक", "sequence": 1, "links": [{"label": "UGC प्रकटीकरण", "url": "/{tenant}/disclosures", "sequence": 1}, {"label": "सूचनाएँ", "url": "/{tenant}/notices", "sequence": 2}]}],
        "default_page_types": ["generic_page", "about_institution", "contact_page"],
    },
    {
        "key": "minimal_college",
        "name": "Minimal College",
        "institution_type": WebsiteTemplatePreset.InstitutionType.AFFILIATED_COLLEGE,
        "description": "A lean college website preset for quick local onboarding.",
        "default_theme": {"primary_color": "#047857", "secondary_color": "#064e3b", "accent_color": "#f59e0b", "font_family": "Inter"},
        "default_navigation": [
            {"label": "Home", "url": "/{tenant}", "sequence": 1, "link_type": "internal"},
            {"label": "About", "url": "/{tenant}/pages/about", "sequence": 2, "link_type": "internal"},
            {"label": "Notices", "url": "/{tenant}/notices", "sequence": 3, "link_type": "internal"},
            {"label": "Contact", "url": "/{tenant}/contact", "sequence": 4, "link_type": "anchor"},
        ],
        "default_homepage_sections": [
            {"section_key": "hero", "title": "{tenant_name}", "section_type": HomepageSection.SectionType.HERO_SLIDER, "source_type": HomepageSection.SourceType.MANUAL, "sequence": 1},
            {"section_key": "quick_links", "title": "Quick links", "section_type": HomepageSection.SectionType.QUICK_LINKS, "source_type": HomepageSection.SourceType.MANUAL, "sequence": 2},
        ],
        "default_footer": [{"title": "College Links", "sequence": 1, "links": [{"label": "Notices", "url": "/{tenant}/notices", "sequence": 1}, {"label": "Gallery", "url": "/{tenant}/gallery", "sequence": 2}]}],
        "default_page_types": ["generic_page", "about_institution", "contact_page"],
    },
]

DEFAULT_PAGE_TYPES: list[dict[str, Any]] = [
    {"key": "generic_page", "name": "Generic page", "description": "Flexible public content page for information that does not need a special template.", "fields": [
        {"field_key": "body", "label": "Body", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "attachment", "label": "Public attachment", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 2},
    ]},
    {"key": "about_institution", "name": "About institution", "description": "Institution history, status, vision, mission, jurisdiction, and statutory identity.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "established_year", "label": "Established year", "field_type": PublicPageTemplateField.FieldType.NUMBER, "required": False, "sequence": 2},
        {"field_key": "vision", "label": "Vision", "field_type": PublicPageTemplateField.FieldType.LONG_TEXT, "required": False, "sequence": 3},
        {"field_key": "mission", "label": "Mission", "field_type": PublicPageTemplateField.FieldType.LONG_TEXT, "required": False, "sequence": 4},
        {"field_key": "recognition", "label": "Recognition / approval details", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 5},
    ]},
    {"key": "authority_profile", "name": "Authority profile", "description": "Vice-Chancellor, Principal, Registrar, Dean, Director, Controller, or statutory authority profile.", "fields": [
        {"field_key": "name", "label": "Name", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": True, "sequence": 1},
        {"field_key": "designation", "label": "Designation", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": True, "sequence": 2},
        {"field_key": "portrait", "label": "Portrait image", "field_type": PublicPageTemplateField.FieldType.IMAGE, "required": False, "sequence": 3},
        {"field_key": "message", "label": "Message", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 4},
        {"field_key": "email", "label": "Email", "field_type": PublicPageTemplateField.FieldType.EMAIL, "required": False, "sequence": 5},
    ]},
    {"key": "organogram_page", "name": "Organogram", "description": "Administrative or academic hierarchy page.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "chart", "label": "Organogram items", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "department_page", "name": "Department / school / centre", "description": "Department, school, faculty, centre, or cell profile page.", "fields": [
        {"field_key": "department_code", "label": "Code", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 1},
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 2},
        {"field_key": "hod", "label": "Head / coordinator", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 3},
        {"field_key": "programmes", "label": "Programmes offered", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 4},
        {"field_key": "faculty_members", "label": "Faculty / staff list", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 5},
    ]},
    {"key": "program_page", "name": "Academic programme", "description": "Programme page for UG, PG, diploma, certificate, PhD, or professional course.", "fields": [
        {"field_key": "level", "label": "Level", "field_type": PublicPageTemplateField.FieldType.SELECT, "required": True, "sequence": 1, "validation": {"choices": ["UG", "PG", "Diploma", "Certificate", "PhD", "Integrated", "Professional"]}},
        {"field_key": "duration", "label": "Duration", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 2},
        {"field_key": "intake", "label": "Intake", "field_type": PublicPageTemplateField.FieldType.NUMBER, "required": False, "sequence": 3},
        {"field_key": "eligibility", "label": "Eligibility", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 4},
        {"field_key": "programme_outcomes", "label": "Programme outcomes", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 5},
        {"field_key": "scheme_or_syllabus", "label": "Scheme / syllabus document", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 6},
    ]},
    {"key": "syllabus_page", "name": "Syllabus", "description": "Syllabus and curriculum document listing.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "documents", "label": "Syllabus documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 2},
    ]},
    {"key": "academic_calendar_page", "name": "Academic calendar", "description": "Academic calendar and holiday list page.", "fields": [
        {"field_key": "academic_year", "label": "Academic year", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": True, "sequence": 1},
        {"field_key": "calendar_file", "label": "Calendar file", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 2},
        {"field_key": "important_dates", "label": "Important dates", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "timetable_page", "name": "Timetable", "description": "Class timetable or public schedule page.", "fields": [
        {"field_key": "session", "label": "Session", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 1},
        {"field_key": "documents", "label": "Timetable documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "faculty_profile", "name": "Faculty profile", "description": "Individual faculty profile with teaching, research, contact, and publications.", "fields": [
        {"field_key": "name", "label": "Name", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": True, "sequence": 1},
        {"field_key": "designation", "label": "Designation", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": True, "sequence": 2},
        {"field_key": "department", "label": "Department", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 3},
        {"field_key": "email", "label": "Email", "field_type": PublicPageTemplateField.FieldType.EMAIL, "required": False, "sequence": 4},
        {"field_key": "profile_photo", "label": "Profile photo", "field_type": PublicPageTemplateField.FieldType.IMAGE, "required": False, "sequence": 5},
        {"field_key": "specialization", "label": "Specialization", "field_type": PublicPageTemplateField.FieldType.LONG_TEXT, "required": False, "sequence": 6},
        {"field_key": "publications", "label": "Publications", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 7},
    ]},
    {"key": "staff_directory", "name": "Staff directory", "description": "Administrative, technical, library, laboratory, or support staff directory.", "fields": [
        {"field_key": "office", "label": "Office / section", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 1},
        {"field_key": "members", "label": "Staff members", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 2},
    ]},
    {"key": "admission_page", "name": "Admissions information", "description": "Public admission link, dates, notices, brochure/document links, and contact details. This is not a full admission ERP workflow.", "fields": [
        {"field_key": "session", "label": "Admission session", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 1},
        {"field_key": "overview", "label": "Admission notice / overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 2},
        {"field_key": "admission_link", "label": "Admission link / external portal", "field_type": PublicPageTemplateField.FieldType.URL, "required": False, "sequence": 3},
        {"field_key": "eligibility", "label": "Eligibility / instructions", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 4},
        {"field_key": "process", "label": "How to apply / guidance", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 5},
        {"field_key": "prospectus", "label": "Prospectus / brochure document", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 6},
        {"field_key": "fee_structure", "label": "Fee structure document", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 7},
        {"field_key": "important_dates", "label": "Important dates", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 8},
        {"field_key": "links", "label": "Notice / help links", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 9},
        {"field_key": "contact_person", "label": "Admission contact person / office", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 10},
        {"field_key": "contact_email", "label": "Admission contact email", "field_type": PublicPageTemplateField.FieldType.EMAIL, "required": False, "sequence": 11},
        {"field_key": "contact_phone", "label": "Admission contact phone", "field_type": PublicPageTemplateField.FieldType.PHONE, "required": False, "sequence": 12},
        {"field_key": "office_hours", "label": "Office hours", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 13},
    ]},
    {"key": "examination_page", "name": "Examination page", "description": "Public examination information, timetable, forms, results, ordinances, and helpdesk.", "fields": [
        {"field_key": "exam_overview", "label": "Exam overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "exam_timetable", "label": "Exam timetable file", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 2},
        {"field_key": "result_links", "label": "Result links", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
        {"field_key": "forms", "label": "Forms", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 4},
    ]},
    {"key": "research_page", "name": "Research page", "description": "Research areas, projects, publications, patents, facilities, consultancy, and collaborations.", "fields": [
        {"field_key": "research_areas", "label": "Research areas", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 1},
        {"field_key": "projects", "label": "Projects", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
        {"field_key": "publications", "label": "Publications", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
        {"field_key": "patents", "label": "Patents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 4},
    ]},
    {"key": "mou_collaboration_page", "name": "MoU / collaboration", "description": "Institutional MoUs, national/international collaborations, and industry linkages.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "mous", "label": "MoUs / collaborations", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "central_facility_page", "name": "Central facility", "description": "Central library, instrumentation, computer centre, sports, lab, hostel, or other facility page.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "facilities", "label": "Facility details", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
        {"field_key": "contact_person", "label": "Contact person", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 3},
    ]},
    {"key": "disclosure_page", "name": "Disclosure page", "description": "Structured compliance or statutory public page.", "fields": [
        {"field_key": "disclosure_body", "label": "Disclosure body", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "documents", "label": "Disclosure documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "ugc_public_self_disclosure", "name": "UGC public self-disclosure", "description": "Single page/index for UGC public self-disclosure items and supporting documents.", "fields": [
        {"field_key": "disclosure_body", "label": "Disclosure introduction", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "documents", "label": "Disclosure matrix / documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 2},
    ]},
    {"key": "iqac_page", "name": "IQAC", "description": "Internal Quality Assurance Cell page with members, minutes, AQAR, SSR, and quality initiatives.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "members", "label": "Members", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
        {"field_key": "documents", "label": "AQAR / SSR / minutes", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "naac_page", "name": "NAAC", "description": "NAAC accreditation profile, grade, SSR, DVV, AQAR, and certificates.", "fields": [
        {"field_key": "grade", "label": "Grade / cycle", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 1},
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 2},
        {"field_key": "documents", "label": "NAAC documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "nirf_page", "name": "NIRF", "description": "NIRF ranking, submitted data, and reports.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "documents", "label": "NIRF documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "aishe_page", "name": "AISHE", "description": "AISHE code, certificates, and public details.", "fields": [
        {"field_key": "aishe_code", "label": "AISHE code", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 1},
        {"field_key": "documents", "label": "AISHE documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "rti_page", "name": "RTI", "description": "Right to Information details, PIO/APIO, disclosures, and application process.", "fields": [
        {"field_key": "pio_details", "label": "PIO / APIO details", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 1},
        {"field_key": "application_process", "label": "Application process", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 2},
    ]},
    {"key": "committee_page", "name": "Committee / cell", "description": "Statutory committee, council, board, cell, or grievance body page.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "members", "label": "Members", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 2},
        {"field_key": "documents", "label": "Orders / minutes / reports", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "grievance_page", "name": "Grievance redressal", "description": "Student/staff grievance, ombudsman, helpline, and escalation details.", "fields": [
        {"field_key": "process", "label": "Process", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "committee", "label": "Committee / officers", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
        {"field_key": "links", "label": "Complaint links", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "student_service_page", "name": "Student service", "description": "Scholarship, hostel, library, sports, placement, counselling, NSS/NCC, or student welfare page.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "services", "label": "Services", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
        {"field_key": "links", "label": "Useful links", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "scholarship_page", "name": "Scholarship / fellowship", "description": "Scholarship, fellowship, freeship, and financial support information.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "schemes", "label": "Schemes", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "library_page", "name": "Library", "description": "Library profile, resources, timings, rules, digital access, and contacts.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 1},
        {"field_key": "office_hours", "label": "Timings", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 2},
        {"field_key": "resources", "label": "Resources", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 3},
    ]},
    {"key": "alumni_page", "name": "Alumni", "description": "Alumni association, registration, achievements, and events.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "links", "label": "Alumni links", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "tender_page", "name": "Tender / procurement", "description": "Tender, NIQ, quotation, procurement, corrigendum, and award information.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "documents", "label": "Tender documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "recruitment_page", "name": "Recruitment", "description": "Recruitment, project jobs, interview schedules, results, and appointment notices.", "fields": [
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "notices", "label": "Recruitment notices", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 2},
    ]},
    {"key": "notice_board_page", "name": "Notice board", "description": "Central notice board or category-wise notice listing page.", "fields": [
        {"field_key": "categories", "label": "Notice categories", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 1},
    ]},
    {"key": "event_page", "name": "Event / conference", "description": "Event, seminar, workshop, conference, celebration, or activity page.", "fields": [
        {"field_key": "event_date", "label": "Event date", "field_type": PublicPageTemplateField.FieldType.DATE, "required": False, "sequence": 1},
        {"field_key": "venue", "label": "Venue", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 2},
        {"field_key": "overview", "label": "Overview", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": True, "sequence": 3},
        {"field_key": "gallery_items", "label": "Gallery items", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 4},
    ]},
    {"key": "gallery_page", "name": "Gallery page", "description": "Photo or video gallery listing page.", "fields": [
        {"field_key": "gallery_items", "label": "Gallery items", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": False, "sequence": 1},
    ]},
    {"key": "download_page", "name": "Downloads", "description": "Forms, circulars, ordinances, policies, handbooks, and other public downloads.", "fields": [
        {"field_key": "documents", "label": "Download documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 1},
    ]},
    {"key": "policy_page", "name": "Policy page", "description": "Institutional policy page.", "fields": [
        {"field_key": "policy_document", "label": "Policy document", "field_type": PublicPageTemplateField.FieldType.FILE, "required": False, "sequence": 1},
        {"field_key": "body", "label": "Policy summary", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 2},
    ]},
    {"key": "ordinance_page", "name": "Ordinance / statute", "description": "Ordinance, statute, regulation, rule, act, or code page.", "fields": [
        {"field_key": "documents", "label": "Documents", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 1},
    ]},
    {"key": "contact_page", "name": "Contact page", "description": "Institution contact, address, map, office hours, and helplines.", "fields": [
        {"field_key": "address", "label": "Address", "field_type": PublicPageTemplateField.FieldType.RICH_TEXT_LIMITED, "required": False, "sequence": 1},
        {"field_key": "phone", "label": "Phone", "field_type": PublicPageTemplateField.FieldType.PHONE, "required": False, "sequence": 2},
        {"field_key": "email", "label": "Email", "field_type": PublicPageTemplateField.FieldType.EMAIL, "required": False, "sequence": 3},
        {"field_key": "office_hours", "label": "Office hours", "field_type": PublicPageTemplateField.FieldType.SHORT_TEXT, "required": False, "sequence": 4},
        {"field_key": "map_link", "label": "Map link", "field_type": PublicPageTemplateField.FieldType.URL, "required": False, "sequence": 5},
    ]},
    {"key": "faq_page", "name": "FAQ", "description": "Frequently asked questions for admissions, exams, hostel, library, or general queries.", "fields": [
        {"field_key": "questions", "label": "Questions", "field_type": PublicPageTemplateField.FieldType.REPEATER, "required": True, "sequence": 1},
    ]},
]


DISALLOWED_CUSTOM_HTML_TOKENS = ("<script", "</script", "<iframe", "<form", "<object", "<embed", "javascript:", " onerror=", " onclick=", " onload=")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
URL_PREFIXES = ("http://", "https://", "/", "#")

REQUIRED_WEBSITE_PAGE_RULES: list[dict[str, Any]] = [
    {
        "key": "about",
        "title": "About institution page",
        "severity": "critical",
        "page_type_keys": ["about_institution"],
        "slugs": ["about", "about-us", "about-institution"],
        "public_path": "pages/about",
        "dashboard_path": "/dashboard/website/pages",
    },
    {
        "key": "contact",
        "title": "Contact page or directory",
        "severity": "critical",
        "page_type_keys": ["contact_page"],
        "slugs": ["contact", "contact-us"],
        "public_path": "contact",
        "dashboard_path": "/dashboard/public-content",
    },
    {
        "key": "ugc_disclosure",
        "title": "UGC public self disclosure",
        "severity": "critical",
        "page_type_keys": ["disclosure_page"],
        "slugs": ["ugc-disclosure", "self-disclosure", "disclosures"],
        "public_path": "disclosures",
        "dashboard_path": "/dashboard/compliance",
    },
    {
        "key": "notices",
        "title": "Public notices",
        "severity": "warning",
        "page_type_keys": [],
        "slugs": [],
        "public_path": "notices",
        "dashboard_path": "/dashboard/public-content",
    },
    {
        "key": "admissions",
        "title": "Admissions information page",
        "severity": "warning",
        "page_type_keys": ["admission_page"],
        "slugs": ["admissions", "admission"],
        "public_path": "pages/admissions",
        "dashboard_path": "/dashboard/website/pages",
    },
    {
        "key": "examinations",
        "title": "Examination information page",
        "severity": "warning",
        "page_type_keys": ["examination_page"],
        "slugs": ["examinations", "exams", "examination"],
        "public_path": "pages/examinations",
        "dashboard_path": "/dashboard/website/pages",
    },
]


def _field_schema(field: PublicPageTemplateField) -> dict[str, Any]:
    return {
        "field_key": field.field_key,
        "label": field.label,
        "field_type": field.field_type,
        "required": field.required,
        "help_text": field.help_text,
        "validation": field.validation or {},
        "sequence": field.sequence,
    }


def _default_page_type_schema(page_type_key: str | None) -> dict[str, Any]:
    key = page_type_key or "generic_page"
    row = next((item for item in DEFAULT_PAGE_TYPES if item["key"] == key), None)
    if row is None:
        row = next((item for item in DEFAULT_PAGE_TYPES if item["key"] == "generic_page"), None)
    if row is None:
        return {"key": "generic_page", "name": "Generic page", "description": "", "requires_approval": True, "fields": []}
    return {
        "key": row["key"],
        "name": row.get("name", row["key"]),
        "description": row.get("description", ""),
        "requires_approval": row.get("requires_approval", True),
        "fields": [
            {
                "field_key": field["field_key"],
                "label": field.get("label", field["field_key"]),
                "field_type": field.get("field_type"),
                "required": field.get("required", False),
                "help_text": field.get("help_text", ""),
                "validation": field.get("validation", {}),
                "sequence": field.get("sequence", 0),
            }
            for field in row.get("fields", [])
        ],
    }


def page_type_schema(page_type_key: str | None, *, ensure: bool = True) -> dict[str, Any]:
    if ensure:
        ensure_page_type_catalog()
    key = page_type_key or "generic_page"
    page_type = (
        PageTypeCatalog.objects.prefetch_related("fields")
        .filter(key=key, is_active=True)
        .first()
    )
    if page_type is None:
        page_type = (
            PageTypeCatalog.objects.prefetch_related("fields")
            .filter(key="generic_page", is_active=True)
            .first()
        )
    if page_type is None:
        return _default_page_type_schema(key)
    fields = [
        _field_schema(field)
        for field in page_type.fields.filter(is_active=True).order_by("sequence", "field_key")
    ]
    return {
        "id": str(page_type.id),
        "key": page_type.key,
        "name": page_type.name,
        "description": page_type.description,
        "requires_approval": page_type.requires_approval,
        "fields": fields,
    }


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict, set)):
        return len(value) == 0
    return False


def _field_error_for_value(field: dict[str, Any], value: Any) -> str | None:
    if _is_blank(value):
        return None
    field_type = field.get("field_type")
    validation = field.get("validation") or {}

    if field_type == PublicPageTemplateField.FieldType.NUMBER:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "Must be a valid number."
        if "min" in validation and number < float(validation["min"]):
            return f"Must be at least {validation['min']}."
        if "max" in validation and number > float(validation["max"]):
            return f"Must be at most {validation['max']}."

    if field_type == PublicPageTemplateField.FieldType.DATE and parse_date(str(value)) is None:
        return "Must be a valid date in YYYY-MM-DD format."

    if field_type == PublicPageTemplateField.FieldType.DATETIME and parse_datetime(str(value)) is None:
        return "Must be a valid ISO date-time."

    if field_type == PublicPageTemplateField.FieldType.URL:
        if not isinstance(value, str) or not value.strip().startswith(URL_PREFIXES):
            return "Must be a valid URL, absolute path, or anchor."

    if field_type == PublicPageTemplateField.FieldType.EMAIL:
        if not isinstance(value, str) or EMAIL_RE.match(value.strip()) is None:
            return "Must be a valid email address."

    if field_type == PublicPageTemplateField.FieldType.BOOLEAN and not isinstance(value, bool):
        return "Must be true or false."

    if field_type == PublicPageTemplateField.FieldType.REPEATER and not isinstance(value, list):
        return "Must be a list."

    if field_type == PublicPageTemplateField.FieldType.JSON_LIMITED and not isinstance(value, (dict, list)):
        return "Must be a JSON object or list."

    if field_type == PublicPageTemplateField.FieldType.SELECT:
        choices = validation.get("choices") or []
        if choices and value not in choices:
            return f"Must be one of: {', '.join(map(str, choices))}."

    if field_type == PublicPageTemplateField.FieldType.MULTI_SELECT:
        choices = validation.get("choices") or []
        if not isinstance(value, list):
            return "Must be a list of choices."
        if choices:
            invalid = [item for item in value if item not in choices]
            if invalid:
                return f"Invalid choices: {', '.join(map(str, invalid))}."

    max_length = validation.get("max_length")
    if max_length and isinstance(value, str) and len(value) > int(max_length):
        return f"Must be at most {max_length} characters."

    return None


def validate_structured_page_fields(
    page_type_key: str | None,
    structured_content: dict[str, Any] | None,
    *,
    content_body: str = "",
    tenant: Tenant | None = None,
    require_public_media: bool = False,
    ensure_catalog: bool = True,
) -> dict[str, Any]:
    schema = page_type_schema(page_type_key, ensure=ensure_catalog)
    content = structured_content or {}
    missing: list[dict[str, str]] = []
    field_errors: dict[str, str] = {}
    warnings: list[str] = []

    if not isinstance(content, dict):
        return {
            "page_type": schema,
            "missing_required_fields": [],
            "field_errors": {"structured_content": "Structured content must be a JSON object."},
            "warnings": [],
            "publish_ready": False,
        }

    known_fields = {field["field_key"]: field for field in schema.get("fields", [])}
    unknown_keys = sorted(set(content.keys()) - set(known_fields.keys()))
    if unknown_keys:
        warnings.append("Unknown structured fields will be stored but may not render in the selected page template: " + ", ".join(unknown_keys))

    for field in schema.get("fields", []):
        key = field["field_key"]
        value = content.get(key)
        if key == "body" and _is_blank(value) and content_body.strip():
            value = content_body
        if field.get("required") and _is_blank(value):
            missing.append({"field_key": key, "label": field.get("label", key)})
            continue
        error = _field_error_for_value(field, value)
        if error:
            field_errors[key] = error
        if field.get("field_type") in {PublicPageTemplateField.FieldType.IMAGE, PublicPageTemplateField.FieldType.FILE}:
            media_error = _media_error_for_reference(tenant, value, require_public=require_public_media)
            if media_error:
                field_errors[key] = media_error

    return {
        "page_type": schema,
        "missing_required_fields": missing,
        "field_errors": field_errors,
        "warnings": warnings,
        "publish_ready": not missing and not field_errors,
    }


def structured_page_preview_payload(tenant: Tenant, page: PublicPage, *, ensure_catalog: bool = True) -> dict[str, Any]:
    readiness = validate_structured_page_fields(
        page.page_type_key,
        page.structured_content or {},
        content_body=page.content_body or "",
        tenant=tenant,
        require_public_media=page.status == PublicContentStatus.PUBLISHED,
        ensure_catalog=ensure_catalog,
    )
    schema = readiness["page_type"]
    rendered_blocks = []
    for field in schema.get("fields", []):
        key = field["field_key"]
        value = (page.structured_content or {}).get(key)
        if key == "body" and _is_blank(value):
            value = page.content_body
        if not _is_blank(value):
            field_type = field.get("field_type")
            rendered_blocks.append({
                "field_key": key,
                "label": field.get("label", key),
                "field_type": field_type,
                "value": media_reference_payload(tenant, value) if field_type in {PublicPageTemplateField.FieldType.IMAGE, PublicPageTemplateField.FieldType.FILE} else value,
            })

    return {
        "tenant": tenant.slug,
        "page": {
            "id": str(page.id),
            "slug": page.slug,
            "title": page.title,
            "summary": page.summary,
            "page_type_key": page.page_type_key,
            "status": page.status,
            "seo_title": page.seo_title,
            "seo_description": page.seo_description,
            "content_body": page.content_body,
            "structured_content": page.structured_content,
            "layout": page.layout,
            "public_url": _tenant_public_url_for_payload(tenant, f"pages/{page.slug}"),
        },
        "schema": schema,
        "validation": {
            "missing_required_fields": readiness["missing_required_fields"],
            "field_errors": readiness["field_errors"],
            "warnings": readiness["warnings"],
            "publish_ready": readiness["publish_ready"],
        },
        "rendered_blocks": rendered_blocks,
    }




def page_publish_check_payload(tenant: Tenant, page: PublicPage) -> dict[str, Any]:
    """Return a clear page-level publish gate for dashboard users.

    This deliberately validates media as public-safe because a page can look
    correct to an admin while still rendering broken images/documents on the
    public site.
    """
    readiness = validate_structured_page_fields(
        page.page_type_key,
        page.structured_content or {},
        content_body=page.content_body or "",
        tenant=tenant,
        require_public_media=True,
    )
    workflow = page_workflow_state(tenant, page)
    warnings = list(readiness.get("warnings", []))
    if workflow.get("latest_status") not in {ContentStatus.APPROVED, ContentStatus.PUBLISHED}:
        warnings.append(
            "This page has not completed the review workflow. You can still publish directly if your role permits it, but review is recommended."
        )
    if not (page.seo_title or page.title).strip():
        warnings.append("SEO title is empty. The page title will be used publicly.")
    if not (page.seo_description or page.summary).strip():
        warnings.append("SEO description or page summary should be added for better search snippets.")

    blocking = []
    for item in readiness.get("missing_required_fields", []):
        blocking.append({
            "key": f"missing_{item.get('field_key', 'field')}",
            "title": f"Missing required field: {item.get('label', item.get('field_key', 'field'))}",
            "detail": "Fill this field before publishing the page.",
        })
    for key, detail in (readiness.get("field_errors") or {}).items():
        blocking.append({
            "key": f"invalid_{key}",
            "title": f"Invalid field: {key}",
            "detail": str(detail),
        })

    publish_ready = bool(readiness.get("publish_ready"))
    return {
        "tenant": tenant.slug,
        "page": {
            "id": str(page.id),
            "slug": page.slug,
            "title": page.title,
            "status": page.status,
            "page_type_key": page.page_type_key,
            "public_url": _tenant_public_url_for_payload(tenant, f"pages/{page.slug}"),
        },
        "status": "ready" if publish_ready else "blocked",
        "publish_ready": publish_ready,
        "blocking_issues": blocking,
        "warnings": warnings,
        "readiness": readiness,
        "workflow_state": workflow,
        "checked_at": timezone.now(),
    }


@transaction.atomic
def publish_page_after_checks(
    tenant: Tenant,
    page: PublicPage,
    *,
    user=None,
    change_summary: str = "",
) -> dict[str, Any]:
    """Directly publish the current page draft only after strict readiness checks."""
    if page.tenant_id != tenant.id:
        raise ValidationError("Page does not belong to this tenant.")
    check = page_publish_check_payload(tenant, page)
    if not check["publish_ready"]:
        raise ValidationError({"page_publish_check": "Page is not publish-ready. Run the publish-check endpoint for detailed blocking issues."})

    page.status = PublicContentStatus.PUBLISHED
    page.published_at = timezone.now()
    if getattr(user, "is_authenticated", False):
        page.updated_by = user
    page.full_clean()
    page.save(update_fields=["status", "published_at", "updated_by", "updated_at"])
    version = create_page_content_version(
        tenant,
        page,
        status=ContentStatus.PUBLISHED,
        user=user,
        change_summary=change_summary or "Published after dashboard readiness check.",
    )
    version.published_by = user if getattr(user, "is_authenticated", False) else None
    version.published_at = page.published_at
    version.save(update_fields=["published_by", "published_at", "updated_at"])
    try:
        from apps.search.services import index_public_page

        index_public_page(page)
    except Exception:
        pass

    return {
        "action": "publish_after_check",
        "page": page_snapshot(page),
        "version": _version_payload(version, page),
        "publish_check": page_publish_check_payload(tenant, page),
        "preview": structured_page_preview_payload(tenant, page),
        "workflow_state": page_workflow_state(tenant, page),
    }


HOMEPAGE_SECTION_EDITOR_CATALOG: dict[str, dict[str, Any]] = {
    "hero_slider": {
        "label": "Hero banner / slider",
        "description": "Top banner with headline, short message, call-to-action buttons, and optional image.",
        "editor_mode": "slides",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 5,
        "item_label": "Slide",
        "content_collection_key": "slides",
        "fields": [
            {"key": "title", "label": "Headline", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Short message", "field_type": "long_text", "required": False},
            {"key": "button_label", "label": "Button label", "field_type": "short_text", "required": False},
            {"key": "url", "label": "Button/page link", "field_type": "url", "required": False},
            {"key": "image_url", "label": "Image URL/path", "field_type": "url", "required": False},
        ],
        "sample_content": {"slides": [{"title": "Welcome to {tenant_name}", "summary": "A public digital gateway for students, faculty, alumni, and stakeholders.", "button_label": "View UGC disclosures", "url": "/{tenant}/disclosures", "image_url": ""}]},
        "sample_layout": {"variant": "split_banner", "alignment": "left"},
        "sample_style": {"tone": "institutional"},
    },
    "notice_ticker": {
        "label": "Notice ticker / latest notices",
        "description": "Automatically shows latest public notices from the notice module.",
        "editor_mode": "source_limit",
        "default_source_type": HomepageSection.SourceType.NOTICES,
        "source_fields": [
            {"key": "limit", "label": "Number of notices", "field_type": "number", "default": 8, "minimum": 1, "maximum": 20},
            {"key": "category", "label": "Notice category", "field_type": "short_text", "required": False},
        ],
        "sample_source_query": {"limit": 8},
        "sample_content": {},
    },
    "quick_links": {
        "label": "Quick links",
        "description": "Shortcut buttons for admissions, exams, departments, downloads, grievance, and other frequent actions.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 12,
        "item_label": "Quick link",
        "content_collection_key": "items",
        "fields": [
            {"key": "label", "label": "Link label", "field_type": "short_text", "required": True},
            {"key": "url", "label": "URL", "field_type": "url", "required": True},
            {"key": "summary", "label": "Short note", "field_type": "short_text", "required": False},
            {"key": "icon_key", "label": "Icon key", "field_type": "short_text", "required": False},
        ],
        "sample_content": {"items": [{"label": "Admissions", "url": "/{tenant}/admissions", "summary": "Apply, prospectus, and fee details", "icon_key": "admission"}, {"label": "Examinations", "url": "/{tenant}/pages/examinations", "summary": "Timetable, results, and exam notices", "icon_key": "exam"}]},
        "sample_source_query": {"area": "homepage"},
    },
    "vc_message": {
        "label": "Vice-Chancellor message",
        "description": "Message block for the Vice-Chancellor or equivalent institutional authority.",
        "editor_mode": "authority_message",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 1,
        "item_label": "Authority message",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Person name", "field_type": "short_text", "required": True},
            {"key": "label", "label": "Designation", "field_type": "short_text", "required": False},
            {"key": "summary", "label": "Message", "field_type": "long_text", "required": True},
            {"key": "image_url", "label": "Photo URL/path", "field_type": "url", "required": False},
            {"key": "url", "label": "Read more link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "Prof. Name", "label": "Vice-Chancellor", "summary": "Message from the Vice-Chancellor to students, faculty, alumni, and stakeholders.", "image_url": "", "url": "/{tenant}/pages/vice-chancellor"}]},
    },
    "principal_message": {
        "label": "Principal / Director message",
        "description": "Message block for Principal, Director, Dean, or Head of Institution.",
        "editor_mode": "authority_message",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 1,
        "item_label": "Authority message",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Person name", "field_type": "short_text", "required": True},
            {"key": "label", "label": "Designation", "field_type": "short_text", "required": False},
            {"key": "summary", "label": "Message", "field_type": "long_text", "required": True},
            {"key": "image_url", "label": "Photo URL/path", "field_type": "url", "required": False},
            {"key": "url", "label": "Read more link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "Dr. Name", "label": "Principal / Director", "summary": "Institutional message for students and visitors.", "image_url": "", "url": "/{tenant}/pages/principal"}]},
    },
    "statistics": {
        "label": "Statistics / key numbers",
        "description": "Important public numbers such as departments, programmes, faculty, students, publications, patents, or awards.",
        "editor_mode": "stats",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 12,
        "item_label": "Statistic",
        "content_collection_key": "stats",
        "fields": [
            {"key": "value", "label": "Number/value", "field_type": "short_text", "required": True},
            {"key": "label", "label": "Label", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Note", "field_type": "short_text", "required": False},
        ],
        "sample_content": {"stats": [{"value": "25+", "label": "Departments"}, {"value": "120+", "label": "Faculty members"}, {"value": "5000+", "label": "Students"}]},
    },
    "news_events": {
        "label": "News and events",
        "description": "Manual event cards or source-driven public update cards.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 9,
        "item_label": "News/event",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Title", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Summary", "field_type": "long_text", "required": False},
            {"key": "date", "label": "Date", "field_type": "date", "required": False},
            {"key": "url", "label": "Link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "Academic seminar", "summary": "Short description of the event.", "date": "", "url": ""}]},
    },
    "admission_panel": {
        "label": "Admission panel",
        "description": "Admissions callout with prospectus, important dates, apply link, and helpdesk.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 6,
        "item_label": "Admission item",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Title", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Details", "field_type": "long_text", "required": False},
            {"key": "url", "label": "Link", "field_type": "url", "required": False},
            {"key": "button_label", "label": "Button label", "field_type": "short_text", "required": False},
        ],
        "sample_content": {"items": [{"title": "Admissions open", "summary": "View programmes, eligibility, fee structure, and important dates.", "url": "/{tenant}/admissions", "button_label": "Admission details"}]},
    },
    "exam_panel": {
        "label": "Examination panel",
        "description": "Examination callout with timetable, admit card, result, and ordinance links.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 6,
        "item_label": "Exam item",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Title", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Details", "field_type": "long_text", "required": False},
            {"key": "url", "label": "Link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "Examination notices", "summary": "Timetables, forms, results, and examination notifications.", "url": "/{tenant}/pages/examinations"}]},
    },
    "research_highlights": {
        "label": "Research highlights",
        "description": "Research projects, publications, patents, MoUs, incubation, and innovation highlights.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 9,
        "item_label": "Research highlight",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Title", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Summary", "field_type": "long_text", "required": False},
            {"key": "url", "label": "Link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "Research and innovation", "summary": "Projects, publications, patents, and collaborations.", "url": "/{tenant}/pages/research"}]},
    },
    "accreditation_badges": {
        "label": "Accreditation / ranking badges",
        "description": "NAAC, NIRF, AISHE, ISO, statutory recognition, and institutional badges.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 8,
        "item_label": "Badge",
        "content_collection_key": "items",
        "fields": [
            {"key": "label", "label": "Badge label", "field_type": "short_text", "required": True},
            {"key": "value", "label": "Grade/rank/code", "field_type": "short_text", "required": False},
            {"key": "summary", "label": "Note", "field_type": "short_text", "required": False},
            {"key": "url", "label": "Link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"label": "NAAC", "value": "Grade", "summary": "Accreditation information", "url": "/{tenant}/pages/naac"}]},
    },
    "document_list": {
        "label": "Document list",
        "description": "Automatic or manual list of forms, ordinances, notices, reports, and disclosure documents.",
        "editor_mode": "source_limit",
        "default_source_type": HomepageSection.SourceType.DOCUMENTS,
        "source_fields": [
            {"key": "limit", "label": "Number of documents", "field_type": "number", "default": 10, "minimum": 1, "maximum": 50},
            {"key": "category", "label": "Document category", "field_type": "short_text", "required": False},
        ],
        "sample_source_query": {"limit": 10},
        "sample_content": {"items": [{"title": "Prospectus", "summary": "Admission prospectus", "url": ""}]},
    },
    "gallery_strip": {
        "label": "Gallery strip",
        "description": "Automatically shows recent public images from the gallery module.",
        "editor_mode": "source_limit",
        "default_source_type": HomepageSection.SourceType.GALLERY,
        "source_fields": [
            {"key": "limit", "label": "Number of images", "field_type": "number", "default": 6, "minimum": 1, "maximum": 24},
            {"key": "album", "label": "Album", "field_type": "short_text", "required": False},
        ],
        "sample_source_query": {"limit": 6},
        "sample_content": {},
    },
    "departments_grid": {
        "label": "Departments grid",
        "description": "Cards for departments, schools, centres, and academic units.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 12,
        "item_label": "Department card",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Department/school", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Short description", "field_type": "long_text", "required": False},
            {"key": "url", "label": "Page link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "Department of Physics", "summary": "Teaching and research in Physics.", "url": "/{tenant}/pages/department-of-physics"}]},
    },
    "programs_grid": {
        "label": "Programmes grid",
        "description": "Cards for academic programmes/courses offered by the institution.",
        "editor_mode": "items",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "max_items": 12,
        "item_label": "Programme card",
        "content_collection_key": "items",
        "fields": [
            {"key": "title", "label": "Programme name", "field_type": "short_text", "required": True},
            {"key": "summary", "label": "Level, duration, eligibility", "field_type": "long_text", "required": False},
            {"key": "url", "label": "Page link", "field_type": "url", "required": False},
        ],
        "sample_content": {"items": [{"title": "B.Sc.", "summary": "Undergraduate programme details and eligibility.", "url": "/{tenant}/pages/programmes"}]},
    },
    "custom_html_limited": {
        "label": "Limited custom HTML",
        "description": "Advanced area for small safe HTML snippets. Use only when normal sections are not enough.",
        "editor_mode": "html",
        "default_source_type": HomepageSection.SourceType.MANUAL,
        "sample_content": {"html": "<p>Write a short public note here.</p>"},
    },
}


def homepage_section_editor_catalog() -> dict[str, Any]:
    section_choices = [{"key": value, "label": label} for value, label in HomepageSection.SectionType.choices]
    source_choices = [{"key": value, "label": label} for value, label in HomepageSection.SourceType.choices]
    catalog = []
    for choice in section_choices:
        key = choice["key"]
        config = HOMEPAGE_SECTION_EDITOR_CATALOG.get(key, {})
        catalog.append({
            "key": key,
            "label": config.get("label") or choice["label"],
            "description": config.get("description", "Configure this homepage section."),
            "editor_mode": config.get("editor_mode", "items"),
            "default_source_type": config.get("default_source_type", HomepageSection.SourceType.MANUAL),
            "max_items": config.get("max_items", 6),
            "item_label": config.get("item_label", "Item"),
            "content_collection_key": config.get("content_collection_key", "items"),
            "fields": config.get("fields", [
                {"key": "title", "label": "Title", "field_type": "short_text", "required": True},
                {"key": "summary", "label": "Summary", "field_type": "long_text", "required": False},
                {"key": "url", "label": "Link", "field_type": "url", "required": False},
            ]),
            "source_fields": config.get("source_fields", []),
            "sample_content": config.get("sample_content", {"items": [{"title": "Sample item", "summary": "Sample summary", "url": ""}]}),
            "sample_source_query": config.get("sample_source_query", {}),
            "sample_layout": config.get("sample_layout", {}),
            "sample_style": config.get("sample_style", {}),
        })
    return {
        "section_types": section_choices,
        "source_types": source_choices,
        "editor_modes": [
            {"key": "slides", "label": "Slides"},
            {"key": "items", "label": "Cards / links"},
            {"key": "stats", "label": "Statistics"},
            {"key": "authority_message", "label": "Authority message"},
            {"key": "source_limit", "label": "Automatic source"},
            {"key": "html", "label": "Limited HTML"},
        ],
        "sections": catalog,
    }

def _int_from_query(payload: dict[str, Any], key: str, *, default: int, minimum: int, maximum: int) -> int:
    value = payload.get(key, default)
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return min(max(parsed, minimum), maximum)


def validate_homepage_section_config(section: HomepageSection) -> dict[str, list[str]]:
    """Validate builder JSON for supported homepage section types."""
    errors: list[str] = []
    warnings: list[str] = []
    content = section.content or {}
    source_query = section.source_query or {}

    if not isinstance(content, dict):
        errors.append("content must be a JSON object.")
    if not isinstance(source_query, dict):
        errors.append("source_query must be a JSON object.")
    if not isinstance(section.layout or {}, dict):
        errors.append("layout must be a JSON object.")
    if not isinstance(section.style or {}, dict):
        errors.append("style must be a JSON object.")
    if errors:
        return {"errors": errors, "warnings": warnings}

    section_type = section.section_type
    source_type = section.source_type

    if section_type == HomepageSection.SectionType.HERO_SLIDER:
        if source_type != HomepageSection.SourceType.MANUAL:
            errors.append("Hero slider sections must use manual source.")
        slides = content.get("slides", [])
        if slides and not isinstance(slides, list):
            errors.append("Hero slider content.slides must be a list.")
        elif slides:
            for index, slide in enumerate(slides, start=1):
                if not isinstance(slide, dict):
                    errors.append(f"Hero slide {index} must be a JSON object.")
                    continue
                if not str(slide.get("title", "")).strip():
                    errors.append(f"Hero slide {index} requires a title.")
        elif not section.title.strip():
            errors.append("Hero slider requires either section title or content.slides[].title.")

    if section_type == HomepageSection.SectionType.NOTICE_TICKER:
        if source_type != HomepageSection.SourceType.NOTICES:
            errors.append("Notice ticker sections must use notices source.")
        limit = source_query.get("limit", 8)
        if not isinstance(limit, int) or limit < 1 or limit > 20:
            errors.append("Notice ticker source_query.limit must be an integer from 1 to 20.")

    if section_type == HomepageSection.SectionType.QUICK_LINKS:
        if source_type not in {HomepageSection.SourceType.MANUAL, HomepageSection.SourceType.EXTERNAL_LINK}:
            errors.append("Quick links sections must use manual or external_link source.")
        group_area = source_query.get("area", "homepage")
        if not isinstance(group_area, str):
            errors.append("Quick links source_query.area must be text when provided.")

    if section_type == HomepageSection.SectionType.DOCUMENT_LIST:
        if source_type not in {HomepageSection.SourceType.DOCUMENTS, HomepageSection.SourceType.DISCLOSURES, HomepageSection.SourceType.MANUAL}:
            errors.append("Document list sections must use documents, disclosures, or manual source.")
        limit = source_query.get("limit", 10)
        if not isinstance(limit, int) or limit < 1 or limit > 50:
            errors.append("Document list source_query.limit must be an integer from 1 to 50.")

    if section_type == HomepageSection.SectionType.GALLERY_STRIP:
        if source_type != HomepageSection.SourceType.GALLERY:
            errors.append("Gallery strip sections must use gallery source.")
        limit = source_query.get("limit", 6)
        if not isinstance(limit, int) or limit < 1 or limit > 24:
            errors.append("Gallery strip source_query.limit must be an integer from 1 to 24.")

    if section_type == HomepageSection.SectionType.CUSTOM_HTML_LIMITED:
        if source_type != HomepageSection.SourceType.MANUAL:
            errors.append("Limited custom HTML sections must use manual source.")
        html = str(content.get("html", ""))
        if not html.strip():
            errors.append("Limited custom HTML requires content.html.")
        if len(html) > 5000:
            errors.append("Limited custom HTML must be 5000 characters or fewer.")
        lowered = html.lower()
        for token in DISALLOWED_CUSTOM_HTML_TOKENS:
            if token in lowered:
                errors.append("Limited custom HTML contains disallowed script, embed, form, javascript, or event-handler content.")
                break

    if section_type == HomepageSection.SectionType.STATISTICS:
        stats = content.get("stats", [])
        if stats and not isinstance(stats, list):
            errors.append("Statistics content.stats must be a list.")
        elif stats:
            if len(stats) > 12:
                errors.append("Statistics sections can contain at most 12 stats.")
            for index, stat in enumerate(stats, start=1):
                if not isinstance(stat, dict) or not str(stat.get("label", "")).strip() or not str(stat.get("value", "")).strip():
                    errors.append(f"Statistic {index} requires label and value.")
        else:
            warnings.append("Statistics section has no content.stats entries yet.")

    tenant = getattr(section, "tenant", None)
    for field_name in ("asset_id", "image_asset_id", "file_asset_id", "document_asset_id"):
        if field_name in content:
            media_error = _media_error_for_reference(tenant, content.get(field_name), require_public=section.is_active)
            if media_error:
                errors.append(f"content.{field_name}: {media_error}")
    for collection_key in ("items", "slides", "documents", "images"):
        collection = content.get(collection_key)
        if isinstance(collection, list):
            for index, item in enumerate(collection, start=1):
                if not isinstance(item, dict):
                    continue
                for field_name in ("asset_id", "image_asset_id", "file_asset_id", "document_asset_id"):
                    if field_name in item:
                        media_error = _media_error_for_reference(tenant, item.get(field_name), require_public=section.is_active)
                        if media_error:
                            errors.append(f"content.{collection_key}[{index}].{field_name}: {media_error}")

    if section.starts_at and section.ends_at and section.starts_at >= section.ends_at:
        errors.append("End time must be after start time.")

    return {"errors": errors, "warnings": warnings}


def assert_valid_homepage_section_config(section: HomepageSection) -> None:
    result = validate_homepage_section_config(section)
    if result["errors"]:
        raise ValidationError({"section_config": result["errors"]})


@dataclass(frozen=True)
class PresetApplyResult:
    preset_key: str
    created: dict[str, int]
    updated: dict[str, int]
    skipped_existing: dict[str, int]

    def as_dict(self) -> dict[str, Any]:
        return {
            "preset_key": self.preset_key,
            "created": self.created,
            "updated": self.updated,
            "skipped_existing": self.skipped_existing,
        }


def ensure_system_presets() -> None:
    for preset in DEFAULT_TEMPLATE_PRESETS:
        WebsiteTemplatePreset.objects.update_or_create(
            key=preset["key"],
            defaults={
                "name": preset["name"],
                "institution_type": preset["institution_type"],
                "description": preset["description"],
                "default_theme": preset["default_theme"],
                "default_navigation": preset["default_navigation"],
                "default_homepage_sections": preset["default_homepage_sections"],
                "default_footer": preset["default_footer"],
                "default_page_types": preset["default_page_types"],
                "is_system": True,
                "is_active": True,
            },
        )


def ensure_page_type_catalog() -> None:
    for row in DEFAULT_PAGE_TYPES:
        page_type, _ = PageTypeCatalog.objects.update_or_create(
            key=row["key"],
            defaults={
                "name": row["name"],
                "description": row["description"],
                "is_system": True,
                "is_active": True,
                "default_template_key": row.get("default_template_key", "standard"),
                "requires_approval": row.get("requires_approval", True),
            },
        )
        for field in row.get("fields", []):
            PublicPageTemplateField.objects.update_or_create(
                page_type=page_type,
                field_key=field["field_key"],
                defaults={
                    "label": field["label"],
                    "field_type": field["field_type"],
                    "required": field.get("required", False),
                    "help_text": field.get("help_text", ""),
                    "validation": field.get("validation", {}),
                    "sequence": field.get("sequence", 0),
                    "is_active": True,
                },
            )


def ensure_website_config(tenant: Tenant) -> WebsiteConfig:
    tenant_settings, _ = TenantSettings.objects.get_or_create(tenant=tenant)
    config, created = WebsiteConfig.objects.get_or_create(
        tenant=tenant,
        defaults={
            "site_title": tenant.name,
            "tagline": tenant.short_name,
            "default_language": tenant_settings.default_language or "en",
            "enabled_languages": tenant_settings.supported_languages or ["en", "hi"],
            "enable_search": tenant_settings.search_enabled,
            "homepage_meta_title": tenant.name,
            "homepage_meta_description": tenant.address or "",
        },
    )
    if created and not config.enabled_languages:
        config.enabled_languages = [config.default_language or "en"]
        config.save(update_fields=["enabled_languages", "updated_at"])
    return config


def website_config_or_defaults(tenant: Tenant) -> WebsiteConfig:
    """Return website config without creating records from public/read endpoints."""

    config = WebsiteConfig.objects.filter(tenant=tenant).first()
    if config is not None:
        return config

    tenant_settings = TenantSettings.objects.filter(tenant=tenant).first()
    default_language = (tenant_settings.default_language if tenant_settings else "en") or "en"
    enabled_languages = (tenant_settings.supported_languages if tenant_settings else None) or [default_language]
    return WebsiteConfig(
        tenant=tenant,
        site_title=tenant.name,
        tagline=tenant.short_name,
        default_language=default_language,
        enabled_languages=enabled_languages,
        enable_search=tenant_settings.search_enabled if tenant_settings else True,
        homepage_meta_title=tenant.name,
        homepage_meta_description=tenant.address or "",
    )


def _tokenize(value: str, tenant: Tenant) -> str:
    return (value or "").replace("{tenant}", tenant.slug).replace("{tenant_name}", tenant.name).replace("{tenant_short_name}", tenant.short_name or tenant.name)


def _tokenize_dict(payload: dict[str, Any], tenant: Tenant) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str):
            result[key] = _tokenize(value, tenant)
        elif isinstance(value, dict):
            result[key] = _tokenize_dict(value, tenant)
        elif isinstance(value, list):
            result[key] = [_tokenize_dict(item, tenant) if isinstance(item, dict) else _tokenize(item, tenant) if isinstance(item, str) else item for item in value]
        else:
            result[key] = value
    return result


def _get_or_create_preset_navigation_item(tenant: Tenant, *, label: str, url: str, defaults: dict[str, Any]):
    """Return a deterministic navigation row for preset seeding.

    PostgreSQL unique constraints treat NULL parent values as distinct, so older
    local databases can contain duplicate top-level navigation rows even when
    the logical tuple is the same. ``get_or_create`` raises
    MultipleObjectsReturned in that state and breaks local acceptance seeding.
    This helper selects the oldest matching row, normalizes it, and deactivates
    exact duplicates so preset application remains idempotent on existing local
    data.
    """

    menu_area = defaults.get("menu_area", PublicNavigationItem.MenuArea.MAIN)
    lookup = {
        "tenant": tenant,
        "menu_area": menu_area,
        "parent__isnull": True,
        "label": label,
        "url": url,
    }
    matches = list(PublicNavigationItem.objects.filter(**lookup).order_by("created_at", "id"))
    if matches:
        obj = matches[0]
        if len(matches) > 1:
            duplicate_ids = [item.id for item in matches[1:]]
            PublicNavigationItem.objects.filter(id__in=duplicate_ids).update(is_active=False)
        if not obj.is_active:
            obj.is_active = True
            obj.save(update_fields=["is_active", "updated_at"])
        return obj, False

    create_defaults = dict(defaults)
    create_defaults["menu_area"] = menu_area
    create_defaults.setdefault("sequence", 0)
    create_defaults.setdefault("link_type", PublicNavigationItem.LinkType.INTERNAL)
    create_defaults.setdefault("icon_key", "")
    create_defaults.setdefault("audience", PublicNavigationItem.Audience.PUBLIC)
    create_defaults.setdefault("module_dependency", "")
    create_defaults.setdefault("permission_visibility", "")
    create_defaults.setdefault("is_active", True)
    create_defaults.setdefault("opens_new_tab", False)
    return PublicNavigationItem.objects.create(tenant=tenant, label=label, url=url, **create_defaults), True


@transaction.atomic
def apply_preset_to_tenant(tenant: Tenant, preset_key: str = DEFAULT_PRESET_KEY, *, force_update_existing: bool = False) -> PresetApplyResult:
    ensure_system_presets()
    ensure_page_type_catalog()
    preset = WebsiteTemplatePreset.objects.get(key=preset_key, is_active=True)
    config = ensure_website_config(tenant)
    config.default_template_key = preset.key
    config.homepage_template_key = "classic_homepage"
    if force_update_existing or not config.homepage_meta_title:
        config.homepage_meta_title = tenant.name
    config.save(update_fields=["default_template_key", "homepage_template_key", "homepage_meta_title", "updated_at"])

    theme, _ = TenantTheme.objects.get_or_create(tenant=tenant)
    theme_defaults = preset.default_theme or {}
    theme_changed = []
    for field in ["primary_color", "secondary_color", "accent_color", "font_family"]:
        if field in theme_defaults and (force_update_existing or not getattr(theme, field, None)):
            setattr(theme, field, theme_defaults[field])
            theme_changed.append(field)
    if theme_changed:
        theme_changed.append("updated_at")
        theme.save(update_fields=theme_changed)

    created = {"navigation": 0, "homepage_sections": 0, "footer_columns": 0, "footer_links": 0, "quick_link_groups": 0, "quick_links": 0}
    updated = {key: 0 for key in created}
    skipped = {key: 0 for key in created}

    for item in preset.default_navigation or []:
        defaults = _tokenize_dict(item, tenant)
        label = defaults.pop("label")
        url = defaults.pop("url")
        obj, was_created = _get_or_create_preset_navigation_item(
            tenant,
            label=label,
            url=url,
            defaults={
                "menu_area": defaults.get("menu_area", PublicNavigationItem.MenuArea.MAIN),
                "sequence": defaults.get("sequence", 0),
                "link_type": defaults.get("link_type", PublicNavigationItem.LinkType.INTERNAL),
                "icon_key": defaults.get("icon_key", ""),
                "audience": defaults.get("audience", PublicNavigationItem.Audience.PUBLIC),
                "module_dependency": defaults.get("module_dependency", ""),
                "permission_visibility": defaults.get("permission_visibility", ""),
                "is_active": True,
                "opens_new_tab": defaults.get("opens_new_tab", False),
            },
        )
        if was_created:
            created["navigation"] += 1
        elif force_update_existing:
            obj.menu_area = defaults.get("menu_area", obj.menu_area)
            obj.sequence = defaults.get("sequence", obj.sequence)
            obj.link_type = defaults.get("link_type", obj.link_type)
            obj.icon_key = defaults.get("icon_key", obj.icon_key)
            obj.audience = defaults.get("audience", obj.audience)
            obj.module_dependency = defaults.get("module_dependency", obj.module_dependency)
            obj.permission_visibility = defaults.get("permission_visibility", obj.permission_visibility)
            obj.is_active = True
            obj.save(update_fields=["menu_area", "sequence", "link_type", "icon_key", "audience", "module_dependency", "permission_visibility", "is_active", "updated_at"])
            updated["navigation"] += 1
        else:
            skipped["navigation"] += 1

    for section in preset.default_homepage_sections or []:
        payload = _tokenize_dict(section, tenant)
        key = payload.pop("section_key")
        obj, was_created = HomepageSection.objects.get_or_create(
            tenant=tenant,
            section_key=key,
            defaults={
                "title": payload.get("title", ""),
                "subtitle": payload.get("subtitle", ""),
                "section_type": payload.get("section_type", HomepageSection.SectionType.HERO_SLIDER),
                "source_type": payload.get("source_type", HomepageSection.SourceType.MANUAL),
                "source_query": payload.get("source_query", {}),
                "content": payload.get("content", {}),
                "layout": payload.get("layout", {}),
                "style": payload.get("style", {}),
                "sequence": payload.get("sequence", 0),
                "is_active": payload.get("is_active", True),
            },
        )
        if was_created:
            created["homepage_sections"] += 1
        elif force_update_existing:
            for field in ["title", "subtitle", "section_type", "source_type", "source_query", "content", "layout", "style", "sequence", "is_active"]:
                setattr(obj, field, payload.get(field, getattr(obj, field)))
            obj.save()
            updated["homepage_sections"] += 1
        else:
            skipped["homepage_sections"] += 1

    quick_group, group_created = PublicLinkGroup.objects.get_or_create(
        tenant=tenant,
        area=PublicLinkGroup.Area.HOMEPAGE,
        name="Homepage Quick Links",
        defaults={"audience": PublicLinkGroup.Audience.PUBLIC, "sequence": 1, "is_active": True},
    )
    created["quick_link_groups"] += int(group_created)
    if not group_created:
        skipped["quick_link_groups"] += 1

    for sequence, label, url, icon_key in [
        (1, "Admission Portal", f"/{tenant.slug}/notices", "admission"),
        (2, "Results", f"/{tenant.slug}/search?q=result", "result"),
        (3, "Syllabus", f"/{tenant.slug}/search?q=syllabus", "document"),
        (4, "RTI", f"/{tenant.slug}/search?q=rti", "rti"),
        (5, "Anti-Ragging", f"/{tenant.slug}/search?q=anti-ragging", "shield"),
    ]:
        obj, was_created = PublicQuickLink.objects.get_or_create(
            tenant=tenant,
            group=quick_group,
            label=label,
            url=url,
            defaults={"sequence": sequence, "icon_key": icon_key, "is_active": True},
        )
        if was_created:
            created["quick_links"] += 1
        elif force_update_existing:
            obj.sequence = sequence
            obj.icon_key = icon_key
            obj.is_active = True
            obj.save(update_fields=["sequence", "icon_key", "is_active", "updated_at"])
            updated["quick_links"] += 1
        else:
            skipped["quick_links"] += 1

    for column in preset.default_footer or []:
        column_payload = _tokenize_dict(column, tenant)
        links = column_payload.pop("links", [])
        col, was_created = FooterColumn.objects.get_or_create(
            tenant=tenant,
            title=column_payload["title"],
            defaults={"sequence": column_payload.get("sequence", 0), "is_active": True},
        )
        if was_created:
            created["footer_columns"] += 1
        elif force_update_existing:
            col.sequence = column_payload.get("sequence", col.sequence)
            col.is_active = True
            col.save(update_fields=["sequence", "is_active", "updated_at"])
            updated["footer_columns"] += 1
        else:
            skipped["footer_columns"] += 1
        for link in links:
            link_payload = _tokenize_dict(link, tenant)
            footer_link, link_created = FooterLink.objects.get_or_create(
                tenant=tenant,
                column=col,
                label=link_payload["label"],
                url=link_payload.get("url", ""),
                defaults={
                    "link_type": link_payload.get("link_type", FooterLink.LinkType.EXTERNAL_URL),
                    "sequence": link_payload.get("sequence", 0),
                    "opens_new_tab": link_payload.get("opens_new_tab", False),
                    "is_active": True,
                },
            )
            if link_created:
                created["footer_links"] += 1
            elif force_update_existing:
                footer_link.sequence = link_payload.get("sequence", footer_link.sequence)
                footer_link.link_type = link_payload.get("link_type", footer_link.link_type)
                footer_link.is_active = True
                footer_link.save(update_fields=["sequence", "link_type", "is_active", "updated_at"])
                updated["footer_links"] += 1
            else:
                skipped["footer_links"] += 1

    return PresetApplyResult(preset_key=preset.key, created=created, updated=updated, skipped_existing=skipped)


def _enabled_now(queryset):
    now = timezone.now()
    return queryset.filter(is_active=True).filter(models_q_active_window(now))


def models_q_active_window(now):
    from django.db.models import Q

    return (Q(starts_at__isnull=True) | Q(starts_at__lte=now)) & (Q(ends_at__isnull=True) | Q(ends_at__gte=now))




def _tenant_public_url_for_payload(tenant: Tenant, path: str = "") -> str:
    from apps.public_site.public_urls import tenant_public_url

    return tenant_public_url(tenant, path)


def _file_public_url(file_asset: FileAsset | None) -> str:
    if file_asset is None:
        return ""
    if file_asset.public_url:
        return file_asset.public_url
    if file_asset.storage_path:
        return "/media/" + file_asset.storage_path.lstrip("/")
    return ""




def media_asset_public_payload(asset: FileAsset | None) -> dict[str, Any] | None:
    if asset is None:
        return None
    url = _file_public_url(asset) if asset.visibility == FileAsset.Visibility.PUBLIC else ""
    return {
        "id": str(asset.id),
        "filename": asset.original_filename,
        "mime_type": asset.mime_type,
        "size_bytes": asset.size_bytes,
        "visibility": asset.visibility,
        "category_key": asset.category.key if getattr(asset, "category_id", None) else "",
        "category_name": asset.category.name if getattr(asset, "category_id", None) else "",
        "url": url or None,
        "is_image": (asset.mime_type or "").startswith("image/"),
        "is_public_safe": asset.visibility == FileAsset.Visibility.PUBLIC and bool(url),
    }


def _asset_from_reference(tenant: Tenant | None, reference: Any) -> FileAsset | None:
    if tenant is None or reference in (None, ""):
        return None
    candidate = reference
    if isinstance(reference, dict):
        candidate = reference.get("asset_id") or reference.get("id") or reference.get("file_asset") or reference.get("document")
    if not candidate:
        return None
    try:
        return FileAsset.objects.filter(id=candidate).filter(tenant__in=[tenant, None]).first()
    except (TypeError, ValueError):
        return None


def _media_error_for_reference(tenant: Tenant | None, reference: Any, *, require_public: bool) -> str | None:
    if reference in (None, ""):
        return None
    if isinstance(reference, str) and (reference.startswith("http://") or reference.startswith("https://") or reference.startswith("/")):
        return None
    asset = _asset_from_reference(tenant, reference)
    if asset is None:
        return "Referenced media asset was not found for this institution."
    if require_public and asset.visibility != FileAsset.Visibility.PUBLIC:
        return "Referenced media asset must be public before publishing."
    return None


def media_reference_payload(tenant: Tenant | None, value: Any) -> Any:
    """Convert a file/image field value into a public-safe render object when possible."""
    asset = _asset_from_reference(tenant, value)
    if asset is not None:
        payload = media_asset_public_payload(asset)
        if isinstance(value, dict):
            payload = {**(payload or {}), **{k: v for k, v in value.items() if k not in {"asset_id", "id", "file_asset", "document"}}}
        return payload
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return {"url": value, "label": value, "is_public_safe": value.startswith(("http://", "https://", "/"))}
    return value


def validate_reusable_content_block(block: ReusableContentBlock) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    content = block.content or {}
    if not isinstance(content, dict):
        return {"errors": ["content must be a JSON object."], "warnings": warnings}
    if block.block_type == ReusableContentBlock.BlockType.HERO:
        if not str(content.get("headline") or block.title).strip():
            errors.append("Hero blocks require a headline or title.")
    if block.block_type == ReusableContentBlock.BlockType.AUTHORITY_MESSAGE:
        if not str(content.get("person_name", "")).strip():
            warnings.append("Authority message block has no person_name yet.")
        if not str(content.get("message", "")).strip():
            warnings.append("Authority message block has no message yet.")
    if block.block_type == ReusableContentBlock.BlockType.STATISTICS:
        stats = content.get("stats", [])
        if stats and not isinstance(stats, list):
            errors.append("Statistics block content.stats must be a list.")
        elif not stats:
            warnings.append("Statistics block has no stats yet.")
    if block.status == ReusableContentBlock.BlockStatus.READY:
        private_assets = [asset.original_filename for asset in block.linked_assets.all() if asset.visibility != FileAsset.Visibility.PUBLIC]
        if private_assets:
            errors.append("Ready reusable blocks cannot reference private media assets: " + ", ".join(private_assets))
    return {"errors": errors, "warnings": warnings}


def reusable_content_block_payload(block: ReusableContentBlock) -> dict[str, Any]:
    return {
        "id": str(block.id),
        "block_key": block.block_key,
        "title": block.title,
        "block_type": block.block_type,
        "summary": block.summary,
        "content": block.content,
        "style": block.style,
        "status": block.status,
        "is_active": block.is_active,
        "linked_assets": [media_asset_public_payload(asset) for asset in block.linked_assets.all()],
        "validation": validate_reusable_content_block(block),
    }

def _resolved_navigation_url(item: PublicNavigationItem, tenant: Tenant) -> str:
    if item.url:
        return item.url
    if item.page_id:
        return f"/{tenant.slug}/pages/{item.page.slug}"
    if item.document_id:
        return _file_public_url(item.document)
    return ""


def _navigation_item_payload(item: PublicNavigationItem, tenant: Tenant, children_by_parent: dict[Any, list[PublicNavigationItem]]) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "parent": str(item.parent_id) if item.parent_id else None,
        "menu_area": item.menu_area,
        "label": item.label,
        "label_i18n": item.label_i18n,
        "url": _resolved_navigation_url(item, tenant),
        "link_type": item.link_type,
        "icon_key": item.icon_key,
        "audience": item.audience,
        "module_dependency": item.module_dependency,
        "permission_visibility": item.permission_visibility,
        "sequence": item.sequence,
        "opens_new_tab": item.opens_new_tab,
        "children": [
            _navigation_item_payload(child, tenant, children_by_parent)
            for child in children_by_parent.get(item.id, [])
        ],
    }


def build_navigation_tree(
    tenant: Tenant,
    *,
    menu_area: str | None = None,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    now = timezone.now()
    queryset = PublicNavigationItem.objects.for_tenant(tenant).select_related("parent", "page", "document")
    if menu_area:
        queryset = queryset.filter(menu_area=menu_area)
    if not include_inactive:
        queryset = queryset.filter(is_active=True).filter(models_q_active_window(now))
    items = list(queryset.order_by("menu_area", "sequence", "label"))
    children_by_parent: dict[Any, list[PublicNavigationItem]] = {}
    roots: list[PublicNavigationItem] = []
    valid_ids = {item.id for item in items}
    for item in items:
        if item.parent_id and item.parent_id in valid_ids:
            children_by_parent.setdefault(item.parent_id, []).append(item)
        else:
            roots.append(item)
    return [_navigation_item_payload(item, tenant, children_by_parent) for item in roots]


def preset_preview_payload(tenant: Tenant, preset_key: str) -> dict[str, Any]:
    # Read-only preview; setup/seed commands and explicit preset apply flows
    # are responsible for catalog/preset seeding. Keeping this GET path free
    # of update_or_create() prevents local SQLite writer-lock collisions.
    preset = WebsiteTemplatePreset.objects.filter(key=preset_key, is_active=True).first()
    if preset is not None:
        preset_payload = {
            "key": preset.key,
            "name": preset.name,
            "institution_type": preset.institution_type,
            "description": preset.description,
            "theme": preset.default_theme or {},
            "navigation": preset.default_navigation or [],
            "homepage_sections": preset.default_homepage_sections or [],
            "footer": preset.default_footer or [],
            "page_types": preset.default_page_types or [],
        }
    else:
        fallback = next((row for row in DEFAULT_TEMPLATE_PRESETS if row["key"] == preset_key), None)
        if fallback is None:
            raise WebsiteTemplatePreset.DoesNotExist(f"WebsiteTemplatePreset matching query does not exist: {preset_key}")
        preset_payload = {
            "key": fallback["key"],
            "name": fallback["name"],
            "institution_type": fallback["institution_type"],
            "description": fallback["description"],
            "theme": fallback.get("default_theme") or {},
            "navigation": fallback.get("default_navigation") or [],
            "homepage_sections": fallback.get("default_homepage_sections") or [],
            "footer": fallback.get("default_footer") or [],
            "page_types": fallback.get("default_page_types") or [],
        }

    navigation = [_tokenize_dict(item, tenant) for item in preset_payload["navigation"]]
    homepage_sections = [_tokenize_dict(item, tenant) for item in preset_payload["homepage_sections"]]
    footer = [_tokenize_dict(item, tenant) for item in preset_payload["footer"]]
    page_types = preset_payload["page_types"]
    return {
        "key": preset_payload["key"],
        "name": preset_payload["name"],
        "institution_type": preset_payload["institution_type"],
        "description": preset_payload["description"],
        "theme": preset_payload["theme"],
        "navigation": navigation,
        "homepage_sections": homepage_sections,
        "footer": footer,
        "page_types": page_types,
        "record_counts": {
            "navigation": len(navigation),
            "homepage_sections": len(homepage_sections),
            "footer_columns": len(footer),
            "footer_links": sum(len(column.get("links", [])) for column in footer),
            "page_types": len(page_types),
        },
    }

def footer_payload(tenant: Tenant, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    columns = FooterColumn.objects.for_tenant(tenant).prefetch_related("links").order_by("sequence", "title")
    if not include_inactive:
        columns = columns.filter(is_active=True)
    result = []
    for column in columns:
        links = []
        for link in column.links.all():
            if not include_inactive and not link.is_active:
                continue
            links.append({
                "id": str(link.id),
                "label": link.label,
                "url": link.url,
                "link_type": link.link_type,
                "sequence": link.sequence,
                "opens_new_tab": link.opens_new_tab,
                "is_active": link.is_active,
            })
        result.append({
            "id": str(column.id),
            "title": column.title,
            "sequence": column.sequence,
            "is_active": column.is_active,
            "links": sorted(links, key=lambda item: (item["sequence"], item["label"])),
        })
    return result


def quick_link_group_payload(tenant: Tenant, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    now = timezone.now()
    groups = PublicLinkGroup.objects.for_tenant(tenant).prefetch_related("links").order_by("area", "sequence", "name")
    if not include_inactive:
        groups = groups.filter(is_active=True)
    result = []
    for group in groups:
        links = []
        for link in group.links.all():
            if not include_inactive and (not link.is_active or (link.starts_at and link.starts_at > now) or (link.ends_at and link.ends_at < now)):
                continue
            links.append({
                "id": str(link.id),
                "label": link.label,
                "url": link.url,
                "icon_key": link.icon_key,
                "module_dependency": link.module_dependency,
                "sequence": link.sequence,
                "is_active": link.is_active,
            })
        result.append({
            "id": str(group.id),
            "name": group.name,
            "area": group.area,
            "audience": group.audience,
            "sequence": group.sequence,
            "is_active": group.is_active,
            "links": sorted(links, key=lambda item: (item["sequence"], item["label"])),
        })
    return result


def _notice_items_for_section(tenant: Tenant, section: HomepageSection) -> list[dict[str, Any]]:
    limit = _int_from_query(section.source_query or {}, "limit", default=8, minimum=1, maximum=20)
    now = timezone.now()
    notices = (
        Notice.objects.for_tenant(tenant)
        .filter(status=PublicContentStatus.PUBLISHED)
        .exclude(expires_at__lt=now)
        .order_by("-published_at", "-created_at")[:limit]
    )
    return [
        {
            "id": str(notice.id),
            "title": notice.title,
            "summary": notice.body[:220],
            "published_at": notice.published_at,
            "notice_type": notice.notice_type,
            "url": f"/{tenant.slug}/notices",
        }
        for notice in notices
    ]


def _gallery_items_for_section(tenant: Tenant, section: HomepageSection) -> list[dict[str, Any]]:
    limit = _int_from_query(section.source_query or {}, "limit", default=6, minimum=1, maximum=24)
    albums = (
        GalleryAlbum.objects.for_tenant(tenant)
        .filter(status=PublicContentStatus.PUBLISHED)
        .prefetch_related("images__file_asset")
        .order_by("title")
    )
    images: list[dict[str, Any]] = []
    for album in albums:
        for image in album.images.all():
            if image.file_asset.visibility != FileAsset.Visibility.PUBLIC:
                continue
            images.append(
                {
                    "id": str(image.id),
                    "album": album.title,
                    "caption": image.caption,
                    "url": _file_public_url(image.file_asset),
                    "sequence": image.sequence,
                }
            )
            if len(images) >= limit:
                return images
    return images


def _document_items_for_section(tenant: Tenant, section: HomepageSection) -> list[dict[str, Any]]:
    limit = _int_from_query(section.source_query or {}, "limit", default=10, minimum=1, maximum=50)
    qs = FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).select_related("category").order_by("category__sequence", "original_filename")
    category_key = (section.source_query or {}).get("category")
    if category_key:
        qs = qs.filter(category__key=category_key)
    media_type = (section.source_query or {}).get("media_type")
    if media_type == "image":
        qs = qs.filter(mime_type__startswith="image/")
    elif media_type == "document":
        qs = qs.exclude(mime_type__startswith="image/")
    return [media_asset_public_payload(asset) for asset in qs[:limit]]


def _disclosure_items_for_section(tenant: Tenant, section: HomepageSection) -> list[dict[str, Any]]:
    limit = _int_from_query(section.source_query or {}, "limit", default=10, minimum=1, maximum=50)
    try:
        from apps.disclosures.models import TenantDisclosureItem
    except Exception:
        return []
    rows = (
        TenantDisclosureItem.objects.for_tenant(tenant)
        .filter(status__in=["published", "not_applicable"])
        .select_related("definition", "definition__section")
        .order_by("definition__section__sequence", "definition__sequence")[:limit]
    )
    return [
        {
            "id": str(row.id),
            "code": row.definition.code,
            "title": row.definition.title,
            "section": row.definition.section.code,
            "section_name": row.definition.section.name,
            "status": row.status,
            "url": f"/{tenant.slug}/disclosures#{row.definition.section.code}",
        }
        for row in rows
    ]


def _enrich_manual_media_item(tenant: Tenant, item: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(item)
    for source_key, target_key in (
        ("asset_id", "asset"),
        ("image_asset_id", "image"),
        ("file_asset_id", "file"),
        ("document_asset_id", "document"),
    ):
        if source_key in item:
            enriched[target_key] = media_reference_payload(tenant, item.get(source_key))
    return enriched


def _manual_items_for_section(tenant: Tenant, section: HomepageSection) -> list[dict[str, Any]]:
    content = section.content or {}
    if isinstance(content.get("items"), list):
        return [_enrich_manual_media_item(tenant, item) for item in content["items"] if isinstance(item, dict)]
    if isinstance(content.get("slides"), list):
        return [_enrich_manual_media_item(tenant, item) for item in content["slides"] if isinstance(item, dict)]
    if isinstance(content.get("stats"), list):
        return [item for item in content["stats"] if isinstance(item, dict)]
    return []


def rendered_homepage_section_payload(tenant: Tenant, section: HomepageSection) -> dict[str, Any]:
    validation = validate_homepage_section_config(section)
    items: list[dict[str, Any]] = []
    if section.section_type == HomepageSection.SectionType.NOTICE_TICKER and section.source_type == HomepageSection.SourceType.NOTICES:
        items = _notice_items_for_section(tenant, section)
    elif section.section_type == HomepageSection.SectionType.GALLERY_STRIP and section.source_type == HomepageSection.SourceType.GALLERY:
        items = _gallery_items_for_section(tenant, section)
    elif section.section_type == HomepageSection.SectionType.DOCUMENT_LIST and section.source_type == HomepageSection.SourceType.DOCUMENTS:
        items = _document_items_for_section(tenant, section)
    elif section.section_type == HomepageSection.SectionType.DOCUMENT_LIST and section.source_type == HomepageSection.SourceType.DISCLOSURES:
        items = _disclosure_items_for_section(tenant, section)
    else:
        items = _manual_items_for_section(tenant, section)

    return {
        "id": str(section.id),
        "section_key": section.section_key,
        "title": section.title,
        "subtitle": section.subtitle,
        "section_type": section.section_type,
        "source_type": section.source_type,
        "source_query": section.source_query,
        "content": section.content,
        "layout": section.layout,
        "style": section.style,
        "sequence": section.sequence,
        "is_active": section.is_active,
        "rendered_content": {
            "items": items,
            "item_count": len(items),
            "validation": validation,
        },
    }


def homepage_sections_payload(tenant: Tenant, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    qs = HomepageSection.objects.for_tenant(tenant).order_by("sequence", "section_key")
    if not include_inactive:
        qs = _enabled_now(qs)
    return [rendered_homepage_section_payload(tenant, section) for section in qs]


PUBLIC_LINK_FRONTEND_ROUTES = {
    "notices": "Notice listing",
    "documents": "Public document library",
    "disclosures": "UGC disclosure index",
    "gallery": "Gallery listing",
    "search": "Public search",
    "robots.txt": "Robots policy file",
    "sitemap.xml": "XML sitemap",
}


def _broken_link_issue(
    *,
    source: str,
    object_id: str,
    label: str,
    severity: str,
    message: str,
    suggested_fix_path: str,
    url: str = "",
    link_type: str = "",
    code: str = "",
) -> dict[str, Any]:
    return {
        "source": source,
        "source_area": source,
        "id": object_id,
        "label": label,
        "url": url,
        "link_type": link_type,
        "severity": severity,
        "code": code or message.lower().replace(" ", "_").replace(".", ""),
        "message": message,
        "suggested_fix_path": suggested_fix_path,
    }


def _public_listing_route_checks(tenant: Tenant) -> list[dict[str, Any]]:
    config = website_config_or_defaults(tenant)
    tenant_settings = TenantSettings.objects.filter(tenant=tenant).first()
    public_enabled = True if tenant_settings is None else bool(tenant_settings.public_site_enabled)
    base_available = tenant.status == Tenant.Status.ACTIVE and public_enabled and not config.maintenance_mode
    checks = [
        {"key": "home", "path": f"/{tenant.slug}", "label": "Homepage", "available": base_available},
        {"key": "notices", "path": f"/{tenant.slug}/notices", "label": "Notices", "available": base_available},
        {"key": "documents", "path": f"/{tenant.slug}/documents", "label": "Documents", "available": base_available},
        {"key": "disclosures", "path": f"/{tenant.slug}/disclosures", "label": "Disclosures", "available": base_available},
        {"key": "gallery", "path": f"/{tenant.slug}/gallery", "label": "Gallery", "available": base_available},
        {"key": "search", "path": f"/{tenant.slug}/search", "label": "Search", "available": base_available and bool(config.enable_search)},
        {"key": "robots_txt", "path": f"/{tenant.slug}/robots.txt", "label": "Robots file", "available": tenant.status == Tenant.Status.ACTIVE and public_enabled},
        {"key": "sitemap_xml", "path": f"/{tenant.slug}/sitemap.xml", "label": "Sitemap file", "available": base_available},
    ]
    for check in checks:
        reason = "available"
        if tenant.status != Tenant.Status.ACTIVE:
            reason = "institution is not active"
        elif not public_enabled:
            reason = "public website is disabled"
        elif config.maintenance_mode and check["key"] != "robots_txt":
            reason = "maintenance mode is enabled"
        elif check["key"] == "search" and not config.enable_search:
            reason = "public search is disabled"
        check["reason"] = reason
    return checks


def _normalise_public_path(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme or parsed.netloc:
        return ""
    path = unquote(parsed.path or "")
    if not path.startswith("/"):
        return ""
    while "//" in path:
        path = path.replace("//", "/")
    return path.rstrip("/") or "/"


def _validate_internal_public_route(tenant: Tenant, url: str, *, source: str, object_id: str, label: str, link_type: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if url.startswith("#"):
        return issues
    path = _normalise_public_path(url)
    if not path:
        return issues

    parts = [part for part in path.split("/") if part]
    if not parts:
        issues.append(
            _broken_link_issue(
                source=source,
                object_id=object_id,
                label=label,
                url=url,
                link_type=link_type,
                severity="warning",
                code="ambiguous_root_public_link",
                message="Internal public links should include the institution slug.",
                suggested_fix_path="/dashboard/website/navigation",
            )
        )
        return issues

    linked_slug = parts[0]
    if linked_slug != tenant.slug:
        if Tenant.objects.filter(slug=linked_slug).exclude(id=tenant.id).exists():
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="critical",
                    code="cross_tenant_public_link",
                    message="Link points to another institution's public website.",
                    suggested_fix_path="/dashboard/website/navigation",
                )
            )
        else:
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="warning",
                    code="unknown_public_route_prefix",
                    message="Internal public link does not start with this institution slug.",
                    suggested_fix_path="/dashboard/website/navigation",
                )
            )
        return issues

    if len(parts) == 1:
        return issues

    route = parts[1]
    if route == "pages":
        if len(parts) < 3:
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="critical",
                    code="missing_page_slug",
                    message="Public page links must include a published page slug.",
                    suggested_fix_path="/dashboard/website/pages",
                )
            )
            return issues
        page_slug = parts[2]
        page = PublicPage.objects.for_tenant(tenant).filter(slug=page_slug).first()
        if page is None:
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="critical",
                    code="missing_public_page",
                    message="Linked public page does not exist for this institution.",
                    suggested_fix_path="/dashboard/website/pages",
                )
            )
        elif page.status != PublicContentStatus.PUBLISHED:
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="critical",
                    code="unpublished_public_page",
                    message="Linked public page exists but is not published.",
                    suggested_fix_path=f"/dashboard/website/pages/{page.id}",
                )
            )
        return issues

    if route in PUBLIC_LINK_FRONTEND_ROUTES:
        if route == "search" and len(parts) == 2 and not website_config_or_defaults(tenant).enable_search:
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="warning",
                    code="search_route_disabled",
                    message="Public search is disabled but a search link is configured.",
                    suggested_fix_path="/dashboard/website",
                )
            )
        return issues

    issues.append(
        _broken_link_issue(
            source=source,
            object_id=object_id,
            label=label,
            url=url,
            link_type=link_type,
            severity="warning",
            code="unknown_public_route",
            message="Internal public link does not match a known public route.",
            suggested_fix_path="/dashboard/website/navigation",
        )
    )
    return issues


def _validate_public_document_reference(tenant: Tenant, document: FileAsset | None, *, source: str, object_id: str, label: str, link_type: str) -> list[dict[str, Any]]:
    if document is None:
        return [
            _broken_link_issue(
                source=source,
                object_id=object_id,
                label=label,
                severity="critical",
                code="missing_document_reference",
                message="Document link has no attached document.",
                suggested_fix_path="/dashboard/media",
                link_type=link_type,
            )
        ]
    if document.tenant_id not in (tenant.id, None):
        return [
            _broken_link_issue(
                source=source,
                object_id=object_id,
                label=label,
                severity="critical",
                code="cross_tenant_document_link",
                message="Document link points to a file owned by another institution.",
                suggested_fix_path="/dashboard/media",
                link_type=link_type,
            )
        ]
    if document.visibility != FileAsset.Visibility.PUBLIC:
        return [
            _broken_link_issue(
                source=source,
                object_id=object_id,
                label=label,
                severity="critical",
                code="private_document_link",
                message="Document link points to a private or restricted file that public visitors cannot open.",
                suggested_fix_path=f"/dashboard/media/{document.id}",
                link_type=link_type,
            )
        ]
    if not document.public_url:
        return [
            _broken_link_issue(
                source=source,
                object_id=object_id,
                label=label,
                severity="critical",
                code="document_missing_public_url",
                message="Document is public but has no public file URL.",
                suggested_fix_path=f"/dashboard/media/{document.id}",
                link_type=link_type,
            )
        ]
    return []


def _group_broken_link_issues(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for issue in issues:
        source = issue.get("source_area") or issue.get("source") or "unknown"
        group = grouped.setdefault(source, {"source": source, "critical_count": 0, "warning_count": 0, "issues": []})
        if issue.get("severity") == "critical":
            group["critical_count"] += 1
        else:
            group["warning_count"] += 1
        group["issues"].append(issue)
    return sorted(grouped.values(), key=lambda row: row["source"])


def broken_link_report(tenant: Tenant) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []

    def classify_url(label: str, url: str, link_type: str, source: str, object_id: str, *, suggested_fix_path: str) -> None:
        if not url:
            issues.append(
                _broken_link_issue(
                    source=source,
                    object_id=object_id,
                    label=label,
                    url=url,
                    link_type=link_type,
                    severity="critical",
                    code="missing_url",
                    message="Missing URL.",
                    suggested_fix_path=suggested_fix_path,
                )
            )
            return
        if link_type in {"external", "external_url"} or (link_type == "document" and (url.startswith("http://") or url.startswith("https://"))):
            parsed = urlparse(url.strip())
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                issues.append(
                    _broken_link_issue(
                        source=source,
                        object_id=object_id,
                        label=label,
                        url=url,
                        link_type=link_type,
                        severity="warning",
                        code="malformed_external_url",
                        message="External links should start with http:// or https:// and include a host.",
                        suggested_fix_path=suggested_fix_path,
                    )
                )
            return
        if link_type in {"internal", "internal_page", "module_route", "anchor", "document"}:
            if link_type == "anchor" and not url.startswith("#"):
                issues.append(
                    _broken_link_issue(
                        source=source,
                        object_id=object_id,
                        label=label,
                        url=url,
                        link_type=link_type,
                        severity="warning",
                        code="malformed_anchor_link",
                        message="Anchor links should start with #.",
                        suggested_fix_path=suggested_fix_path,
                    )
                )
            elif not (url.startswith("/") or url.startswith("#")):
                issues.append(
                    _broken_link_issue(
                        source=source,
                        object_id=object_id,
                        label=label,
                        url=url,
                        link_type=link_type,
                        severity="warning",
                        code="malformed_internal_url",
                        message="Internal links should start with / or #.",
                        suggested_fix_path=suggested_fix_path,
                    )
                )
            else:
                issues.extend(_validate_internal_public_route(tenant, url, source=source, object_id=object_id, label=label, link_type=link_type))

    for item in PublicNavigationItem.objects.for_tenant(tenant).filter(is_active=True).select_related("page", "document"):
        url = _resolved_navigation_url(item, tenant)
        if item.page_id:
            if item.page.tenant_id != tenant.id:
                issues.append(
                    _broken_link_issue(
                        source="navigation",
                        object_id=str(item.id),
                        label=item.label,
                        url=url,
                        link_type=item.link_type,
                        severity="critical",
                        code="cross_tenant_page_link",
                        message="Navigation item points to another institution's page.",
                        suggested_fix_path="/dashboard/website/navigation",
                    )
                )
            elif item.page.status != PublicContentStatus.PUBLISHED:
                issues.append(
                    _broken_link_issue(
                        source="navigation",
                        object_id=str(item.id),
                        label=item.label,
                        url=url,
                        link_type=item.link_type,
                        severity="critical",
                        code="unpublished_public_page",
                        message="Linked page is not published.",
                        suggested_fix_path=f"/dashboard/website/pages/{item.page.id}",
                    )
                )
        if item.link_type == PublicNavigationItem.LinkType.DOCUMENT and (item.document_id or not item.url):
            issues.extend(_validate_public_document_reference(tenant, item.document, source="navigation", object_id=str(item.id), label=item.label, link_type=item.link_type))
        classify_url(item.label, url, item.link_type, "navigation", str(item.id), suggested_fix_path="/dashboard/website/navigation")

    for link in FooterLink.objects.for_tenant(tenant).filter(is_active=True).select_related("page", "document"):
        if link.page_id:
            if link.page.tenant_id != tenant.id:
                issues.append(
                    _broken_link_issue(
                        source="footer",
                        object_id=str(link.id),
                        label=link.label,
                        url=link.url,
                        link_type=link.link_type,
                        severity="critical",
                        code="cross_tenant_page_link",
                        message="Footer link points to another institution's page.",
                        suggested_fix_path="/dashboard/website/footer",
                    )
                )
            elif link.page.status != PublicContentStatus.PUBLISHED:
                issues.append(
                    _broken_link_issue(
                        source="footer",
                        object_id=str(link.id),
                        label=link.label,
                        url=link.url,
                        link_type=link.link_type,
                        severity="critical",
                        code="unpublished_public_page",
                        message="Linked page is not published.",
                        suggested_fix_path=f"/dashboard/website/pages/{link.page.id}",
                    )
                )
        if link.link_type == FooterLink.LinkType.DOCUMENT and (link.document_id or not link.url):
            issues.extend(_validate_public_document_reference(tenant, link.document, source="footer", object_id=str(link.id), label=link.label, link_type=link.link_type))
        resolved_url = link.url or (f"/{tenant.slug}/pages/{link.page.slug}" if link.page_id else _file_public_url(link.document) if link.document_id else "")
        classify_url(link.label, resolved_url, link.link_type, "footer", str(link.id), suggested_fix_path="/dashboard/website/footer")

    for link in PublicQuickLink.objects.for_tenant(tenant).filter(is_active=True).select_related("group"):
        guessed_type = "internal" if link.url.startswith("/") or link.url.startswith("#") else "external_url"
        classify_url(link.label, link.url, guessed_type, "quick_link", str(link.id), suggested_fix_path="/dashboard/website/quick-links")

    route_checks = _public_listing_route_checks(tenant)
    for check in route_checks:
        if not check["available"] and check["key"] in {"home", "notices", "documents", "disclosures", "gallery", "sitemap_xml"}:
            issues.append(
                _broken_link_issue(
                    source="public_route",
                    object_id=check["key"],
                    label=check["label"],
                    url=check["path"],
                    link_type="module_route",
                    severity="critical" if check["key"] in {"home", "sitemap_xml"} else "warning",
                    code="public_route_unavailable",
                    message=f"Core public route is not currently available: {check['reason']}.",
                    suggested_fix_path="/dashboard/website/launch",
                )
            )

    critical = [issue for issue in issues if issue["severity"] == "critical"]
    warnings = [issue for issue in issues if issue["severity"] != "critical"]
    issue_groups = _group_broken_link_issues(issues)
    return {
        "tenant": tenant.slug,
        "status": "critical" if critical else "warning" if warnings else "ok",
        "critical_count": len(critical),
        "warning_count": len(warnings),
        "issue_count": len(issues),
        "issues": issues,
        "issues_by_source": issue_groups,
        "groups": issue_groups,
        "route_checks": route_checks,
        "summary": {
            "sources_checked": ["navigation", "footer", "quick_link", "public_route"],
            "route_check_count": len(route_checks),
            "critical_count": len(critical),
            "warning_count": len(warnings),
        },
    }


def _published_pages_for_readiness(tenant: Tenant):
    return PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED)


def _has_published_page_for_rule(tenant: Tenant, rule: dict[str, Any]) -> tuple[bool, PublicPage | None]:
    pages = _published_pages_for_readiness(tenant)
    candidates = pages.filter(slug__in=rule.get("slugs", []))
    page_type_keys = rule.get("page_type_keys", [])
    if page_type_keys:
        candidates = pages.filter(models_q_slug_or_page_type(rule.get("slugs", []), page_type_keys))
    page = candidates.order_by("title").first()
    return page is not None, page


def models_q_slug_or_page_type(slugs: list[str], page_type_keys: list[str]):
    from django.db.models import Q

    query = Q()
    if slugs:
        query |= Q(slug__in=slugs)
    if page_type_keys:
        query |= Q(page_type_key__in=page_type_keys)
    return query


def _disclosure_publication_summary(tenant: Tenant) -> dict[str, Any]:
    try:
        from apps.disclosures.models import DisclosureItemDefinition, TenantDisclosureItem
    except Exception:
        return {
            "catalog_items": 0,
            "tenant_items": 0,
            "mandatory_items": 0,
            "published_or_not_applicable": 0,
            "published": 0,
            "not_applicable": 0,
            "coverage_percent": 0,
        }

    mandatory_ids = set(DisclosureItemDefinition.objects.filter(is_mandatory=True).values_list("id", flat=True))
    tenant_items = TenantDisclosureItem.objects.for_tenant(tenant).select_related("definition")
    published_or_na = tenant_items.filter(status__in=["published", "not_applicable"]).count()
    mandatory_ready = tenant_items.filter(definition_id__in=mandatory_ids, status__in=["published", "not_applicable"]).count()
    mandatory_total = len(mandatory_ids)
    coverage = round((mandatory_ready / mandatory_total) * 100) if mandatory_total else 0
    return {
        "catalog_items": DisclosureItemDefinition.objects.count(),
        "tenant_items": tenant_items.count(),
        "mandatory_items": mandatory_total,
        "mandatory_ready": mandatory_ready,
        "published_or_not_applicable": published_or_na,
        "published": tenant_items.filter(status="published").count(),
        "not_applicable": tenant_items.filter(status="not_applicable").count(),
        "coverage_percent": coverage,
    }


def compliance_page_matrix(tenant: Tenant) -> dict[str, Any]:
    disclosure_summary = _disclosure_publication_summary(tenant)
    contact_ready = bool(
        tenant.primary_email
        or tenant.primary_phone
        or ContactDirectoryEntry.objects.for_tenant(tenant).exists()
    )
    published_notice_count = Notice.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count()
    published_gallery_count = GalleryAlbum.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count()

    items: list[dict[str, Any]] = []
    for rule in REQUIRED_WEBSITE_PAGE_RULES:
        passed = False
        detail = ""
        page = None
        if rule["key"] == "contact":
            has_page, page = _has_published_page_for_rule(tenant, rule)
            passed = has_page or contact_ready
            detail = "Published contact page found." if has_page else "Contact details/directory are available." if contact_ready else "No contact page, contact directory, phone, or email is configured."
        elif rule["key"] == "ugc_disclosure":
            has_page, page = _has_published_page_for_rule(tenant, rule)
            passed = has_page or disclosure_summary["published_or_not_applicable"] > 0
            detail = (
                f"{disclosure_summary['published_or_not_applicable']} disclosure item(s) are public or not applicable."
                if passed else "No public disclosure checklist items are available yet."
            )
        elif rule["key"] == "notices":
            passed = published_notice_count > 0
            detail = f"{published_notice_count} published notice(s)." if passed else "No published public notices yet."
        else:
            passed, page = _has_published_page_for_rule(tenant, rule)
            detail = f"Published page: {page.title}." if page else "No matching published page found."

        items.append({
            "key": rule["key"],
            "title": rule["title"],
            "severity": rule["severity"],
            "passed": passed,
            "detail": detail,
            "public_url": _tenant_public_url_for_payload(tenant, rule["public_path"]),
            "dashboard_url": rule["dashboard_path"],
            "page_id": str(page.id) if page is not None else None,
            "page_slug": page.slug if page is not None else None,
        })

    items.append({
        "key": "gallery",
        "title": "Campus gallery",
        "severity": "warning",
        "passed": published_gallery_count > 0,
        "detail": f"{published_gallery_count} published gallery album(s)." if published_gallery_count else "No published gallery album yet.",
        "public_url": _tenant_public_url_for_payload(tenant, "gallery"),
        "dashboard_url": "/dashboard/gallery",
        "page_id": None,
        "page_slug": None,
    })

    missing_critical = [item for item in items if item["severity"] == "critical" and not item["passed"]]
    missing_warnings = [item for item in items if item["severity"] != "critical" and not item["passed"]]
    return {
        "tenant": tenant.slug,
        "summary": {
            "total": len(items),
            "passed": len([item for item in items if item["passed"]]),
            "critical_missing": len(missing_critical),
            "warning_missing": len(missing_warnings),
            "disclosure_coverage_percent": disclosure_summary["coverage_percent"],
        },
        "disclosures": disclosure_summary,
        "items": items,
    }


def published_page_validation_issues(tenant: Tenant) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for page in _published_pages_for_readiness(tenant):
        readiness = validate_structured_page_fields(
            page.page_type_key,
            page.structured_content or {},
            content_body=page.content_body or "",
            tenant=tenant,
            require_public_media=True,
        )
        if readiness["publish_ready"]:
            continue
        issues.append({
            "page_id": str(page.id),
            "slug": page.slug,
            "title": page.title,
            "field_errors": readiness["field_errors"],
            "missing_required_fields": readiness["missing_required_fields"],
        })
    return issues


def reusable_block_readiness_issues(tenant: Tenant) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for block in ReusableContentBlock.objects.for_tenant(tenant).prefetch_related("linked_assets").filter(is_active=True):
        validation = validate_reusable_content_block(block)
        if block.status == ReusableContentBlock.BlockStatus.READY and validation["errors"]:
            issues.append({
                "block_id": str(block.id),
                "block_key": block.block_key,
                "title": block.title,
                "errors": validation["errors"],
            })
    return issues


def _criterion(key: str, title: str, category: str, severity: str, passed: bool, detail: str, action_url: str) -> dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "category": category,
        "severity": severity,
        "passed": passed,
        "detail": detail,
        "action_url": action_url,
    }



WEBSITE_PAGE_CONTENT_TYPE = "public_page"


def page_snapshot(page: PublicPage) -> dict[str, Any]:
    """Return the public-page fields controlled by the website workflow."""
    return {
        "id": str(page.id),
        "slug": page.slug,
        "title": page.title,
        "summary": page.summary,
        "page_type_key": page.page_type_key,
        "content_body": page.content_body,
        "structured_content": page.structured_content or {},
        "layout": page.layout or {},
        "seo_title": page.seo_title,
        "seo_description": page.seo_description,
    }


def _next_version_number(tenant: Tenant, page: PublicPage) -> int:
    current = (
        ContentVersion.objects.for_tenant(tenant)
        .filter(content_type=WEBSITE_PAGE_CONTENT_TYPE, object_id=page.id)
        .aggregate(max_version=Max("version_number"))["max_version"]
        or 0
    )
    return int(current) + 1


def _latest_page_version(tenant: Tenant, page: PublicPage, statuses: set[str] | None = None) -> ContentVersion | None:
    qs = ContentVersion.objects.for_tenant(tenant).filter(
        content_type=WEBSITE_PAGE_CONTENT_TYPE,
        object_id=page.id,
    )
    if statuses:
        qs = qs.filter(status__in=statuses)
    return qs.select_related("created_by", "published_by").order_by("-version_number", "-created_at").first()


def page_workflow_state(tenant: Tenant, page: PublicPage) -> dict[str, Any]:
    latest = _latest_page_version(tenant, page)
    latest_approved = _latest_page_version(tenant, page, {ContentStatus.APPROVED})
    latest_under_review = _latest_page_version(tenant, page, {ContentStatus.UNDER_REVIEW})
    return {
        "latest_status": latest.status if latest else "not_submitted",
        "latest_version_id": str(latest.id) if latest else None,
        "latest_version_number": latest.version_number if latest else None,
        "pending_review_version_id": str(latest_under_review.id) if latest_under_review else None,
        "approved_version_id": str(latest_approved.id) if latest_approved else None,
        "can_submit": page.status != PublicContentStatus.ARCHIVED,
        "can_publish_approved": latest_approved is not None,
    }


def create_page_content_version(
    tenant: Tenant,
    page: PublicPage,
    *,
    status: str,
    user=None,
    change_summary: str = "",
) -> ContentVersion:
    return ContentVersion.objects.create(
        tenant=tenant,
        content_type=WEBSITE_PAGE_CONTENT_TYPE,
        object_id=page.id,
        version_number=_next_version_number(tenant, page),
        snapshot=page_snapshot(page),
        status=status,
        change_summary=change_summary,
        created_by=user if getattr(user, "is_authenticated", False) else None,
    )


def _version_payload(version: ContentVersion, page: PublicPage | None = None) -> dict[str, Any]:
    snapshot = version.snapshot or {}
    return {
        "id": str(version.id),
        "content_type": version.content_type,
        "object_id": str(version.object_id),
        "version_number": version.version_number,
        "status": version.status,
        "change_summary": version.change_summary,
        "snapshot": snapshot,
        "page": {
            "id": str(page.id) if page else str(version.object_id),
            "slug": getattr(page, "slug", snapshot.get("slug", "")),
            "title": getattr(page, "title", snapshot.get("title", "")),
            "status": getattr(page, "status", "unknown"),
            "page_type_key": getattr(page, "page_type_key", snapshot.get("page_type_key", "generic_page")),
        },
        "created_by_email": version.created_by.email if version.created_by_id else "",
        "published_by_email": version.published_by.email if version.published_by_id else "",
        "published_at": version.published_at,
        "created_at": version.created_at,
        "updated_at": version.updated_at,
    }


def website_review_queue(tenant: Tenant, *, status_filter: str | None = None) -> dict[str, Any]:
    qs = ContentVersion.objects.for_tenant(tenant).filter(content_type=WEBSITE_PAGE_CONTENT_TYPE)
    if status_filter:
        qs = qs.filter(status=status_filter)
    else:
        qs = qs.filter(status__in=[ContentStatus.UNDER_REVIEW, ContentStatus.CHANGES_REQUESTED, ContentStatus.APPROVED])
    versions = list(qs.select_related("created_by", "published_by").order_by("-created_at")[:100])
    page_ids = [version.object_id for version in versions]
    pages = {page.id: page for page in PublicPage.objects.for_tenant(tenant).filter(id__in=page_ids)}
    items = [_version_payload(version, pages.get(version.object_id)) for version in versions]
    return {
        "tenant": tenant.slug,
        "summary": {
            "total": len(items),
            "under_review": sum(1 for item in items if item["status"] == ContentStatus.UNDER_REVIEW),
            "changes_requested": sum(1 for item in items if item["status"] == ContentStatus.CHANGES_REQUESTED),
            "approved": sum(1 for item in items if item["status"] == ContentStatus.APPROVED),
        },
        "items": items,
        "checked_at": timezone.now(),
    }


def _validate_page_for_submission(tenant: Tenant, page: PublicPage) -> dict[str, Any]:
    return validate_structured_page_fields(
        page.page_type_key,
        page.structured_content or {},
        content_body=page.content_body or "",
        tenant=tenant,
        require_public_media=True,
    )


def apply_snapshot_to_page(page: PublicPage, snapshot: dict[str, Any], *, user=None) -> PublicPage:
    for field in [
        "slug",
        "title",
        "summary",
        "page_type_key",
        "content_body",
        "structured_content",
        "layout",
        "seo_title",
        "seo_description",
    ]:
        if field in snapshot:
            setattr(page, field, snapshot[field])
    page.status = PublicContentStatus.PUBLISHED
    page.published_at = timezone.now()
    if getattr(user, "is_authenticated", False):
        page.updated_by = user
    page.full_clean()
    page.save(
        update_fields=[
            "slug",
            "title",
            "summary",
            "page_type_key",
            "content_body",
            "structured_content",
            "layout",
            "seo_title",
            "seo_description",
            "status",
            "published_at",
            "updated_by",
            "updated_at",
        ]
    )
    try:
        from apps.search.services import index_public_page

        index_public_page(page)
    except Exception:
        # Search indexing must not make the publish transition fail in local development.
        pass
    return page


@transaction.atomic
def run_page_workflow_action(
    tenant: Tenant,
    page: PublicPage,
    *,
    action: str,
    user=None,
    change_summary: str = "",
) -> dict[str, Any]:
    if page.tenant_id != tenant.id:
        raise ValidationError("Page does not belong to this tenant.")

    if action == "submit_for_review":
        readiness = _validate_page_for_submission(tenant, page)
        if not readiness.get("publish_ready"):
            raise ValidationError({"page_readiness": "Page is not publish-ready. Check the page validation endpoint for details."})
        version = create_page_content_version(
            tenant,
            page,
            status=ContentStatus.UNDER_REVIEW,
            user=user,
            change_summary=change_summary or "Submitted for website review.",
        )
        return {"action": action, "page": page_snapshot(page), "version": _version_payload(version, page), "workflow_state": page_workflow_state(tenant, page)}

    if action == "approve":
        version = _latest_page_version(tenant, page, {ContentStatus.UNDER_REVIEW})
        if version is None:
            raise ValidationError("No under-review version is available for approval.")
        version.status = ContentStatus.APPROVED
        version.change_summary = change_summary or version.change_summary or "Approved for publication."
        version.save(update_fields=["status", "change_summary", "updated_at"])
        return {"action": action, "page": page_snapshot(page), "version": _version_payload(version, page), "workflow_state": page_workflow_state(tenant, page)}

    if action == "request_changes":
        version = _latest_page_version(tenant, page, {ContentStatus.UNDER_REVIEW, ContentStatus.APPROVED})
        if version is None:
            raise ValidationError("No reviewable version is available for change requests.")
        version.status = ContentStatus.CHANGES_REQUESTED
        version.change_summary = change_summary or "Changes requested before publication."
        version.save(update_fields=["status", "change_summary", "updated_at"])
        return {"action": action, "page": page_snapshot(page), "version": _version_payload(version, page), "workflow_state": page_workflow_state(tenant, page)}

    if action == "publish_approved":
        version = _latest_page_version(tenant, page, {ContentStatus.APPROVED})
        if version is None:
            raise ValidationError("No approved version is available for publication.")
        readiness = validate_structured_page_fields(
            version.snapshot.get("page_type_key", page.page_type_key),
            version.snapshot.get("structured_content", {}) or {},
            content_body=version.snapshot.get("content_body", "") or "",
            tenant=tenant,
            require_public_media=True,
        )
        if not readiness.get("publish_ready"):
            raise ValidationError({"page_readiness": "Page is not publish-ready. Check the page validation endpoint for details."})
        apply_snapshot_to_page(page, version.snapshot or {}, user=user)
        version.status = ContentStatus.PUBLISHED
        version.published_by = user if getattr(user, "is_authenticated", False) else None
        version.published_at = timezone.now()
        version.save(update_fields=["status", "published_by", "published_at", "updated_at"])
        return {"action": action, "page": page_snapshot(page), "version": _version_payload(version, page), "workflow_state": page_workflow_state(tenant, page)}

    if action == "archive":
        page.status = PublicContentStatus.ARCHIVED
        if getattr(user, "is_authenticated", False):
            page.updated_by = user
        page.save(update_fields=["status", "updated_by", "updated_at"])
        version = create_page_content_version(
            tenant,
            page,
            status=ContentStatus.ARCHIVED,
            user=user,
            change_summary=change_summary or "Archived from website builder.",
        )
        return {"action": action, "page": page_snapshot(page), "version": _version_payload(version, page), "workflow_state": page_workflow_state(tenant, page)}

    raise ValidationError("Unsupported workflow action.")


LANGUAGE_LABELS = {
    "en": "English",
    "hi": "Hindi",
    "mr": "Marathi",
    "bn": "Bengali",
    "ta": "Tamil",
    "te": "Telugu",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "ur": "Urdu",
    "sa": "Sanskrit",
}


def _language_label(code: str) -> str:
    return LANGUAGE_LABELS.get((code or "").lower(), (code or "").upper())


def _configured_languages(config: WebsiteConfig) -> list[str]:
    languages = config.enabled_languages or [config.default_language or "en"]
    normalized: list[str] = []
    for language in languages:
        code = str(language).strip().lower()
        if code and code not in normalized:
            normalized.append(code)
    default_code = (config.default_language or "en").strip().lower()
    if default_code and default_code not in normalized:
        normalized.insert(0, default_code)
    return normalized or ["en"]


def _latest_published_translation(tenant: Tenant, *, content_type: str, object_id, language_code: str) -> ContentTranslation | None:
    return (
        ContentTranslation.objects.for_tenant(tenant)
        .filter(content_type=content_type, object_id=object_id, language_code=language_code, status=ContentStatus.PUBLISHED)
        .order_by("-version_number", "-published_at", "-updated_at")
        .first()
    )


def public_page_translation_overlay(tenant: Tenant, page: PublicPage, language_code: str | None, *, ensure_config: bool = True) -> dict[str, Any]:
    """Return translated fields for a public page without mutating the page.

    The base page remains the source of truth. When a published translation exists,
    public endpoints can overlay title, summary, content body and structured JSON
    for the requested language.
    """
    config = ensure_website_config(tenant) if ensure_config else website_config_or_defaults(tenant)
    requested = (language_code or config.default_language or "en").strip().lower()
    default_code = (config.default_language or "en").strip().lower()
    translation = None
    if requested and requested != default_code:
        translation = _latest_published_translation(
            tenant,
            content_type="public_page",
            object_id=page.id,
            language_code=requested,
        )
    translated_json = translation.translated_json if translation is not None and isinstance(translation.translated_json, dict) else {}
    structured_content = translated_json.get("structured_content") if isinstance(translated_json.get("structured_content"), dict) else None
    layout = translated_json.get("layout") if isinstance(translated_json.get("layout"), dict) else None
    seo_title = translated_json.get("seo_title") if isinstance(translated_json.get("seo_title"), str) else page.seo_title
    seo_description = translated_json.get("seo_description") if isinstance(translated_json.get("seo_description"), str) else page.seo_description
    return {
        "language_code": requested or default_code,
        "default_language": default_code,
        "is_translated": translation is not None,
        "translation_id": str(translation.id) if translation is not None else None,
        "translation_status": translation.status if translation is not None else None,
        "title": translation.translated_title if translation is not None and translation.translated_title else page.title,
        "summary": translation.translated_summary if translation is not None and translation.translated_summary else page.summary,
        "content_body": translation.translated_body if translation is not None and translation.translated_body else page.content_body,
        "structured_content": structured_content if structured_content is not None else page.structured_content,
        "layout": layout if layout is not None else page.layout,
        "seo_title": seo_title,
        "seo_description": seo_description,
    }


def localized_structured_page_preview_payload(tenant: Tenant, page: PublicPage, language_code: str | None = None, *, ensure_config: bool = True, ensure_catalog: bool = True) -> dict[str, Any]:
    overlay = public_page_translation_overlay(tenant, page, language_code, ensure_config=ensure_config)
    class _PageProxy:
        pass
    proxy = _PageProxy()
    for attr in ["id", "slug", "page_type_key", "status"]:
        setattr(proxy, attr, getattr(page, attr))
    proxy.title = overlay["title"]
    proxy.summary = overlay["summary"]
    proxy.content_body = overlay["content_body"]
    proxy.structured_content = overlay["structured_content"]
    proxy.layout = overlay["layout"]
    proxy.seo_title = overlay["seo_title"]
    proxy.seo_description = overlay["seo_description"]
    payload = structured_page_preview_payload(tenant, proxy, ensure_catalog=ensure_catalog)  # type: ignore[arg-type]
    payload["language"] = {
        "requested": overlay["language_code"],
        "default": overlay["default_language"],
        "is_translated": overlay["is_translated"],
        "translation_id": overlay["translation_id"],
        "translation_status": overlay["translation_status"],
    }
    return payload


def _translation_status_counts(qs) -> dict[str, int]:
    counts = {status: 0 for status, _label in ContentStatus.choices}
    for row in qs.values("status").annotate(total=Count("id")):
        counts[row["status"]] = row["total"]
    return counts


def website_localization_summary(tenant: Tenant, *, mutate: bool = True) -> dict[str, Any]:
    config = ensure_website_config(tenant) if mutate else website_config_or_defaults(tenant)
    languages = _configured_languages(config)
    default_code = (config.default_language or "en").strip().lower()
    published_pages = PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).order_by("title")
    published_page_ids = list(published_pages.values_list("id", flat=True))
    translations = ContentTranslation.objects.for_tenant(tenant).filter(content_type="public_page", object_id__in=published_page_ids)

    language_rows: list[dict[str, Any]] = []
    non_default_languages = [code for code in languages if code != default_code]
    total_required = max(len(published_page_ids), 1)
    for code in languages:
        if code == default_code:
            translated_count = len(published_page_ids)
            draft_count = 0
            published_count = translated_count
            coverage = 100 if published_page_ids else 0
        else:
            lang_qs = translations.filter(language_code=code)
            translated_ids = set(lang_qs.filter(status=ContentStatus.PUBLISHED).values_list("object_id", flat=True))
            draft_count = lang_qs.exclude(status=ContentStatus.PUBLISHED).count()
            published_count = len(translated_ids)
            translated_count = lang_qs.count()
            coverage = round((published_count / total_required) * 100) if published_page_ids else 0
        language_rows.append({
            "code": code,
            "label": _language_label(code),
            "is_default": code == default_code,
            "published_page_translations": published_count,
            "draft_or_review_translations": draft_count,
            "translation_records": translated_count,
            "coverage_percent": coverage,
        })

    missing_by_language: dict[str, list[dict[str, str]]] = {}
    for code in non_default_languages:
        translated_ids = set(
            translations.filter(language_code=code, status=ContentStatus.PUBLISHED).values_list("object_id", flat=True)
        )
        missing_by_language[code] = [
            {"id": str(page.id), "title": page.title, "slug": page.slug, "page_type_key": page.page_type_key}
            for page in published_pages
            if page.id not in translated_ids
        ][:20]

    return {
        "tenant": tenant.slug,
        "default_language": default_code,
        "enabled_languages": language_rows,
        "language_switch_enabled": config.enable_language_switch,
        "published_page_count": len(published_page_ids),
        "translation_status_counts": _translation_status_counts(ContentTranslation.objects.for_tenant(tenant)),
        "missing_public_page_translations": missing_by_language,
        "summary": {
            "languages_total": len(languages),
            "non_default_languages": len(non_default_languages),
            "lowest_coverage_percent": min([row["coverage_percent"] for row in language_rows if not row["is_default"]], default=100),
        },
        "checked_at": timezone.now(),
    }


def _image_reference_missing_alt(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    alt = value.get("alt") or value.get("alt_text") or value.get("caption")
    return not bool(str(alt or "").strip())


def website_accessibility_audit(tenant: Tenant, *, mutate: bool = True) -> dict[str, Any]:
    config = ensure_website_config(tenant) if mutate else website_config_or_defaults(tenant)
    issues: list[dict[str, Any]] = []

    def add_issue(key: str, title: str, severity: str, detail: str, action_url: str, passed: bool = False) -> None:
        issues.append({
            "key": key,
            "title": title,
            "severity": severity,
            "passed": passed,
            "detail": detail,
            "action_url": action_url,
        })

    add_issue(
        "accessibility_toolbar",
        "Accessibility toolbar enabled",
        "critical",
        "Public accessibility toolbar is enabled." if config.enable_accessibility_toolbar else "Enable the public accessibility toolbar for font-size and contrast controls.",
        "/dashboard/website",
        passed=config.enable_accessibility_toolbar,
    )
    add_issue(
        "language_switch",
        "Language switch available when multiple languages exist",
        "warning",
        "Language switch is enabled." if config.enable_language_switch else "Enable language switch for bilingual/multilingual websites.",
        "/dashboard/website",
        passed=not config.enabled_languages or len(config.enabled_languages) <= 1 or config.enable_language_switch,
    )

    for page in PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).order_by("title"):
        if not page.title.strip():
            add_issue(f"page-title-{page.id}", "Published page has a title", "critical", f"Page {page.slug} has no title.", "/dashboard/website/pages")
        if not (page.summary or page.seo_description or page.content_body).strip():
            add_issue(f"page-summary-{page.id}", "Published page has descriptive text", "warning", f"{page.title} has no summary, SEO description, or body text.", "/dashboard/website/pages")
        readiness = validate_structured_page_fields(page.page_type_key, page.structured_content or {}, content_body=page.content_body or "", tenant=tenant, require_public_media=True)
        for field in readiness["page_type"].get("fields", []):
            if field.get("field_type") == PublicPageTemplateField.FieldType.IMAGE:
                value = (page.structured_content or {}).get(field["field_key"])
                if value and _image_reference_missing_alt(value):
                    add_issue(f"page-image-alt-{page.id}-{field['field_key']}", "Public page image has alternate text", "warning", f"{page.title}: image field '{field.get('label', field['field_key'])}' is missing alt text.", "/dashboard/website/pages")

    for section in HomepageSection.objects.for_tenant(tenant).filter(is_active=True).order_by("sequence"):
        if not (section.title or section.section_key).strip():
            add_issue(f"section-title-{section.id}", "Homepage section has a readable label", "warning", "An active homepage section has no title or key.", "/dashboard/website")
        content = section.content or {}
        media_items = []
        if isinstance(content.get("slides"), list):
            media_items.extend(content["slides"])
        if isinstance(content.get("items"), list):
            media_items.extend(content["items"])
        for index, item in enumerate(media_items):
            if isinstance(item, dict) and (item.get("image") or item.get("asset_id") or item.get("file_asset_id")) and _image_reference_missing_alt(item):
                add_issue(f"section-image-alt-{section.id}-{index}", "Homepage image has alternate text", "warning", f"{section.title or section.section_key}: image item {index + 1} is missing alt/caption text.", "/dashboard/website")

    for block in ReusableContentBlock.objects.for_tenant(tenant).filter(is_active=True).prefetch_related("linked_assets"):
        if block.status == ReusableContentBlock.BlockStatus.READY and not block.summary.strip():
            add_issue(f"block-summary-{block.id}", "Ready reusable block has a short summary", "warning", f"Reusable block '{block.title}' is marked ready but has no summary.", "/dashboard/website/blocks")
        for asset in block.linked_assets.all():
            if (asset.mime_type or "").startswith("image/") and not str((asset.metadata or {}).get("alt_text") or (asset.metadata or {}).get("caption") or "").strip():
                add_issue(f"block-asset-alt-{block.id}-{asset.id}", "Reusable block image has alt metadata", "warning", f"{asset.original_filename} is linked to '{block.title}' without alt metadata.", "/dashboard/website/blocks")

    failed = [issue for issue in issues if not issue["passed"]]
    critical = [issue for issue in failed if issue["severity"] == "critical"]
    warnings = [issue for issue in failed if issue["severity"] != "critical"]
    passed_count = len([issue for issue in issues if issue["passed"]])
    score = round((passed_count / len(issues)) * 100) if issues else 100
    return {
        "tenant": tenant.slug,
        "status": "blocked" if critical else "warning" if warnings else "ready",
        "score": score,
        "summary": {"total": len(issues), "passed": passed_count, "critical_failed": len(critical), "warning_failed": len(warnings)},
        "criteria": issues,
        "next_actions": [
            {"title": issue["title"], "severity": issue["severity"], "detail": issue["detail"], "action_url": issue["action_url"]}
            for issue in failed
        ][:8],
        "checked_at": timezone.now(),
    }


def _public_image_alt_value(asset: FileAsset | None) -> str:
    if asset is None:
        return ""
    metadata = asset.metadata or {}
    return str(metadata.get("alt_text") or metadata.get("alt") or metadata.get("caption") or "").strip()


def public_operations_readiness(tenant: Tenant) -> dict[str, Any]:
    """Consolidated P8 public-operations readiness report.

    This report is deliberately deterministic and local-first. It does not make
    outbound network calls; instead it verifies the same tenant-owned state that
    drives public routing, launch controls, sitemap/robots generation, drafts,
    accessibility/media metadata, disclosure freshness, and contact visibility.
    """

    from apps.public_site.seo import public_seo_status

    now = timezone.now()
    config = ensure_website_config(tenant)
    settings_obj, _ = TenantSettings.objects.get_or_create(tenant=tenant)
    links = broken_link_report(tenant)
    seo_status = public_seo_status(tenant)

    page_drafts = PublicPage.objects.for_tenant(tenant).exclude(status=PublicContentStatus.PUBLISHED)
    notice_drafts = Notice.objects.for_tenant(tenant).exclude(status=PublicContentStatus.PUBLISHED)
    gallery_drafts = GalleryAlbum.objects.for_tenant(tenant).exclude(status=PublicContentStatus.PUBLISHED)
    review = website_review_queue(tenant)
    draft_examples = [
        *[f"Page: {page.title or page.slug}" for page in page_drafts.order_by("title")[:4]],
        *[f"Notice: {notice.title}" for notice in notice_drafts.order_by("title")[:4]],
        *[f"Gallery: {album.title}" for album in gallery_drafts.order_by("title")[:4]],
    ][:8]
    unpublished_count = page_drafts.count() + notice_drafts.count() + gallery_drafts.count()
    review_pending_count = review["summary"].get("under_review", 0) + review["summary"].get("changes_requested", 0)

    gallery_alt_issues = []
    for image in (
        GalleryImage.objects.for_tenant(tenant)
        .filter(album__status=PublicContentStatus.PUBLISHED)
        .select_related("album", "file_asset")
        .order_by("album__title", "sequence", "created_at")[:50]
    ):
        if not str(image.caption or "").strip() and not _public_image_alt_value(image.file_asset):
            gallery_alt_issues.append({
                "source": "gallery_image",
                "id": str(image.id),
                "title": image.album.title,
                "asset": image.file_asset.original_filename,
                "action_url": "/dashboard/gallery",
            })

    public_asset_alt_issues = []
    public_images = FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC, mime_type__startswith="image/").order_by("original_filename")[:80]
    for asset in public_images:
        if not _public_image_alt_value(asset):
            public_asset_alt_issues.append({
                "source": "public_file_asset",
                "id": str(asset.id),
                "title": asset.original_filename,
                "action_url": "/dashboard/documents",
            })
    alt_issue_count = len(gallery_alt_issues) + len(public_asset_alt_issues)
    alt_examples = [
        *[f"Gallery image: {row['asset']}" for row in gallery_alt_issues[:4]],
        *[f"Public image asset: {row['title']}" for row in public_asset_alt_issues[:4]],
    ][:8]

    has_contact = bool(
        (tenant.primary_email or "").strip()
        or (tenant.primary_phone or "").strip()
        or ContactDirectoryEntry.objects.for_tenant(tenant).filter(models_q_contact_available()).exists()
    )
    contact_detail = "Official contact information is available." if has_contact else "Add an official email, phone number, or contact-directory entry before launch."

    disclosure_summary = {
        "due_item_count": 0,
        "never_reviewed_published_count": 0,
        "expired_evidence_count": 0,
        "review_due_evidence_count": 0,
        "replacement_recommended_count": 0,
        "examples": [],
    }
    try:
        from apps.disclosures.models import TenantDisclosureDocument, TenantDisclosureItem

        due_items = TenantDisclosureItem.objects.for_tenant(tenant).filter(
            status__in=[TenantDisclosureItem.Status.PUBLISHED, TenantDisclosureItem.Status.APPROVED],
            next_review_due_at__lte=now,
        ).select_related("definition").order_by("next_review_due_at")
        stale_cutoff = now - timedelta(days=365)
        never_reviewed = TenantDisclosureItem.objects.for_tenant(tenant).filter(
            status=TenantDisclosureItem.Status.PUBLISHED,
            last_reviewed_at__isnull=True,
            updated_at__lte=stale_cutoff,
        ).select_related("definition").order_by("updated_at")
        expired_evidence = TenantDisclosureDocument.objects.for_tenant(tenant).filter(
            evidence_expires_at__lte=now,
        ).select_related("version__item__definition", "file_asset").order_by("evidence_expires_at")
        review_due_evidence = TenantDisclosureDocument.objects.for_tenant(tenant).filter(
            evidence_review_due_at__lte=now,
        ).select_related("version__item__definition", "file_asset").order_by("evidence_review_due_at")
        replacement_recommended = TenantDisclosureDocument.objects.for_tenant(tenant).filter(
            replacement_status=TenantDisclosureDocument.ReplacementStatus.REPLACEMENT_RECOMMENDED,
        ).select_related("version__item__definition", "file_asset").order_by("updated_at")
        examples = [
            *[f"Disclosure due: {item.definition.code}" for item in due_items[:4]],
            *[f"Evidence expired: {doc.file_asset.original_filename}" for doc in expired_evidence[:4]],
            *[f"Evidence review due: {doc.file_asset.original_filename}" for doc in review_due_evidence[:4]],
            *[f"Replacement recommended: {doc.file_asset.original_filename}" for doc in replacement_recommended[:4]],
        ][:8]
        disclosure_summary = {
            "due_item_count": due_items.count(),
            "never_reviewed_published_count": never_reviewed.count(),
            "expired_evidence_count": expired_evidence.count(),
            "review_due_evidence_count": review_due_evidence.count(),
            "replacement_recommended_count": replacement_recommended.count(),
            "examples": examples,
        }
    except Exception:
        # Keep Launch Centre available if the disclosure app is intentionally not installed.
        pass

    disclosure_issue_count = sum(
        int(disclosure_summary[key])
        for key in [
            "due_item_count",
            "never_reviewed_published_count",
            "expired_evidence_count",
            "review_due_evidence_count",
            "replacement_recommended_count",
        ]
    )

    public_available = tenant.status == Tenant.Status.ACTIVE and bool(settings_obj.public_site_enabled) and not config.maintenance_mode
    uptime_examples = [
        seo_status["public_urls"]["homepage_url"],
        seo_status["public_urls"]["robots_txt_url"],
        seo_status["public_urls"]["sitemap_xml_url"],
    ]

    checks = [
        _check_item(
            key="operations-public-availability",
            title="Public site is reachable from launch routing",
            passed=public_available,
            partial=tenant.status == Tenant.Status.ACTIVE and bool(settings_obj.public_site_enabled),
            detail="Tenant is active, public website is enabled, and maintenance mode is off." if public_available else "Public site is disabled, inactive, or under maintenance.",
            action_url="/dashboard/website/launch",
            severity="critical",
            category="public_operations",
            examples=uptime_examples,
        ),
        _check_item(
            key="operations-broken-links",
            title="Broken public links are resolved",
            passed=links["critical_count"] == 0,
            partial=links["warning_count"] == 0,
            detail=f"{links['critical_count']} critical link issue(s), {links['warning_count']} warning(s).",
            action_url="/dashboard/website",
            severity="critical",
            category="public_operations",
            examples=[issue.get("url") or issue.get("label", "") for issue in links.get("issues", [])[:8]],
        ),
        _check_item(
            key="operations-unpublished-drafts",
            title="No unpublished drafts are waiting for launch decision",
            passed=unpublished_count == 0 and review_pending_count == 0,
            partial=review_pending_count == 0,
            detail=f"{unpublished_count} draft/non-published content item(s), {review_pending_count} review item(s) still need a decision.",
            action_url="/dashboard/website/review",
            severity="recommended",
            category="public_operations",
            examples=draft_examples,
        ),
        _check_item(
            key="operations-public-alt-text",
            title="Public images have alternate text or captions",
            passed=alt_issue_count == 0,
            partial=public_images.count() == 0,
            detail=f"{alt_issue_count} public image alt/caption issue(s) found.",
            action_url="/dashboard/documents",
            severity="recommended",
            category="public_operations",
            examples=alt_examples,
        ),
        _check_item(
            key="operations-contact-visible",
            title="Official contact information is visible",
            passed=has_contact,
            detail=contact_detail,
            action_url="/dashboard/public-content",
            severity="critical",
            category="public_operations",
        ),
        _check_item(
            key="operations-disclosure-freshness",
            title="Published disclosure evidence is fresh",
            passed=disclosure_issue_count == 0,
            partial=disclosure_summary["expired_evidence_count"] == 0,
            detail=f"{disclosure_issue_count} stale/expired disclosure item(s) or evidence record(s) require review.",
            action_url="/dashboard/compliance",
            severity="critical",
            category="public_operations",
            examples=disclosure_summary["examples"],
        ),
    ]
    completed = sum(1 for check in checks if check["passed"])
    critical_open = sum(1 for check in checks if check["severity"] == "critical" and not check["passed"])
    score = round((completed / len(checks)) * 100) if checks else 100
    status_value = "blocked" if critical_open else "ready" if completed == len(checks) else "review_required"
    return {
        "tenant": tenant.slug,
        "status": status_value,
        "score": score,
        "summary": {
            "total": len(checks),
            "completed": completed,
            "critical_open": critical_open,
            "warnings_open": sum(1 for check in checks if check["severity"] != "critical" and not check["passed"]),
            "broken_link_critical_count": links["critical_count"],
            "broken_link_warning_count": links["warning_count"],
            "unpublished_count": unpublished_count,
            "review_pending_count": review_pending_count,
            "alt_issue_count": alt_issue_count,
            "disclosure_issue_count": disclosure_issue_count,
        },
        "checks": checks,
        "sections": {
            "public_availability": {
                "public_site_enabled": settings_obj.public_site_enabled,
                "maintenance_mode": config.maintenance_mode,
                "tenant_status": tenant.status,
                "robots_available": seo_status["robots_available"],
                "sitemap_available": seo_status["sitemap_available"],
                "public_urls": seo_status["public_urls"],
            },
            "broken_links": links,
            "drafts": {
                "pages": page_drafts.count(),
                "notices": notice_drafts.count(),
                "gallery_albums": gallery_drafts.count(),
                "review_pending": review_pending_count,
                "examples": draft_examples,
            },
            "alt_text": {
                "issue_count": alt_issue_count,
                "gallery_issues": gallery_alt_issues[:20],
                "public_asset_issues": public_asset_alt_issues[:20],
            },
            "contact": {
                "has_contact": has_contact,
                "primary_email": tenant.primary_email,
                "primary_phone": tenant.primary_phone,
                "directory_entries": ContactDirectoryEntry.objects.for_tenant(tenant).count(),
            },
            "disclosures": disclosure_summary,
        },
        "next_actions": [check for check in checks if not check["passed"]],
        "checked_at": timezone.now(),
    }


def models_q_contact_available():
    from django.db.models import Q

    return Q(email__gt="") | Q(phone__gt="")

def website_publish_readiness(tenant: Tenant, *, mutate: bool = True) -> dict[str, Any]:
    from .sample_guidance import sample_website_guidance

    config = ensure_website_config(tenant) if mutate else website_config_or_defaults(tenant)
    compliance = compliance_page_matrix(tenant)
    links = broken_link_report(tenant)
    page_issues = published_page_validation_issues(tenant)
    block_issues = reusable_block_readiness_issues(tenant)
    homepage_count = HomepageSection.objects.for_tenant(tenant).filter(is_active=True).count()
    navigation_count = PublicNavigationItem.objects.for_tenant(tenant).filter(is_active=True).count()
    footer_link_count = FooterLink.objects.for_tenant(tenant).filter(is_active=True).count()
    draft_page_count = PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.DRAFT).count()
    missing_critical_compliance = compliance["summary"]["critical_missing"]
    missing_warning_compliance = compliance["summary"]["warning_missing"]

    sample_guidance = sample_website_guidance(tenant)

    criteria = [
        _criterion("identity", "Website identity configured", "identity", "critical", bool(config.site_title.strip()), "Site title is configured." if config.site_title.strip() else "Site title is missing.", "/dashboard/website"),
        _criterion("contact", "Institution contact visible", "identity", "critical", not any(item["key"] == "contact" and not item["passed"] for item in compliance["items"]), "Public contact information is available." if not any(item["key"] == "contact" and not item["passed"] for item in compliance["items"]) else "Add phone/email, contact directory, or a contact page.", "/dashboard/public-content"),
        _criterion("homepage_sections", "Homepage has active sections", "homepage", "critical", homepage_count > 0, f"{homepage_count} active homepage section(s)." if homepage_count else "No active homepage sections are configured.", "/dashboard/website"),
        _criterion("navigation", "Public navigation configured", "navigation", "critical", navigation_count > 0, f"{navigation_count} active navigation item(s)." if navigation_count else "No active public navigation items are configured.", "/dashboard/website"),
        _criterion("footer", "Footer links configured", "navigation", "warning", footer_link_count > 0, f"{footer_link_count} active footer link(s)." if footer_link_count else "No active footer links are configured.", "/dashboard/website"),
        _criterion("critical_compliance", "Critical public pages/compliance routes ready", "compliance", "critical", missing_critical_compliance == 0, "All critical public page/compliance checks passed." if missing_critical_compliance == 0 else f"{missing_critical_compliance} critical public page/compliance item(s) missing.", "/dashboard/compliance"),
        _criterion("recommended_compliance", "Recommended public pages ready", "compliance", "warning", missing_warning_compliance == 0, "All recommended public page checks passed." if missing_warning_compliance == 0 else f"{missing_warning_compliance} recommended public page item(s) missing.", "/dashboard/website/pages"),
        _criterion("broken_links", "No critical broken public links", "links", "critical", links["critical_count"] == 0, "No critical broken links detected." if links["critical_count"] == 0 else f"{links['critical_count']} critical broken link issue(s).", "/dashboard/website"),
        _criterion("link_warnings", "No link warnings", "links", "warning", links["warning_count"] == 0, "No link warnings detected." if links["warning_count"] == 0 else f"{links['warning_count']} link warning(s) need review.", "/dashboard/website"),
        _criterion("published_page_validation", "Published pages validate cleanly", "content", "critical", len(page_issues) == 0, "Published structured pages are render-ready." if not page_issues else f"{len(page_issues)} published page(s) have validation or public-media problems.", "/dashboard/website/pages"),
        _criterion("reusable_blocks", "Ready reusable blocks are public-safe", "content", "warning", len(block_issues) == 0, "Reusable blocks marked ready are valid." if not block_issues else f"{len(block_issues)} reusable block(s) need media/content cleanup.", "/dashboard/website/blocks"),
        _criterion("draft_pages", "No draft pages pending publication", "content", "warning", draft_page_count == 0, "No draft public pages." if draft_page_count == 0 else f"{draft_page_count} draft page(s) still exist.", "/dashboard/website/pages"),
        _criterion("homepage_seo", "Homepage SEO metadata configured", "seo", "warning", bool(config.homepage_meta_title.strip() and config.homepage_meta_description.strip()), "Homepage SEO title and description are configured." if config.homepage_meta_title.strip() and config.homepage_meta_description.strip() else "Homepage SEO title/description should be added.", "/dashboard/website"),
        _criterion("maintenance_mode", "Maintenance mode disabled", "go_live", "critical", not config.maintenance_mode, "Maintenance mode is disabled." if not config.maintenance_mode else "Maintenance mode is enabled; public site is not ready for launch.", "/dashboard/website"),
        _criterion("sample_content_replaced", "Sample website content reviewed", "content", "warning", not sample_guidance.get("launch_blocking"), "No open sample-content markers were found." if not sample_guidance.get("launch_blocking") else f"{sample_guidance.get('open_sample_marker_count', 0)} generated sample marker(s) still need replacement or review.", "/dashboard/website/setup"),
    ]

    failed_critical = [item for item in criteria if item["severity"] == "critical" and not item["passed"]]
    failed_warnings = [item for item in criteria if item["severity"] != "critical" and not item["passed"]]
    passed_count = len([item for item in criteria if item["passed"]])
    score = round((passed_count / len(criteria)) * 100) if criteria else 100
    return {
        "tenant": tenant.slug,
        "status": "blocked" if failed_critical else "warning" if failed_warnings else "ready",
        "score": score,
        "summary": {
            "total": len(criteria),
            "passed": passed_count,
            "critical_failed": len(failed_critical),
            "warning_failed": len(failed_warnings),
        },
        "criteria": criteria,
        "next_actions": [
            {"title": item["title"], "severity": item["severity"], "detail": item["detail"], "action_url": item["action_url"]}
            for item in criteria
            if not item["passed"]
        ][:8],
        "compliance_pages": compliance,
        "broken_links": links,
        "published_page_issues": page_issues,
        "reusable_block_issues": block_issues,
        "sample_content_guidance": sample_guidance,
        "checked_at": timezone.now(),
    }



def _homepage_criterion(*, key: str, title: str, category: str, severity: str, passed: bool, detail: str, action_url: str, count: int | None = None, minimum: int | None = None) -> dict[str, Any]:
    payload = {
        "key": key,
        "title": title,
        "category": category,
        "severity": severity,
        "passed": passed,
        "detail": detail,
        "action_url": action_url,
    }
    if count is not None:
        payload["count"] = count
    if minimum is not None:
        payload["minimum"] = minimum
    return payload


def homepage_readiness_report(tenant: Tenant, *, include_inactive: bool = False) -> dict[str, Any]:
    """Dashboard-focused readiness report for the public homepage.

    This intentionally checks the homepage as a visitor would experience it:
    identity, hero, navigation, quick links, source-backed sections, contact,
    and footer. It does not replace full site publish readiness; it gives the
    master admin a simpler page-level checklist before publishing the front page.
    """
    config = ensure_website_config(tenant)
    sections_qs = HomepageSection.objects.for_tenant(tenant).order_by("sequence", "section_key")
    if include_inactive:
        active_sections_qs = _enabled_now(HomepageSection.objects.for_tenant(tenant))
    else:
        active_sections_qs = _enabled_now(sections_qs)
    active_sections = list(active_sections_qs)
    hero_sections = [section for section in active_sections if section.section_type == HomepageSection.SectionType.HERO_SLIDER]
    quick_link_sections = [section for section in active_sections if section.section_type == HomepageSection.SectionType.QUICK_LINKS]
    notice_sections = [section for section in active_sections if section.section_type == HomepageSection.SectionType.NOTICE_TICKER]
    section_payloads = homepage_sections_payload(tenant, include_inactive=include_inactive)
    source_errors = [
        {"section_key": section["section_key"], "title": section["title"], "errors": section.get("rendered_content", {}).get("validation", {}).get("errors", [])}
        for section in section_payloads
        if section.get("is_active", True) and section.get("rendered_content", {}).get("validation", {}).get("errors")
    ]
    source_warnings = [
        {"section_key": section["section_key"], "title": section["title"], "warnings": section.get("rendered_content", {}).get("validation", {}).get("warnings", [])}
        for section in section_payloads
        if section.get("is_active", True) and section.get("rendered_content", {}).get("validation", {}).get("warnings")
    ]

    navigation_roots = build_navigation_tree(tenant, menu_area=PublicNavigationItem.MenuArea.MAIN, include_inactive=False)
    navigation_count = len(navigation_roots)
    homepage_groups = quick_link_group_payload(tenant, include_inactive=False)
    homepage_quick_link_count = sum(len(group["links"]) for group in homepage_groups if group.get("area") == PublicLinkGroup.Area.HOMEPAGE)
    footer_columns = footer_payload(tenant, include_inactive=False)
    footer_link_count = sum(len(column.get("links", [])) for column in footer_columns)
    published_notice_count = Notice.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count()
    gallery_album_count = GalleryAlbum.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count()
    published_page_count = PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count()
    disclosure_summary = _disclosure_publication_summary(tenant)
    has_contact = bool((tenant.primary_email or "").strip() or (tenant.primary_phone or "").strip())
    has_address = bool((tenant.address or "").strip() or (tenant.city or "").strip() or (tenant.state or "").strip())

    criteria = [
        _homepage_criterion(
            key="identity",
            title="Institution identity",
            category="identity",
            severity="critical",
            passed=bool((config.site_title or tenant.name or "").strip()),
            detail="Homepage has a visible institution name." if (config.site_title or tenant.name or "").strip() else "Add the institution name in website settings.",
            action_url="/dashboard/website/setup",
        ),
        _homepage_criterion(
            key="hero_section",
            title="Homepage hero section",
            category="content",
            severity="critical",
            passed=bool(hero_sections),
            detail="A hero/banner section is active." if hero_sections else "Add or activate one hero/banner section.",
            action_url="/dashboard/website",
            count=len(hero_sections),
            minimum=1,
        ),
        _homepage_criterion(
            key="homepage_sections",
            title="Enough homepage sections",
            category="content",
            severity="recommended",
            passed=len(active_sections) >= 4,
            detail=f"{len(active_sections)} active homepage sections are available." if len(active_sections) >= 4 else "Use at least four homepage sections so the site does not look empty.",
            action_url="/dashboard/website/features",
            count=len(active_sections),
            minimum=4,
        ),
        _homepage_criterion(
            key="main_navigation",
            title="Main navigation",
            category="navigation",
            severity="critical",
            passed=navigation_count >= 4,
            detail=f"{navigation_count} top-level navigation links are active." if navigation_count >= 4 else "Create key menu links such as About, Academics, Notices, Disclosures, Gallery, and Contact.",
            action_url="/dashboard/website",
            count=navigation_count,
            minimum=4,
        ),
        _homepage_criterion(
            key="quick_links",
            title="Homepage quick links",
            category="navigation",
            severity="recommended",
            passed=bool(quick_link_sections) and homepage_quick_link_count >= 4,
            detail=f"{homepage_quick_link_count} homepage quick links are available." if homepage_quick_link_count >= 4 else "Add quick links for admissions, examination, syllabus, RTI/disclosure, and contact.",
            action_url="/dashboard/website/features",
            count=homepage_quick_link_count,
            minimum=4,
        ),
        _homepage_criterion(
            key="notices",
            title="Notice feed",
            category="updates",
            severity="recommended",
            passed=not bool(notice_sections) or published_notice_count > 0,
            detail=f"{published_notice_count} published notices are available." if published_notice_count else "Notice ticker is active but no published notice is available yet.",
            action_url="/dashboard/public-content",
            count=published_notice_count,
            minimum=1,
        ),
        _homepage_criterion(
            key="disclosures",
            title="UGC disclosure visibility",
            category="compliance",
            severity="critical",
            passed=disclosure_summary.get("published_or_not_applicable", 0) > 0 or published_page_count > 0,
            detail="Public disclosure or published pages are available." if disclosure_summary.get("published_or_not_applicable", 0) > 0 or published_page_count > 0 else "Publish disclosure content or draft pages before presenting the site as ready.",
            action_url="/dashboard/disclosures",
            count=int(disclosure_summary.get("published_or_not_applicable", 0)),
            minimum=1,
        ),
        _homepage_criterion(
            key="contact_details",
            title="Contact details",
            category="identity",
            severity="critical",
            passed=has_contact and has_address,
            detail="Public contact and location details are available." if has_contact and has_address else "Add email/phone and address/city/state so visitors can contact the institution.",
            action_url="/dashboard/website/setup",
        ),
        _homepage_criterion(
            key="footer",
            title="Footer links",
            category="navigation",
            severity="recommended",
            passed=footer_link_count >= 4,
            detail=f"{footer_link_count} footer links are active." if footer_link_count >= 4 else "Add footer links for policies, downloads, contact, RTI, sitemap, and important portals.",
            action_url="/dashboard/website",
            count=footer_link_count,
            minimum=4,
        ),
        _homepage_criterion(
            key="section_validation",
            title="Section data validation",
            category="quality",
            severity="critical",
            passed=len(source_errors) == 0,
            detail="No active homepage section has blocking configuration errors." if not source_errors else "Fix homepage section configuration errors before publishing.",
            action_url="/dashboard/website",
            count=len(source_errors),
            minimum=0,
        ),
    ]

    passed_count = sum(1 for item in criteria if item["passed"])
    failed_critical = [item for item in criteria if not item["passed"] and item["severity"] == "critical"]
    failed_warnings = [item for item in criteria if not item["passed"] and item["severity"] != "critical"]
    score = round((passed_count / len(criteria)) * 100) if criteria else 100
    return {
        "tenant": tenant.slug,
        "status": "blocked" if failed_critical else "warning" if failed_warnings else "ready",
        "score": score,
        "summary": {
            "total": len(criteria),
            "passed": passed_count,
            "critical_failed": len(failed_critical),
            "warning_failed": len(failed_warnings),
        },
        "criteria": criteria,
        "next_actions": [
            {"title": item["title"], "severity": item["severity"], "detail": item["detail"], "action_url": item["action_url"]}
            for item in criteria
            if not item["passed"]
        ][:8],
        "section_issues": {"errors": source_errors, "warnings": source_warnings},
        "content_counts": {
            "active_sections": len(active_sections),
            "main_navigation_links": navigation_count,
            "homepage_quick_links": homepage_quick_link_count,
            "published_notices": published_notice_count,
            "published_gallery_albums": gallery_album_count,
            "published_pages": published_page_count,
            "footer_links": footer_link_count,
        },
        "public_preview_url": f"/{tenant.slug}",
        "checked_at": timezone.now(),
    }


def homepage_theme_preview_payload(tenant: Tenant) -> dict[str, Any]:
    theme, _ = TenantTheme.objects.get_or_create(tenant=tenant)
    return {
        "primary_color": theme.primary_color,
        "secondary_color": theme.secondary_color,
        "accent_color": theme.accent_color,
        "font_family": theme.font_family,
        "homepage_layout_key": theme.homepage_layout_key,
        "logo_url": _file_public_url(theme.logo_file),
        "favicon_url": _file_public_url(theme.favicon_file),
        "custom_css": theme.custom_css,
    }


def homepage_contact_preview_payload(tenant: Tenant) -> dict[str, Any]:
    return {
        "institution": {
            "name": tenant.name,
            "email": tenant.primary_email,
            "phone": tenant.primary_phone,
            "address": tenant.address,
            "city": tenant.city,
            "state": tenant.state,
            "country": tenant.country,
        },
        "directory": [
            {
                "name": entry.name,
                "designation": entry.designation,
                "department": entry.department_name,
                "phone": entry.phone,
                "email": entry.email,
            }
            for entry in ContactDirectoryEntry.objects.for_tenant(tenant).order_by("sequence", "name")[:8]
        ],
    }


def homepage_visual_preview_payload(tenant: Tenant, *, include_inactive: bool = True) -> dict[str, Any]:
    return {
        "tenant": {"slug": tenant.slug, "name": tenant.name, "institution_type": tenant.institution_type},
        "website": public_website_payload(tenant),
        "theme": homepage_theme_preview_payload(tenant),
        "contact": homepage_contact_preview_payload(tenant),
        "navigation": build_navigation_tree(tenant, menu_area=PublicNavigationItem.MenuArea.MAIN, include_inactive=include_inactive),
        "sections": homepage_sections_payload(tenant, include_inactive=include_inactive),
        "quick_link_groups": quick_link_group_payload(tenant, include_inactive=include_inactive),
        "footer": footer_payload(tenant, include_inactive=include_inactive),
        "readiness": homepage_readiness_report(tenant, include_inactive=include_inactive),
        "preview_mode": {
            "is_dashboard_preview": True,
            "can_show_unpublished": include_inactive,
            "note": "Dashboard preview may include draft or inactive homepage sections when requested. The public site only shows active public content.",
        },
        "public_preview_url": f"/{tenant.slug}",
    }

def builder_preview_payload(tenant: Tenant, *, include_inactive: bool = True) -> dict[str, Any]:
    return {
        "tenant": {"slug": tenant.slug, "name": tenant.name, "institution_type": tenant.institution_type},
        "website": public_website_payload(tenant),
        "navigation": {
            area: build_navigation_tree(tenant, menu_area=area, include_inactive=include_inactive)
            for area in [
                PublicNavigationItem.MenuArea.TOPBAR,
                PublicNavigationItem.MenuArea.MAIN,
                PublicNavigationItem.MenuArea.FOOTER,
                PublicNavigationItem.MenuArea.SIDEBAR,
                PublicNavigationItem.MenuArea.MOBILE_QUICK,
            ]
        },
        "homepage_sections": homepage_sections_payload(tenant, include_inactive=include_inactive),
        "homepage_readiness": homepage_readiness_report(tenant, include_inactive=include_inactive),
        "homepage_visual_preview": homepage_visual_preview_payload(tenant, include_inactive=include_inactive),
        "public_preview_url": f"/{tenant.slug}",
        "preview_mode": {
            "is_dashboard_preview": True,
            "can_show_unpublished": include_inactive,
            "note": "Builder preview may include draft/inactive records when requested; the public site displays active public records only.",
        },
        "quick_link_groups": quick_link_group_payload(tenant, include_inactive=include_inactive),
        "footer": footer_payload(tenant, include_inactive=include_inactive),
        "reusable_blocks": [
            reusable_content_block_payload(block)
            for block in ReusableContentBlock.objects.for_tenant(tenant)
            .prefetch_related("linked_assets")
            .order_by("block_type", "title")
            if include_inactive or block.is_active
        ],
        "publish_readiness": website_publish_readiness(tenant),
        "broken_links": broken_link_report(tenant),
        "localization": website_localization_summary(tenant),
        "accessibility": website_accessibility_audit(tenant),
    }


def public_website_payload(tenant: Tenant, *, ensure: bool = True) -> dict[str, Any]:
    config = ensure_website_config(tenant) if ensure else website_config_or_defaults(tenant)
    return {
        "site_title": config.site_title,
        "tagline": config.tagline,
        "template_key": config.default_template_key,
        "homepage_template_key": config.homepage_template_key,
        "header_variant": config.header_variant,
        "footer_variant": config.footer_variant,
        "default_language": config.default_language,
        "enabled_languages": config.enabled_languages,
        "language_options": [
            {"code": code, "label": _language_label(code), "is_default": code == (config.default_language or "en").strip().lower()}
            for code in _configured_languages(config)
        ],
        "features": {
            "language_switch": config.enable_language_switch,
            "notice_ticker": config.enable_notice_ticker,
            "admission_alert": config.enable_admission_alert,
            "search": config.enable_search,
            "accessibility_toolbar": config.enable_accessibility_toolbar,
            "dark_mode_toggle": config.enable_dark_mode_toggle,
            "breadcrumbs": config.enable_breadcrumbs,
            "public_login_links": config.enable_public_login_links,
        },
        "maintenance": {"enabled": config.maintenance_mode, "message": config.maintenance_message},
        "seo": {
            "robots_policy": config.robots_policy,
            "homepage_meta_title": config.homepage_meta_title,
            "homepage_meta_description": config.homepage_meta_description,
        },
    }


def website_overview(tenant: Tenant) -> dict[str, Any]:
    from .sample_guidance import sample_website_guidance

    ensure_website_config(tenant)
    now = timezone.now()
    expired_notices = Notice.objects.for_tenant(tenant).filter(expires_at__lt=now).count()
    return {
        "config": public_website_payload(tenant),
        "counts": {
            "homepage_sections": HomepageSection.objects.for_tenant(tenant).count(),
            "active_homepage_sections": _enabled_now(HomepageSection.objects.for_tenant(tenant)).count(),
            "footer_columns": FooterColumn.objects.for_tenant(tenant).count(),
            "footer_links": FooterLink.objects.for_tenant(tenant).count(),
            "quick_link_groups": PublicLinkGroup.objects.for_tenant(tenant).count(),
            "quick_links": PublicQuickLink.objects.for_tenant(tenant).count(),
            "navigation_items": PublicNavigationItem.objects.for_tenant(tenant).count(),
            "reusable_blocks": ReusableContentBlock.objects.for_tenant(tenant).count(),
            "published_pages": PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count(),
            "draft_pages": PublicPage.objects.for_tenant(tenant).filter(status=PublicContentStatus.DRAFT).count(),
            "published_notices": Notice.objects.for_tenant(tenant).filter(status=PublicContentStatus.PUBLISHED).count(),
            "expired_notices": expired_notices,
        },
        "recent_homepage_sections": list(
            HomepageSection.objects.for_tenant(tenant).order_by("sequence", "section_key").values(
                "id", "section_key", "title", "section_type", "source_type", "sequence", "is_active"
            )[:10]
        ),
        "footer_columns": list(
            FooterColumn.objects.for_tenant(tenant).annotate(link_count=Count("links")).order_by("sequence").values(
                "id", "title", "sequence", "is_active", "link_count"
            )[:10]
        ),
        "sample_content_guidance": sample_website_guidance(tenant),
    }




def _check_status(passed: bool, partial: bool = False) -> str:
    if passed:
        return "complete"
    return "in_progress" if partial else "pending"


def _check_item(
    *,
    key: str,
    title: str,
    passed: bool,
    detail: str,
    action_url: str,
    severity: str = "recommended",
    category: str = "setup",
    partial: bool = False,
    examples: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "category": category,
        "severity": severity,
        "status": _check_status(passed, partial),
        "passed": passed,
        "detail": detail,
        "action_url": action_url,
        "examples": examples or [],
    }


def _stage_payload(key: str, title: str, description: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(items)
    completed = sum(1 for item in items if item["passed"])
    blocked = sum(1 for item in items if item["severity"] == "critical" and not item["passed"])
    score = round((completed / total) * 100) if total else 100
    if blocked:
        status = "blocked"
    elif completed == total:
        status = "complete"
    elif completed:
        status = "in_progress"
    else:
        status = "pending"
    return {
        "key": key,
        "title": title,
        "description": description,
        "status": status,
        "score": score,
        "summary": {"total": total, "completed": completed, "critical_open": blocked},
        "items": items,
    }


def website_onboarding_checklist(tenant: Tenant, *, mutate: bool = False) -> dict[str, Any]:
    """Guided local-first onboarding checklist for the website-builder MVP.

    Defaults to read-only behavior so welcome/setup GET endpoints do not
    silently create tenant website configuration or theme rows. Explicit
    setup/apply flows may pass mutate=True if they need persisted defaults.
    """
    config = ensure_website_config(tenant) if mutate else website_config_or_defaults(tenant)
    if mutate:
        theme, _ = TenantTheme.objects.get_or_create(tenant=tenant)
    else:
        theme = TenantTheme.objects.filter(tenant=tenant).first() or TenantTheme(tenant=tenant)
    pages = PublicPage.objects.for_tenant(tenant)
    published_pages = pages.filter(status=PublicContentStatus.PUBLISHED)
    draft_pages = pages.exclude(status=PublicContentStatus.PUBLISHED)
    homepage_sections_total = HomepageSection.objects.for_tenant(tenant).count()
    homepage_sections_active = HomepageSection.objects.for_tenant(tenant).filter(is_active=True).count()
    navigation_roots = PublicNavigationItem.objects.for_tenant(tenant).filter(parent__isnull=True, is_active=True).count()
    footer_links = FooterLink.objects.for_tenant(tenant).filter(is_active=True).count()
    quick_links = PublicQuickLink.objects.for_tenant(tenant).filter(is_active=True).count()
    ready_blocks = ReusableContentBlock.objects.for_tenant(tenant).filter(is_active=True, status=ReusableContentBlock.BlockStatus.READY).count()
    public_media = FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).count()
    review = website_review_queue(tenant)
    readiness = website_publish_readiness(tenant, mutate=mutate)
    localization = website_localization_summary(tenant, mutate=mutate)
    accessibility = website_accessibility_audit(tenant, mutate=mutate)
    broken_links = readiness["broken_links"]

    identity_items = [
        _check_item(
            key="identity-title",
            title="Confirm website title",
            passed=bool(config.site_title.strip()),
            detail=f"Current title: {config.site_title or 'Not set'}.",
            action_url="/dashboard/website",
            severity="critical",
            category="identity",
        ),
        _check_item(
            key="identity-tagline",
            title="Add an institutional tagline",
            passed=bool(config.tagline.strip()),
            partial=bool(config.site_title.strip()),
            detail="A short tagline improves the public homepage and browser/social previews.",
            action_url="/dashboard/website",
            category="identity",
            examples=["A state university committed to teaching, research, and student success."],
        ),
        _check_item(
            key="identity-theme",
            title="Add logo/theme assets",
            passed=theme.logo_file_id is not None,
            detail="Logo support is available through tenant theme/site settings. Add it before formal handoff.",
            action_url="/dashboard/site-settings",
            category="identity",
        ),
        _check_item(
            key="identity-contact",
            title="Publish contact information",
            passed=bool(tenant.primary_email or tenant.primary_phone or ContactDirectoryEntry.objects.for_tenant(tenant).exists()),
            detail="At least one official email, phone number, or contact-directory entry should be public.",
            action_url="/dashboard/public-content",
            severity="critical",
            category="identity",
        ),
    ]
    builder_items = [
        _check_item(
            key="builder-preset",
            title="Apply a website preset",
            passed=homepage_sections_total > 0 and navigation_roots > 0,
            partial=homepage_sections_total > 0 or navigation_roots > 0,
            detail=f"{homepage_sections_total} homepage section(s) and {navigation_roots} active root navigation item(s) found.",
            action_url="/dashboard/website",
            severity="critical",
            category="builder",
        ),
        _check_item(
            key="builder-homepage",
            title="Configure homepage sections",
            passed=homepage_sections_active >= 4,
            partial=homepage_sections_active > 0,
            detail=f"{homepage_sections_active} active section(s). Recommended minimum: hero, notices, quick links, compliance/disclosures.",
            action_url="/dashboard/website",
            category="builder",
        ),
        _check_item(
            key="builder-navigation",
            title="Review navigation tree",
            passed=navigation_roots >= 4,
            partial=navigation_roots > 0,
            detail=f"{navigation_roots} active root navigation item(s). Add menu items for About, Notices, Disclosures, Gallery, and Contact/Search.",
            action_url="/dashboard/website",
            category="builder",
        ),
        _check_item(
            key="builder-footer",
            title="Configure footer and quick links",
            passed=footer_links >= 3 and quick_links >= 3,
            partial=footer_links > 0 or quick_links > 0,
            detail=f"{footer_links} active footer link(s), {quick_links} active quick link(s).",
            action_url="/dashboard/website",
            category="builder",
        ),
    ]
    content_items = [
        _check_item(
            key="content-structured-pages",
            title="Create structured public pages",
            passed=published_pages.count() >= 3,
            partial=published_pages.exists(),
            detail=f"{published_pages.count()} published page(s), {draft_pages.count()} draft/review page(s).",
            action_url="/dashboard/website/pages",
            severity="critical" if not published_pages.exists() else "recommended",
            category="content",
        ),
        _check_item(
            key="content-reusable-blocks",
            title="Prepare reusable content blocks",
            passed=ready_blocks >= 1,
            partial=ReusableContentBlock.objects.for_tenant(tenant).exists(),
            detail=f"{ready_blocks} reusable block(s) marked ready.",
            action_url="/dashboard/website/blocks",
            category="content",
        ),
        _check_item(
            key="content-public-media",
            title="Review public media assets",
            passed=public_media >= 1,
            partial=public_media > 0,
            detail=f"{public_media} public media/document asset(s) are available for website rendering.",
            action_url="/dashboard/documents",
            category="content",
        ),
        _check_item(
            key="content-review-queue",
            title="Clear review queue",
            passed=review["summary"]["under_review"] == 0 and review["summary"]["changes_requested"] == 0,
            partial=review["summary"]["approved"] > 0,
            detail=f"{review['summary']['under_review']} under review, {review['summary']['changes_requested']} changes requested, {review['summary']['approved']} approved.",
            action_url="/dashboard/website/review",
            category="content",
        ),
    ]
    compliance_items = [
        _check_item(
            key="compliance-readiness",
            title="Pass publish-readiness blockers",
            passed=readiness["summary"]["critical_failed"] == 0,
            partial=readiness["score"] >= 50,
            detail=f"{readiness['summary']['critical_failed']} critical blocker(s), {readiness['summary']['warning_failed']} warning(s). Score: {readiness['score']}%.",
            action_url="/dashboard/website",
            severity="critical",
            category="compliance",
        ),
        _check_item(
            key="compliance-broken-links",
            title="Resolve broken public links",
            passed=broken_links["critical_count"] == 0,
            partial=broken_links["warning_count"] == 0,
            detail=f"{broken_links['critical_count']} critical link issue(s), {broken_links['warning_count']} warning(s).",
            action_url="/dashboard/website",
            severity="critical",
            category="compliance",
        ),
        _check_item(
            key="compliance-accessibility",
            title="Address accessibility blockers",
            passed=accessibility["summary"]["critical_failed"] == 0,
            partial=accessibility["score"] >= 50,
            detail=f"Accessibility score: {accessibility['score']}%. {accessibility['summary']['critical_failed']} critical failure(s).",
            action_url="/dashboard/website",
            severity="critical",
            category="compliance",
        ),
        _check_item(
            key="compliance-localization",
            title="Check bilingual readiness",
            passed=localization["summary"]["lowest_coverage_percent"] >= 80 or localization["summary"]["non_default_languages"] == 0,
            partial=localization["summary"]["lowest_coverage_percent"] > 0,
            detail=f"Lowest non-default translation coverage: {localization['summary']['lowest_coverage_percent']}%.",
            action_url="/dashboard/website",
            category="compliance",
        ),
    ]

    stages = [
        _stage_payload("identity", "Institution identity", "Basic public identity and official contact information.", identity_items),
        _stage_payload("builder", "Website structure", "Preset, homepage, navigation, footer, and quick-link configuration.", builder_items),
        _stage_payload("content", "Content preparation", "Structured pages, reusable blocks, media, and review queue cleanup.", content_items),
        _stage_payload("compliance", "Compliance and launch checks", "Publish readiness, link health, accessibility, and localization checks.", compliance_items),
    ]
    all_items = [item for stage in stages for item in stage["items"]]
    completed = sum(1 for item in all_items if item["passed"])
    critical_open = sum(1 for item in all_items if item["severity"] == "critical" and not item["passed"])
    score = round((completed / len(all_items)) * 100) if all_items else 100
    next_items = [item for item in all_items if not item["passed"]]
    next_items.sort(key=lambda item: (0 if item["severity"] == "critical" else 1, item["category"], item["title"]))
    return {
        "tenant": tenant.slug,
        "status": "blocked" if critical_open else "ready" if completed == len(all_items) else "in_progress",
        "score": score,
        "summary": {"total": len(all_items), "completed": completed, "critical_open": critical_open, "stages": len(stages)},
        "stages": stages,
        "next_actions": next_items[:8],
        "public_preview_url": f"/{tenant.slug}",
        "dashboard_urls": {
            "website": "/dashboard/website",
            "pages": "/dashboard/website/pages",
            "blocks": "/dashboard/website/blocks",
            "review": "/dashboard/website/review",
            "documents": "/dashboard/documents",
        },
        "checked_at": timezone.now(),
    }


def website_phase1_handoff_summary(tenant: Tenant) -> dict[str, Any]:
    """Consolidated handoff status for local website-builder MVP validation."""
    overview = website_overview(tenant)
    readiness = website_publish_readiness(tenant)
    accessibility = website_accessibility_audit(tenant)
    localization = website_localization_summary(tenant)
    onboarding = website_onboarding_checklist(tenant)
    review = website_review_queue(tenant)
    health = website_health_without_handoff(tenant)
    backend_checks = [
        {"label": "Django system check", "command": "python manage.py check"},
        {"label": "Migration drift", "command": "python manage.py makemigrations --check --dry-run"},
        {"label": "Website-config tests", "command": "python manage.py test tests.website_config"},
        {"label": "Local smoke test", "command": "python manage.py smoke_local"},
        {"label": "Local MVP report", "command": "python manage.py local_mvp_report"},
    ]
    frontend_checks = [
        {"label": "Install/update frontend packages", "command": "npm install"},
        {"label": "Production frontend build", "command": "npm run build"},
        {"label": "TypeScript validation", "command": "npx tsc --noEmit"},
    ]
    return {
        "tenant": tenant.slug,
        "status": "local_mvp_ready" if onboarding["summary"]["critical_open"] == 0 and readiness["summary"]["critical_failed"] == 0 else "needs_mvp_cleanup",
        "score": min(onboarding["score"], readiness["score"], accessibility["score"]),
        "public_demo_url": f"http://localhost:3000/{tenant.slug}",
        "dashboard_url": "http://localhost:3000/auth/login",
        "admin_routes": [
            "/dashboard/website",
            "/dashboard/website/pages",
            "/dashboard/website/blocks",
            "/dashboard/website/review",
        ],
        "public_routes": [
            f"/{tenant.slug}",
            f"/{tenant.slug}/pages/about",
            f"/{tenant.slug}/disclosures",
            f"/{tenant.slug}/notices",
            f"/{tenant.slug}/gallery",
            f"/{tenant.slug}/search",
        ],
        "module_counts": overview["counts"],
        "readiness": {"status": readiness["status"], "score": readiness["score"], "summary": readiness["summary"]},
        "accessibility": {"status": accessibility["status"], "score": accessibility["score"], "summary": accessibility["summary"]},
        "localization": {"default_language": localization["default_language"], "summary": localization["summary"]},
        "onboarding": {"status": onboarding["status"], "score": onboarding["score"], "summary": onboarding["summary"]},
        "review_queue": review["summary"],
        "health": {"status": health["status"], "critical_messages": health["critical_messages"]},
        "validation_commands": {"backend": backend_checks, "frontend": frontend_checks},
        "handoff_notes": [
            "Keep using local_sqlite settings until the website-builder MVP has passed backend and frontend validation locally.",
            "Treat critical onboarding/readiness blockers as website-builder MVP defects before production hardening.",
            "Do not move to production-hardening tasks until the public website workflow is stable for the demo tenant.",
        ],
        "checked_at": timezone.now(),
    }



def _launch_stage_from_criteria(key: str, title: str, description: str, criteria: list[dict[str, Any]], *, action_url: str) -> dict[str, Any]:
    items = []
    for item in criteria:
        items.append(_check_item(
            key=f"{key}-{item['key']}",
            title=item["title"],
            passed=bool(item.get("passed")),
            detail=item.get("detail", ""),
            action_url=item.get("action_url") or action_url,
            severity=item.get("severity", "recommended"),
            category=key,
            partial=False,
        ))
    return _stage_payload(key, title, description, items)


def _launch_status_from_stages(stages: list[dict[str, Any]], config: WebsiteConfig, tenant: Tenant) -> str:
    critical_open = sum(stage["summary"]["critical_open"] for stage in stages)
    total_items = sum(stage["summary"]["total"] for stage in stages)
    completed = sum(stage["summary"]["completed"] for stage in stages)
    if critical_open:
        return "blocked"
    if config.maintenance_mode or tenant.status != Tenant.Status.ACTIVE:
        return "ready_to_open"
    if completed == total_items:
        return "launched"
    return "review_required"


def website_launch_center_payload(tenant: Tenant) -> dict[str, Any]:
    from apps.public_site.seo import public_seo_status
    from apps.public_site.public_urls import public_url_payload
    from apps.tenants.domain_management import ensure_subdomain_fallback
    from apps.tenants.models import TenantDomain

    """Single go-live centre for master admins.

    The lower-level readiness functions remain independent; this function converts
    them into one simple launch-oriented payload. It deliberately avoids production
    deployment assumptions and is suitable for the local-first MVP.
    """
    config = ensure_website_config(tenant)
    settings, _ = TenantSettings.objects.get_or_create(tenant=tenant)
    branding = None
    try:
        from .branding import branding_readiness_payload

        branding = branding_readiness_payload(tenant, {})
    except Exception:  # Defensive: launch centre must still load if branding checks change.
        branding = {
            "status": "warning",
            "score": 0,
            "summary": {"total": 0, "passed": 0, "critical_failed": 0, "warning_failed": 0},
            "criteria": [],
            "next_actions": [],
        }
    homepage = homepage_readiness_report(tenant)
    publish = website_publish_readiness(tenant)
    accessibility = website_accessibility_audit(tenant)
    localization = website_localization_summary(tenant)
    links = broken_link_report(tenant)
    compliance = compliance_page_matrix(tenant)
    review = website_review_queue(tenant)
    public_ops = public_operations_readiness(tenant)
    overview = website_overview(tenant)
    seo_status = public_seo_status(tenant)
    launch_public_urls = public_url_payload(tenant)
    ensure_subdomain_fallback(tenant)
    domains = list(TenantDomain.objects.filter(tenant=tenant).order_by("-is_primary", "domain_type", "domain"))
    primary_domain = next((domain for domain in domains if domain.is_primary), None)
    custom_domains = [domain for domain in domains if domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN]
    verified_custom_domains = [domain for domain in custom_domains if domain.verification_status == TenantDomain.VerificationStatus.VERIFIED]

    # Link health is not represented as criteria in broken_link_report, so build a small stage here.
    link_items = [
        _check_item(
            key="links-critical",
            title="No missing or empty public links",
            passed=links["critical_count"] == 0,
            detail="No critical public link issues." if links["critical_count"] == 0 else f"{links['critical_count']} critical public link issue(s).",
            action_url="/dashboard/website/navigation",
            severity="critical",
            category="link_health",
        ),
        _check_item(
            key="links-warnings",
            title="Review public link warnings",
            passed=links["warning_count"] == 0,
            detail="No link warnings." if links["warning_count"] == 0 else f"{links['warning_count']} warning(s), mostly malformed internal/external link formats.",
            action_url="/dashboard/website/navigation",
            severity="recommended",
            category="link_health",
            partial=links["critical_count"] == 0,
        ),
    ]
    content_items = [
        _check_item(
            key="content-published-pages",
            title="Publish essential website pages",
            passed=overview["counts"]["published_pages"] >= 3,
            partial=overview["counts"]["published_pages"] > 0,
            detail=f"{overview['counts']['published_pages']} published page(s), {overview['counts']['draft_pages']} draft page(s).",
            action_url="/dashboard/website/pages",
            severity="critical" if overview["counts"]["published_pages"] == 0 else "recommended",
            category="content",
        ),
        _check_item(
            key="content-review-queue",
            title="Clear pending review items",
            passed=review["summary"]["under_review"] == 0 and review["summary"]["changes_requested"] == 0,
            partial=review["summary"].get("approved", 0) > 0,
            detail=f"{review['summary']['under_review']} under review, {review['summary']['changes_requested']} changes requested.",
            action_url="/dashboard/website/review",
            severity="recommended",
            category="content",
        ),
    ]
    seo_items = [
        _check_item(
            key="seo-homepage-metadata",
            title="Homepage SEO metadata is configured",
            passed=bool(seo_status["homepage_metadata_configured"]),
            detail="Homepage SEO title and description are configured." if seo_status["homepage_metadata_configured"] else "Add homepage SEO title and description before launch.",
            action_url="/dashboard/website/branding",
            severity="recommended",
            category="seo",
        ),
        _check_item(
            key="seo-robots-file",
            title="Robots.txt is available",
            passed=bool(seo_status["robots_available"]),
            detail=f"Robots policy: {seo_status['robots_policy']}.",
            action_url="/dashboard/website/launch",
            severity="critical",
            category="seo",
        ),
        _check_item(
            key="seo-sitemap-file",
            title="Sitemap.xml is available",
            passed=bool(seo_status["sitemap_available"]),
            partial=bool(seo_status["robots_available"]),
            detail="Sitemap is available for published public routes." if seo_status["sitemap_available"] else "Sitemap is unavailable while the site is disabled or under maintenance.",
            action_url="/dashboard/website/launch",
            severity="recommended",
            category="seo",
        ),
        _check_item(
            key="seo-core-routes-discoverable",
            title="Core public routes are discoverable",
            passed=seo_status["discoverable_route_count"] >= 8,
            detail=f"{seo_status['discoverable_route_count']} core public routes are registered for discovery.",
            action_url="/dashboard/website/launch",
            severity="recommended",
            category="seo",
            examples=list(seo_status["discoverable_routes"]),
        ),
    ]

    domain_items = [
        _check_item(
            key="domain-primary-verified",
            title="Primary public domain is verified",
            passed=bool(primary_domain and primary_domain.verification_status == TenantDomain.VerificationStatus.VERIFIED),
            detail=f"Primary domain: {primary_domain.domain}." if primary_domain else "No primary domain is configured.",
            action_url="/dashboard/site-settings",
            severity="critical",
            category="domain",
        ),
        _check_item(
            key="domain-custom-connected",
            title="Custom institution domain connected where required",
            passed=bool(verified_custom_domains),
            partial=bool(custom_domains),
            detail=f"{len(verified_custom_domains)} verified custom domain(s), {len(custom_domains)} custom request(s). Subdomain fallback remains available.",
            action_url="/dashboard/site-settings",
            severity="recommended",
            category="domain",
        ),
        _check_item(
            key="domain-ssl-ready",
            title="Primary domain SSL status is ready",
            passed=bool(primary_domain and primary_domain.ssl_status in {TenantDomain.SSLStatus.ACTIVE, TenantDomain.SSLStatus.PROVISIONING}),
            partial=bool(primary_domain and primary_domain.verification_status == TenantDomain.VerificationStatus.VERIFIED),
            detail=f"SSL status: {primary_domain.ssl_status}." if primary_domain else "No primary domain selected.",
            action_url="/dashboard/site-settings",
            severity="critical",
            category="domain",
        ),
        _check_item(
            key="domain-redirect-reviewed",
            title="www/non-www redirect mode reviewed",
            passed=not custom_domains or any(domain.redirect_mode != TenantDomain.RedirectMode.NONE for domain in custom_domains),
            partial=bool(custom_domains),
            detail="Redirect mode configured for at least one custom domain." if any(domain.redirect_mode != TenantDomain.RedirectMode.NONE for domain in custom_domains) else "Choose a redirect mode when adding custom www/apex domains.",
            action_url="/dashboard/site-settings",
            severity="recommended",
            category="domain",
        ),
    ]

    launch_items = [
        _check_item(
            key="launch-tenant-active",
            title="Institution account is active",
            passed=tenant.status == Tenant.Status.ACTIVE,
            partial=tenant.status == Tenant.Status.ONBOARDING,
            detail=f"Current institution status: {tenant.status}.",
            action_url="/dashboard/website/launch",
            severity="critical",
            category="launch",
        ),
        _check_item(
            key="launch-public-site-enabled",
            title="Public website is enabled",
            passed=bool(settings.public_site_enabled),
            detail="Public site is enabled." if settings.public_site_enabled else "Public site is disabled in tenant settings.",
            action_url="/dashboard/website/launch",
            severity="critical",
            category="launch",
        ),
        _check_item(
            key="launch-maintenance-off",
            title="Maintenance mode is off",
            passed=not config.maintenance_mode,
            partial=False,
            detail="Maintenance mode is off." if not config.maintenance_mode else "Maintenance mode is on; visitors will not see the final website normally.",
            action_url="/dashboard/website/launch",
            severity="critical",
            category="launch",
        ),
        _check_item(
            key="launch-indexing-policy",
            title="Search-engine indexing policy reviewed",
            passed=config.robots_policy == WebsiteConfig.RobotsPolicy.INDEX_FOLLOW,
            partial=config.robots_policy != WebsiteConfig.RobotsPolicy.NOINDEX_NOFOLLOW,
            detail=f"Current robots policy: {config.robots_policy}.",
            action_url="/dashboard/website/launch",
            severity="recommended",
            category="launch",
        ),
    ]

    stages = [
        _launch_stage_from_criteria(
            "branding",
            "Branding and identity",
            "Institution name, logo, colours, contact details and visual identity.",
            branding.get("criteria", []),
            action_url="/dashboard/website/branding",
        ),
        _launch_stage_from_criteria(
            "homepage",
            "Homepage readiness",
            "Hero, sections, notices, quick links, contact and public entry-page quality.",
            homepage.get("criteria", []),
            action_url="/dashboard/website/homepage",
        ),
        _launch_stage_from_criteria(
            "publish",
            "Website structure and compliance",
            "Navigation, footer, public pages, disclosures and publication blockers.",
            publish.get("criteria", []),
            action_url="/dashboard/website/pages",
        ),
        _stage_payload("content", "Content workflow", "Draft pages and review queue items that need final attention.", content_items),
        _launch_stage_from_criteria(
            "accessibility",
            "Accessibility and public usability",
            "Accessibility toolbar, colours, search, language support and user-centric access.",
            accessibility.get("criteria", []),
            action_url="/dashboard/website/branding",
        ),
        _stage_payload("links", "Public link health", "Navigation, footer and quick-link URL checks.", link_items),
        _stage_payload("seo", "SEO and public discovery", "Robots.txt, sitemap.xml, metadata and route discovery checks.", seo_items),
        _stage_payload("domain", "Domain and SSL", "Subdomain fallback, custom-domain DNS verification, SSL and redirect readiness.", domain_items),
        _stage_payload("operations", "Public operations", "Broken links, drafts, contact visibility, image alt text, disclosure freshness and uptime readiness.", public_ops.get("checks", [])),
        _stage_payload("launch", "Launch controls", "Final switches that control public visibility and indexing.", launch_items),
    ]
    total_items = sum(stage["summary"]["total"] for stage in stages)
    completed_items = sum(stage["summary"]["completed"] for stage in stages)
    critical_open = sum(stage["summary"]["critical_open"] for stage in stages)
    score = round((completed_items / total_items) * 100) if total_items else 100
    status = _launch_status_from_stages(stages, config, tenant)
    next_actions = [item for stage in stages for item in stage["items"] if not item["passed"]]
    next_actions.sort(key=lambda item: (0 if item["severity"] == "critical" else 1, item["category"], item["title"]))
    can_open = critical_open == 0
    return {
        "tenant": {
            "id": str(tenant.id),
            "slug": tenant.slug,
            "name": tenant.name,
            "short_name": tenant.short_name,
            "status": tenant.status,
        },
        "status": status,
        "score": score,
        "summary": {
            "total": total_items,
            "completed": completed_items,
            "critical_open": critical_open,
            "warnings_open": sum(1 for item in next_actions if item["severity"] != "critical"),
            "stages": len(stages),
        },
        "public_status": {
            "public_site_enabled": settings.public_site_enabled,
            "maintenance_mode": config.maintenance_mode,
            "maintenance_message": config.maintenance_message,
            "robots_policy": config.robots_policy,
            "tenant_status": tenant.status,
            "public_url": launch_public_urls["homepage_url"],
            "local_public_url": f"http://localhost:3000/{tenant.slug}",
            "canonical_base_url": launch_public_urls["canonical_base_url"],
            "route_strategy": launch_public_urls["route_strategy"],
            "robots_txt_url": seo_status["seo_files"]["robots_txt"],
            "sitemap_xml_url": seo_status["seo_files"]["sitemap_xml"],
            "primary_domain": primary_domain.domain if primary_domain else "",
            "custom_domain_count": len(custom_domains),
            "verified_custom_domain_count": len(verified_custom_domains),
        },
        "stages": stages,
        "next_actions": next_actions[:12],
        "source_reports": {
            "branding": {"status": branding.get("status"), "score": branding.get("score"), "summary": branding.get("summary")},
            "homepage": {"status": homepage.get("status"), "score": homepage.get("score"), "summary": homepage.get("summary")},
            "publish_readiness": {"status": publish.get("status"), "score": publish.get("score"), "summary": publish.get("summary")},
            "accessibility": {"status": accessibility.get("status"), "score": accessibility.get("score"), "summary": accessibility.get("summary")},
            "localization": {"default_language": localization.get("default_language"), "summary": localization.get("summary")},
            "compliance": compliance.get("summary"),
            "review_queue": review.get("summary"),
            "broken_links": {"status": links.get("status"), "critical_count": links.get("critical_count"), "warning_count": links.get("warning_count")},
            "public_operations": {"status": public_ops.get("status"), "score": public_ops.get("score"), "summary": public_ops.get("summary")},
            "seo": seo_status,
            "domains": {
                "primary_domain": primary_domain.domain if primary_domain else "",
                "domains": [
                    {
                        "domain": domain.domain,
                        "domain_type": domain.domain_type,
                        "is_primary": domain.is_primary,
                        "verification_status": domain.verification_status,
                        "ssl_status": domain.ssl_status,
                        "redirect_mode": domain.redirect_mode,
                    }
                    for domain in domains
                ],
            },
        },
        "counts": overview["counts"],
        "launch_actions": {
            "can_open_public_site": can_open,
            "open_blocked_reason": "No critical launch blockers." if can_open else f"{critical_open} critical launch blocker(s) must be fixed first.",
            "available": [
                {"key": "open_public_site", "label": "Open public website", "requires_no_critical_blockers": True},
                {"key": "put_under_maintenance", "label": "Put website under maintenance", "requires_no_critical_blockers": False},
                {"key": "enable_indexing", "label": "Allow search-engine indexing", "requires_no_critical_blockers": False},
                {"key": "disable_indexing", "label": "Block search-engine indexing", "requires_no_critical_blockers": False},
                {"key": "mark_tenant_active", "label": "Mark institution active", "requires_no_critical_blockers": False},
            ],
        },
        "checked_at": timezone.now(),
    }


def apply_launch_action(tenant: Tenant, payload: dict[str, Any], *, actor=None) -> dict[str, Any]:
    action = payload.get("action")
    force = bool(payload.get("force", False))
    message = (payload.get("maintenance_message") or "Website is temporarily under maintenance. Please check again later.").strip()
    config = ensure_website_config(tenant)
    settings, _ = TenantSettings.objects.get_or_create(tenant=tenant)

    if action not in {"open_public_site", "put_under_maintenance", "enable_indexing", "disable_indexing", "mark_tenant_active"}:
        raise ValidationError({"action": "Unsupported launch-centre action."})

    if action == "open_public_site":
        readiness = website_launch_center_payload(tenant)
        if readiness["summary"]["critical_open"] and not force:
            raise ValidationError({"action": readiness["launch_actions"]["open_blocked_reason"]})
        tenant.status = Tenant.Status.ACTIVE
        tenant.save(update_fields=["status", "updated_at"])
        settings.public_site_enabled = True
        settings.save(update_fields=["public_site_enabled", "updated_at"])
        config.maintenance_mode = False
        config.maintenance_message = ""
        config.robots_policy = WebsiteConfig.RobotsPolicy.INDEX_FOLLOW
        config.full_clean()
        config.save(update_fields=["maintenance_mode", "maintenance_message", "robots_policy", "updated_at"])
    elif action == "put_under_maintenance":
        config.maintenance_mode = True
        config.maintenance_message = message
        config.full_clean()
        config.save(update_fields=["maintenance_mode", "maintenance_message", "updated_at"])
    elif action == "enable_indexing":
        config.robots_policy = WebsiteConfig.RobotsPolicy.INDEX_FOLLOW
        config.full_clean()
        config.save(update_fields=["robots_policy", "updated_at"])
    elif action == "disable_indexing":
        config.robots_policy = WebsiteConfig.RobotsPolicy.NOINDEX_NOFOLLOW
        config.full_clean()
        config.save(update_fields=["robots_policy", "updated_at"])
    elif action == "mark_tenant_active":
        tenant.status = Tenant.Status.ACTIVE
        tenant.save(update_fields=["status", "updated_at"])

    result = website_launch_center_payload(tenant)
    result["last_action"] = {"action": action, "actor": getattr(actor, "email", "") if actor else "", "forced": force, "at": timezone.now()}
    return result

def website_health_without_handoff(tenant: Tenant) -> dict[str, Any]:
    """Internal helper used to avoid handoff-summary recursion."""
    return _website_health_base(tenant)


def _website_health_base(tenant: Tenant) -> dict[str, Any]:
    config = ensure_website_config(tenant)
    theme, _ = TenantTheme.objects.get_or_create(tenant=tenant)
    required_pages = {"about"}
    present_page_slugs = set(PublicPage.objects.for_tenant(tenant).values_list("slug", flat=True))
    missing_pages = sorted(required_pages - present_page_slugs)
    links = broken_link_report(tenant)
    publish_ready = website_publish_readiness(tenant)
    accessibility = website_accessibility_audit(tenant)
    localization = website_localization_summary(tenant)
    checks = {
        "missing_logo": theme.logo_file_id is None,
        "missing_contact": not bool(tenant.primary_email or tenant.primary_phone or ContactDirectoryEntry.objects.for_tenant(tenant).exists()),
        "missing_required_pages": missing_pages,
        "missing_homepage_sections": HomepageSection.objects.for_tenant(tenant).filter(is_active=True).count() == 0,
        "missing_footer_links": FooterLink.objects.for_tenant(tenant).filter(is_active=True).count() == 0,
        "missing_quick_links": PublicQuickLink.objects.for_tenant(tenant).filter(is_active=True).count() == 0,
        "expired_notices": Notice.objects.for_tenant(tenant).filter(expires_at__lt=timezone.now()).count(),
        "missing_website_config": config is None,
        "public_documents": FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).count(),
        "broken_link_critical_count": links["critical_count"],
        "broken_link_warning_count": links["warning_count"],
        "publish_readiness_status": publish_ready["status"],
        "publish_readiness_score": publish_ready["score"],
        "accessibility_status": accessibility["status"],
        "accessibility_score": accessibility["score"],
        "localization_lowest_coverage_percent": localization["summary"]["lowest_coverage_percent"],
    }
    critical = []
    if checks["missing_contact"]:
        critical.append("Institution contact details are missing.")
    if checks["missing_homepage_sections"]:
        critical.append("No active homepage sections are configured.")
    if checks["missing_required_pages"]:
        critical.append("Required public pages are missing: " + ", ".join(missing_pages))
    if links["critical_count"]:
        critical.append(f"{links['critical_count']} critical public link issue(s) found.")
    return {
        "tenant": tenant.slug,
        "status": "critical" if critical else "ok",
        "critical_messages": critical,
        "checks": checks,
        "publish_readiness": {
            "status": publish_ready["status"],
            "score": publish_ready["score"],
            "summary": publish_ready["summary"],
        },
        "accessibility": {
            "status": accessibility["status"],
            "score": accessibility["score"],
            "summary": accessibility["summary"],
        },
        "localization": {
            "default_language": localization["default_language"],
            "summary": localization["summary"],
        },
        "checked_at": timezone.now(),
    }


def website_health(tenant: Tenant) -> dict[str, Any]:
    payload = _website_health_base(tenant)
    onboarding = website_onboarding_checklist(tenant)
    payload["onboarding"] = {"status": onboarding["status"], "score": onboarding["score"], "summary": onboarding["summary"]}
    return payload
