"""Complete editable sample website blueprints for HEI institution types.

L6 Part 2 deliberately keeps this file data-only.  It defines what a realistic
sample public website should contain; later phases can generate ordinary tenant
content from these blueprints.  Nothing in this module writes to the database,
seeds data from a GET endpoint, or introduces ERP/admission-workflow records.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


WEBSITE_BUILDER_SAMPLE_SCOPE = (
    "homepage_sections",
    "navigation",
    "quick_links",
    "footer_links",
    "pages",
    "notices",
    "document_placeholders",
    "gallery_albums",
    "contact_directory",
    "disclosure_examples",
    "admissions_information",
)

CORE_PUBLIC_ROUTE_KEYS = (
    "home",
    "pages",
    "notices",
    "documents",
    "gallery",
    "admissions",
    "contact",
    "disclosures",
    "search",
    "sitemap_xml",
    "robots_txt",
)

DEMO_KNOWN_PAGE_TYPE_KEYS = (
    "about_institution",
    "academic_calendar_page",
    "admission_page",
    "central_facility_page",
    "committee_page",
    "department_page",
    "download_page",
    "event_page",
    "generic_page",
    "iqac_page",
    "library_page",
    "mou_collaboration_page",
    "naac_page",
    "notice_board_page",
    "organogram_page",
    "policy_page",
    "program_page",
    "research_page",
    "rti_page",
    "student_service_page",
    "tender_page",
)

# Phrases that should never appear in sample website blueprints while the
# product remains a website builder and not a full ERP/admission workflow.
OUT_OF_SCOPE_SAMPLE_TERMS = (
    "applicant account",
    "applicant login",
    "application workflow",
    "online application form",
    "merit list engine",
    "document verification workflow",
    "online fee payment",
    "counselling workflow",
    "student erp",
    "faculty erp",
    "learning management system",
    "hostel management",
    "library management",
    "exam management",
    "attendance management",
    "inventory management",
)


@dataclass(frozen=True)
class DemoHomepageSection:
    key: str
    title: str
    section_type: str
    source_type: str
    summary: str
    content: dict[str, Any]
    sequence: int


@dataclass(frozen=True)
class DemoNavigationItem:
    label: str
    url: str
    menu_area: str = "main"
    link_type: str = "internal"
    sequence: int = 0
    children: tuple["DemoNavigationItem", ...] = ()


@dataclass(frozen=True)
class DemoQuickLink:
    label: str
    url: str
    icon_key: str
    sequence: int


@dataclass(frozen=True)
class DemoQuickLinkGroup:
    name: str
    area: str
    sequence: int
    links: tuple[DemoQuickLink, ...]


@dataclass(frozen=True)
class DemoFooterColumn:
    title: str
    sequence: int
    links: tuple[DemoNavigationItem, ...]


@dataclass(frozen=True)
class DemoPage:
    slug: str
    title: str
    page_type_key: str
    summary: str
    content_body: str
    structured_content: dict[str, Any]
    seo_title: str
    seo_description: str


@dataclass(frozen=True)
class DemoNotice:
    key: str
    title: str
    notice_type: str
    body: str
    is_urgent: bool = False
    show_in_ticker: bool = True


@dataclass(frozen=True)
class DemoDocumentPlaceholder:
    key: str
    title: str
    category_key: str
    category_name: str
    original_filename: str
    mime_type: str
    description: str
    public_route_hint: str


@dataclass(frozen=True)
class DemoGalleryImage:
    key: str
    caption: str
    original_filename: str
    alt_text: str


@dataclass(frozen=True)
class DemoGalleryAlbum:
    slug: str
    title: str
    description: str
    images: tuple[DemoGalleryImage, ...]


@dataclass(frozen=True)
class DemoContactEntry:
    name: str
    designation: str
    department_name: str
    email: str
    phone: str
    sequence: int


@dataclass(frozen=True)
class DemoDisclosureExample:
    code: str
    section: str
    title: str
    content_type: str
    sample_summary: str
    document_key: str | None = None
    external_links: tuple[dict[str, str], ...] = ()


@dataclass(frozen=True)
class DemoAdmissionsInformation:
    title: str
    overview: str
    admission_link: str
    important_dates: tuple[dict[str, str], ...]
    notice_keys: tuple[str, ...]
    document_keys: tuple[str, ...]
    contact_email: str
    contact_phone: str
    instructions: tuple[str, ...]


@dataclass(frozen=True)
class DemoWebsiteBlueprint:
    key: str
    institution_type: str
    label: str
    sample_institution_name: str
    sample_short_name: str
    city: str
    state: str
    theme_hint: str
    summary: str
    route_keys: tuple[str, ...]
    editable_scope: tuple[str, ...]
    homepage_sections: tuple[DemoHomepageSection, ...]
    navigation: tuple[DemoNavigationItem, ...]
    quick_link_groups: tuple[DemoQuickLinkGroup, ...]
    footer_columns: tuple[DemoFooterColumn, ...]
    pages: tuple[DemoPage, ...]
    notices: tuple[DemoNotice, ...]
    documents: tuple[DemoDocumentPlaceholder, ...]
    gallery_albums: tuple[DemoGalleryAlbum, ...]
    contact_directory: tuple[DemoContactEntry, ...]
    disclosures: tuple[DemoDisclosureExample, ...]
    admissions: DemoAdmissionsInformation
    editing_guidance: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def summary_payload(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "institution_type": self.institution_type,
            "label": self.label,
            "sample_institution_name": self.sample_institution_name,
            "sample_short_name": self.sample_short_name,
            "theme_hint": self.theme_hint,
            "summary": self.summary,
            "route_keys": list(self.route_keys),
            "editable_scope": list(self.editable_scope),
            "counts": {
                "homepage_sections": len(self.homepage_sections),
                "navigation_items": _navigation_count(self.navigation),
                "quick_links": sum(len(group.links) for group in self.quick_link_groups),
                "footer_columns": len(self.footer_columns),
                "footer_links": sum(len(column.links) for column in self.footer_columns),
                "pages": len(self.pages),
                "notices": len(self.notices),
                "documents": len(self.documents),
                "gallery_albums": len(self.gallery_albums),
                "gallery_images": sum(len(album.images) for album in self.gallery_albums),
                "contact_entries": len(self.contact_directory),
                "disclosure_examples": len(self.disclosures),
                "admissions_dates": len(self.admissions.important_dates),
            },
        }


def _navigation_count(items: tuple[DemoNavigationItem, ...]) -> int:
    return sum(1 + _navigation_count(item.children) for item in items)


def _section(key: str, title: str, section_type: str, source_type: str, summary: str, sequence: int, **content: Any) -> DemoHomepageSection:
    return DemoHomepageSection(
        key=key,
        title=title,
        section_type=section_type,
        source_type=source_type,
        summary=summary,
        content=content,
        sequence=sequence,
    )


def _nav(label: str, url: str, sequence: int, *, children: tuple[DemoNavigationItem, ...] = ()) -> DemoNavigationItem:
    return DemoNavigationItem(label=label, url=url, sequence=sequence, children=children)


def _footer_link(label: str, url: str, sequence: int) -> DemoNavigationItem:
    return DemoNavigationItem(label=label, url=url, sequence=sequence)


def _page(slug: str, title: str, page_type_key: str, summary: str, body: str, **structured: Any) -> DemoPage:
    normalized_structured = _schema_structured_content(page_type_key, title, summary, body, structured)
    return DemoPage(
        slug=slug,
        title=title,
        page_type_key=page_type_key,
        summary=summary,
        content_body=body.strip(),
        structured_content=normalized_structured,
        seo_title=title,
        seo_description=summary,
    )


def _schema_structured_content(page_type_key: str, title: str, summary: str, body: str, structured: dict[str, Any]) -> dict[str, Any]:
    """Add editor-schema-compatible sample fields for generated pages.

    The sample website pages should not merely exist as rich text.  They should
    open cleanly inside the page builder with the currently registered page-type
    schema.  This helper keeps the blueprint data independent from Django while
    filling the minimum useful fields for each public website page type.
    """

    data: dict[str, Any] = {**structured}
    overview = str(body or summary or title).strip()

    def default(key: str, value: Any) -> None:
        if key not in data or data[key] in (None, "", [], {}):
            data[key] = value

    default("body", overview)
    default("overview", overview)

    if page_type_key == "about_institution":
        default("established_year", "2018")
        default("vision", "To become a trusted public-facing academic institution with transparent information, inclusive access and continuous quality improvement.")
        default("mission", "To publish accurate academic, administrative, admission and disclosure information for students, parents, faculty, regulators and the wider public.")
        default("recognition", "Replace this sample recognition text with approved statutory recognition, affiliation or establishment details.")
    elif page_type_key == "organogram_page":
        default("chart", [
            {"office": "Head of Institution", "role": "Academic and administrative leadership"},
            {"office": "Registrar / Administration", "role": "Public administration and records"},
            {"office": "Academic Office", "role": "Academic calendar, programmes and departments"},
        ])
    elif page_type_key == "committee_page":
        default("members", [
            {"name": "Dr. Asha Verma", "role": "Convenor"},
            {"name": "Dr. Vivek Joshi", "role": "Member"},
            {"name": "Smt. Meera Khan", "role": "Member Secretary"},
        ])
        default("documents", ["Mandatory Committees and Cells", "Disclosure Index"])
    elif page_type_key == "department_page":
        default("department_code", "PUBLIC-DEPT-LIST")
        default("hod", "Replace with department head/coordinator details")
        default("programmes", data.get("departments") or data.get("groups") or ["Department profile"])
        default("faculty_members", ["Sample faculty/staff names should be replaced before launch."])
    elif page_type_key == "program_page":
        default("level", "UG")
        default("duration", "As notified in the approved programme regulations")
        default("intake", 60)
        default("eligibility", "Replace this sample eligibility note with approved programme-wise eligibility.")
        default("programme_outcomes", data.get("programmes") or data.get("groups") or ["Programme outcomes to be approved and published."])
    elif page_type_key == "academic_calendar_page":
        default("academic_year", "2026-27")
        default("important_dates", [
            {"label": "Academic session begins", "date": "2026-07-01"},
            {"label": "Mid-semester review", "date": "2026-09-15"},
            {"label": "Semester-end academic closure", "date": "2026-12-20"},
        ])
    elif page_type_key == "admission_page":
        default("session", "2026-27")
        default("admission_link", "https://admissions.example.edu/replace-with-approved-link")
        default("eligibility", "Eligibility information must be replaced with the institution-approved admission notice.")
        default("process", "This page provides public admission guidance only. Application processing happens through the approved external admission portal, if any.")
        default("important_dates", [
            {"label": "Admission notice publication", "date": "2026-06-20"},
            {"label": "Information window opens", "date": "2026-06-25"},
            {"label": "Last date shown on public website", "date": "2026-07-20"},
        ])
        default("links", [{"label": "Admission brochure", "url": "/documents"}])
        default("contact_person", "Admissions Information Cell")
        default("contact_email", "admissions@example.edu")
        default("contact_phone", "+91-755-4001003")
    elif page_type_key == "research_page":
        default("research_areas", data.get("research_blocks") or ["Research groups", "Funded projects", "Innovation activities"])
        default("projects", ["Sample sponsored project entry", "Sample consultancy/project collaboration entry"])
        default("publications", ["Sample publications summary to be replaced with verified data."])
        default("patents", ["Sample IPR/patent summary to be replaced where applicable."])
    elif page_type_key == "mou_collaboration_page":
        default("mous", data.get("collaborations") or ["Sample academic collaboration", "Sample industry collaboration"])
    elif page_type_key == "central_facility_page":
        default("facilities", data.get("facilities") or ["Laboratory", "Library", "ICT facility", "Seminar hall"])
        default("contact_person", "Facility coordinator")
    elif page_type_key == "iqac_page":
        default("members", ["IQAC Coordinator", "Faculty representative", "Administrative representative"])
        default("documents", data.get("documents") or ["AQAR", "SSR", "Quality initiatives"])
    elif page_type_key == "student_service_page":
        default("services", data.get("services") or data.get("activities") or ["Student support contact", "Scholarship information", "Anti-ragging contact"])
    elif page_type_key == "library_page":
        default("office_hours", "10:00 AM to 5:00 PM on working days")
        default("resources", data.get("resources") or ["Reading room", "Digital resources", "Reference section"])
    elif page_type_key == "download_page":
        default("documents", data.get("categories") or ["Prospectus", "Academic calendar", "Fee structure", "Disclosure documents"])
    elif page_type_key == "rti_page":
        default("pio_details", [
            {"name": "Shri Rajeev Sharma", "designation": "Public Information Officer", "email": "pio@example.edu"},
            {"name": "Dr. Asha Verma", "designation": "First Appellate Authority", "email": "registrar@example.edu"},
        ])
        default("application_process", "Replace this sample RTI guidance with institution-approved public information instructions.")
    elif page_type_key == "policy_page":
        default("body", overview)
    elif page_type_key == "tender_page":
        default("documents", ["Sample tender/procurement notice placeholder", "Sample corrigendum placeholder"])
    elif page_type_key == "notice_board_page":
        default("categories", ["Announcements", "Admissions", "Circulars", "Public documents", "Research and activities"])
    elif page_type_key == "event_page":
        default("event_date", "2026-08-15")
        default("venue", "Main Seminar Hall")
        default("gallery_items", data.get("activities") or ["Orientation programme", "Seminar session", "Outreach activity"])
    elif page_type_key == "naac_page":
        default("grade", "Sample / Not for official use")
        default("documents", ["Sample SSR/AQAR document placeholder", "Sample accreditation certificate placeholder"])
    elif page_type_key == "nirf_page":
        default("documents", ["Sample NIRF data placeholder", "Sample annual ranking information placeholder"])
    elif page_type_key == "generic_page":
        default("body", overview)

    return data


def _notice(key: str, title: str, notice_type: str, body: str, *, urgent: bool = False) -> DemoNotice:
    return DemoNotice(key=key, title=title, notice_type=notice_type, body=body.strip(), is_urgent=urgent)


def _document(key: str, title: str, category_key: str, category_name: str, filename: str, description: str) -> DemoDocumentPlaceholder:
    return DemoDocumentPlaceholder(
        key=key,
        title=title,
        category_key=category_key,
        category_name=category_name,
        original_filename=filename,
        mime_type="application/pdf",
        description=description,
        public_route_hint="/{tenantSlug}/documents",
    )


def _gallery_album(slug: str, title: str, description: str, captions: tuple[str, ...]) -> DemoGalleryAlbum:
    return DemoGalleryAlbum(
        slug=slug,
        title=title,
        description=description,
        images=tuple(
            DemoGalleryImage(
                key=f"{slug}-{index}",
                caption=caption,
                original_filename=f"{slug}-{index}.jpg",
                alt_text=caption,
            )
            for index, caption in enumerate(captions, start=1)
        ),
    )


def _contacts(short: str, institution_word: str = "University") -> tuple[DemoContactEntry, ...]:
    prefix = short.lower().replace(" ", "")
    head_label = "Director" if institution_word == "Research Institute" else "Principal" if institution_word == "College" else "Vice-Chancellor"
    return (
        DemoContactEntry(
            name="Prof. Kavita Rao",
            designation=head_label,
            department_name="Office of the Head of Institution",
            email=f"head@{prefix}.example.edu",
            phone="+91-755-4001000",
            sequence=5,
        ),
        DemoContactEntry(
            name="Dr. Asha Verma",
            designation="Registrar",
            department_name="Registrar Office",
            email=f"registrar@{prefix}.example.edu",
            phone="+91-755-4001001",
            sequence=10,
        ),
        DemoContactEntry(
            name="Shri Rajeev Sharma",
            designation="Public Information Officer",
            department_name="Public Information Office",
            email=f"pio@{prefix}.example.edu",
            phone="+91-755-4001002",
            sequence=20,
        ),
        DemoContactEntry(
            name="Smt. Meera Khan",
            designation="Admissions Information Coordinator",
            department_name="Admissions Information Cell",
            email=f"admissions@{prefix}.example.edu",
            phone="+91-755-4001003",
            sequence=30,
        ),
        DemoContactEntry(
            name="Dr. Vivek Joshi",
            designation="IQAC Coordinator" if institution_word != "College" else "IQAC Convenor",
            department_name="Internal Quality Assurance Cell",
            email=f"iqac@{prefix}.example.edu",
            phone="+91-755-4001004",
            sequence=40,
        ),
        DemoContactEntry(
            name="Dr. Nandini Sen",
            designation="Dean, Academics" if institution_word != "College" else "Academic Coordinator",
            department_name="Academic Office",
            email=f"academics@{prefix}.example.edu",
            phone="+91-755-4001005",
            sequence=50,
        ),
        DemoContactEntry(
            name="Dr. Imran Qureshi",
            designation="Dean, Research and Innovation" if institution_word != "College" else "Research Cell Coordinator",
            department_name="Research and Innovation Cell",
            email=f"research@{prefix}.example.edu",
            phone="+91-755-4001006",
            sequence=60,
        ),
        DemoContactEntry(
            name="Smt. Leela Iyer",
            designation="Website Nodal Officer",
            department_name="Public Website Cell",
            email=f"webmaster@{prefix}.example.edu",
            phone="+91-755-4001007",
            sequence=70,
        ),
    )


def _base_pages(institution_name: str, head_title: str, *, research: bool, college: bool) -> tuple[DemoPage, ...]:
    institution_kind = "college" if college else "research institute" if head_title == "Director" else "university"
    authority_label = "Principal" if college else head_title
    pages = [
        _page(
            "about",
            f"About {institution_name}",
            "about_institution",
            f"Profile, history and public identity of {institution_name}.",
            f"{institution_name} is a realistic fictional sample {institution_kind} website. Replace this overview with approved establishment details, recognition information, campus profile, jurisdiction, public objectives and institutional highlights before launch.",
            highlights=["Establishment profile", "Recognition and approval notes", "Campus overview", "Public objectives", "Institution identity"],
        ),
        _page(
            "vision-mission",
            "Vision, Mission and Core Values",
            "generic_page",
            "Editable vision, mission, objectives and core values page.",
            "Publish the institution vision, mission, objectives, graduate attributes, value statements and public commitments in a clear format. The sample text is intentionally generic and should be replaced with the institution-approved statement.",
            values=["Academic excellence", "Equity and inclusion", "Research orientation", "Community engagement", "Ethical public service"],
        ),
        _page(
            "administration",
            "Administration and Authorities",
            "organogram_page",
            f"Public information about the {head_title}, statutory authorities and administrative offices.",
            f"This page can hold the {authority_label} profile, registrar details, governing bodies, finance office, academic office, public information office and other administration contacts.",
            offices=["Office of the Head of Institution", "Registrar Office", "Finance Office", "Academic Office", "Public Information Office", "IQAC"],
        ),
        _page(
            "governance",
            "Governance Bodies and Committees",
            "committee_page",
            "Public list of statutory bodies, committees and cells.",
            "Use this page for public information about governing body, executive council, academic council, board of studies, IQAC, anti-ragging committee, internal complaints committee, grievance redressal contact and other statutory committees. This is public information only, not a committee workflow system.",
            committees=["Governing Body", "Academic Council", "IQAC", "Anti-Ragging Committee", "Internal Complaints Committee", "Grievance Redressal Contact"],
        ),
        _page(
            "academics",
            "Academics",
            "program_page",
            "Schools, departments, programmes, academic calendar and curriculum links.",
            "Add public academic information such as faculties, departments, programmes, academic calendar, syllabus links, credit structure, curriculum documents and academic ordinances. Detailed student operations stay outside this website-builder phase.",
            groups=["Schools and departments", "Programmes", "Academic calendar", "Syllabus links", "Academic ordinances"],
        ),
        _page(
            "departments",
            "Departments and Centres",
            "department_page",
            "Editable department and centre listing for the public website.",
            "Create cards or sections for departments, schools, centres and cells. Each entry can link to a dedicated public page when required.",
            departments=["Engineering and Technology", "Basic Sciences", "Humanities and Social Sciences", "Management Studies", "Computer Applications"],
        ),
        _page(
            "programmes",
            "Programmes and Courses",
            "program_page",
            "Programme catalogue with eligibility notes and public curriculum links.",
            "Use this page to publish programme names, levels, intake summary, eligibility notes, curriculum documents and departmental links. Keep admissions processing outside this public website-builder feature.",
            programmes=["Undergraduate programmes", "Postgraduate programmes", "Doctoral programmes", "Certificate and diploma programmes", "Continuing education programmes"],
        ),
        _page(
            "academic-calendar",
            "Academic Calendar and Syllabus",
            "academic_calendar_page",
            "Academic calendar, syllabus and curriculum public information.",
            "Publish academic calendar documents, syllabus links, curriculum frameworks, semester timelines and academic notices. Replace sample documents before launch.",
            resources=["Academic calendar", "Syllabus", "Curriculum framework", "Ordinances", "Academic notices"],
        ),
        _page(
            "admissions",
            "Admissions Information",
            "admission_page",
            "Public admission links, dates, instructions, notices and brochure links only.",
            "This page is informational. It should publish admission notices, external admission link, important dates, eligibility notes, prospectus and contact details. It does not create admission-user accounts or admission workflow.",
            scope="informational_only",
        ),
        _page(
            "student-support",
            "Student Support and Public Services",
            "student_service_page",
            "Public help information, scholarships, anti-ragging contacts and support links.",
            "Publish support contacts, scholarship information, anti-ragging contact, equal opportunity cell information, accessibility support and public help links. Do not add ERP-style student login workflow here.",
            services=["Scholarship information", "Anti-ragging contact", "Equal opportunity cell", "Accessibility support", "Student support contacts"],
        ),
        _page(
            "iqac",
            "IQAC and Quality Assurance",
            "iqac_page",
            "Quality assurance, accreditation and public quality documents.",
            "Use this page to publish IQAC composition, quality initiatives, SSR/AQAR links where applicable, minutes, best practices, institutional distinctiveness and accreditation-related public documents.",
            documents=["AQAR", "SSR", "Quality initiatives", "Best practices", "Accreditation certificates"],
        ),
        _page(
            "facilities",
            "Campus Facilities",
            "central_facility_page",
            "Public overview of campus facilities.",
            "Add public descriptions of classrooms, laboratories, seminar halls, sports facilities, accessibility support, ICT facilities, green campus initiatives and public amenities.",
            facilities=["Classrooms", "Laboratories", "Seminar hall", "Sports", "Accessibility support", "ICT facilities", "Green campus"],
        ),
        _page(
            "library",
            "Library and Learning Resources",
            "library_page",
            "Public information about library resources and reading facilities.",
            "Publish library timings, reading room information, digital resources, membership rules and contact information. This is public information only and does not include library transaction management.",
            resources=["Reading room", "Digital resources", "Reference section", "Library rules", "Contact"],
        ),
        _page(
            "downloads",
            "Downloads and Public Forms",
            "download_page",
            "Public downloadable documents, forms and formats.",
            "Organise public downloads such as prospectus, academic calendar, fee structure, certificates, public forms, report templates and disclosure documents.",
            categories=["Admissions", "Academics", "Disclosures", "Reports", "Forms"],
        ),
        _page(
            "public-information-rti",
            "RTI and Public Information",
            "rti_page",
            "Public information officer details, RTI guidance and disclosure access points.",
            "Publish Public Information Officer details, first appellate authority, RTI application guidance, public disclosure references and correction contact. Replace sample names and links with approved information before launch.",
            pio_details=[
                {"name": "Shri Rajeev Sharma", "designation": "Public Information Officer", "email": "pio@example.edu"},
                {"name": "Dr. Asha Verma", "designation": "First Appellate Authority", "email": "registrar@example.edu"},
            ],
        ),
        _page(
            "policies",
            "Policies, Rules and Ordinances",
            "policy_page",
            "Public policies, rules, ordinances and institutional regulations.",
            "Use this page to publish public policy summaries and links to approved documents such as IT policy, anti-ragging policy, equal opportunity policy, student code, academic ordinances and public service rules.",
            policies=["IT policy", "Anti-ragging policy", "Equal opportunity policy", "Student code", "Academic ordinances"],
        ),
        _page(
            "notices-circulars",
            "Notices, Circulars and Events Board",
            "notice_board_page",
            "Central public board for announcements, admission notices, circulars, events and updates.",
            "This page explains how public notices are organised on the website. It links visitors to latest announcements, admission notices, circulars, research activities and public document updates.",
            categories=["Announcements", "Admissions", "Circulars", "Events", "Research and activities", "Public documents"],
        ),
        _page(
            "tenders-recruitment",
            "Tenders, Recruitment and Public Opportunities",
            "tender_page",
            "Public tender, quotation, recruitment and opportunity notices.",
            "Publish public procurement notices, recruitment notices, corrigenda, interview schedules and opportunity announcements as information pages/documents only. This is not an HR or procurement workflow module.",
            documents=["Tender notice placeholder", "Recruitment notice placeholder", "Corrigendum placeholder"],
        ),
        _page(
            "naac-nirf-aqar",
            "NAAC, NIRF, AQAR and Public Quality Data",
            "naac_page",
            "Public quality-assurance, accreditation and ranking information.",
            "Publish NAAC, NIRF, AQAR, SSR, accreditation certificates and institutional quality data where applicable. Replace sample placeholders with verified documents before launch.",
            documents=["AQAR placeholder", "SSR placeholder", "NIRF data placeholder", "Accreditation certificate placeholder"],
        ),
    ]
    if research:
        pages.extend([
            _page(
                "research",
                "Research and Innovation",
                "research_page",
                "Research profile, collaborations and innovation highlights.",
                "Publish public research profile, funded projects, publications highlights, patents, research groups, MoUs, innovation activities, incubation support and research facilities.",
                research_blocks=["Research groups", "Funded projects", "Publications", "Patents", "MoUs", "Innovation", "Facilities"],
            ),
            _page(
                "central-facilities",
                "Central Facilities and Laboratories",
                "central_facility_page",
                "Public list of central laboratories, shared facilities and equipment access information.",
                "Show public information about central instrumentation, computational facilities, workshop facilities, testing facilities, safety instructions and contact points. This remains a website information page.",
                facilities=["Central instrumentation", "Computing facility", "Innovation lab", "Workshop", "Safety cell"],
            ),
            _page(
                "innovation-incubation",
                "Innovation, Incubation and Start-up Support",
                "event_page",
                "Public information about innovation programmes, incubation and entrepreneurship support.",
                "Publish entrepreneurship cell information, incubation facility summary, innovation challenges, mentoring contacts and public event links.",
                blocks=["Incubation", "Entrepreneurship cell", "Innovation challenges", "Mentoring", "Events"],
            ),
        ])
    else:
        pages.append(
            _page(
                "activities",
                "Student Activities, NCC/NSS and Outreach",
                "event_page",
                "Public information about cultural, outreach and student-development activities.",
                "Publish student clubs, NSS, NCC, sports, cultural events, seminars and community outreach information. This page is informational and not a student activity workflow.",
                activities=["NSS", "NCC", "Sports", "Cultural activities", "Community outreach"],
            )
        )
    if not college:
        pages.append(
            _page(
                "international-collaboration",
                "MoUs and Collaborations",
                "mou_collaboration_page",
                "Public information about academic collaborations, MoUs and institutional partnerships.",
                "Publish active MoUs, academic collaborations, exchange information, research partnerships and outreach programmes. Replace sample items with approved institutional data.",
                collaborations=["Academic MoUs", "Research partnerships", "Exchange links", "Industry collaboration", "Community partnerships"],
            )
        )
    return tuple(pages)


def _base_documents(prefix: str, *, college: bool) -> tuple[DemoDocumentPlaceholder, ...]:
    fee_label = "Admission and Fee Information" if college else "Prospectus and Fee Information"
    return (
        _document("prospectus", fee_label, "admissions", "Admissions", f"{prefix}-prospectus.pdf", "Public prospectus/brochure placeholder."),
        _document("admission-schedule", "Admission Schedule and Helpdesk", "admissions", "Admissions", f"{prefix}-admission-schedule.pdf", "Public admission schedule and helpdesk placeholder."),
        _document("academic-calendar", "Academic Calendar", "academics", "Academics", f"{prefix}-academic-calendar.pdf", "Academic calendar placeholder."),
        _document("syllabus-index", "Syllabus and Curriculum Index", "academics", "Academics", f"{prefix}-syllabus-index.pdf", "Syllabus and curriculum index placeholder."),
        _document("fee-structure", "Fee Structure", "admissions", "Admissions", f"{prefix}-fee-structure.pdf", "Public fee structure information placeholder."),
        _document("annual-report", "Annual Report", "reports", "Reports", f"{prefix}-annual-report.pdf", "Annual report and institutional highlights placeholder."),
        _document("iqac-aqar", "IQAC AQAR / Quality Report", "quality", "Quality Assurance", f"{prefix}-iqac-aqar.pdf", "IQAC quality report placeholder."),
        _document("mandatory-committee-list", "Mandatory Committees and Cells", "disclosures", "Disclosures", f"{prefix}-mandatory-committees.pdf", "Statutory committee/cell public information placeholder."),
        _document("recognition-approval", "Recognition and Approval Documents", "disclosures", "Disclosures", f"{prefix}-recognition-approval.pdf", "Recognition/approval document placeholder."),
        _document("disclosure-index", "Mandatory Disclosure Index", "disclosures", "Disclosures", f"{prefix}-disclosure-index.pdf", "Disclosure index placeholder for statutory public information."),
        _document("research-profile", "Research and Innovation Profile", "research", "Research", f"{prefix}-research-profile.pdf", "Research profile placeholder for research-oriented institutions."),
        _document("student-support", "Student Support and Scholarship Information", "student-support", "Student Support", f"{prefix}-student-support.pdf", "Student support and scholarship public information placeholder."),
        _document("rti-handbook", "RTI Handbook and Public Information Guide", "disclosures", "Disclosures", f"{prefix}-rti-handbook.pdf", "RTI/public information guide placeholder."),
        _document("anti-ragging-policy", "Anti-Ragging and Student Safety Policy", "student-support", "Student Support", f"{prefix}-anti-ragging-policy.pdf", "Anti-ragging/student safety public information placeholder."),
        _document("equal-opportunity-policy", "Equal Opportunity and Accessibility Policy", "student-support", "Student Support", f"{prefix}-equal-opportunity-policy.pdf", "Equal opportunity/accessibility policy placeholder."),
        _document("naac-ssr", "NAAC SSR/AQAR Public Data", "quality", "Quality Assurance", f"{prefix}-naac-ssr.pdf", "NAAC/quality public data placeholder."),
        _document("nirf-data", "NIRF / Ranking Data", "quality", "Quality Assurance", f"{prefix}-nirf-data.pdf", "NIRF/ranking data placeholder where applicable."),
        _document("library-rules", "Library Rules and Learning Resource Guide", "student-support", "Student Support", f"{prefix}-library-rules.pdf", "Library public rules and learning resources placeholder."),
        _document("mou-list", "MoUs and Collaborations List", "research", "Research", f"{prefix}-mou-list.pdf", "MoU/collaboration public information placeholder."),
        _document("tender-notice", "Tender / Quotation Notice Placeholder", "public-opportunities", "Public Opportunities", f"{prefix}-tender-notice.pdf", "Tender/procurement public notice placeholder."),
        _document("recruitment-notice", "Recruitment / Opportunity Notice Placeholder", "public-opportunities", "Public Opportunities", f"{prefix}-recruitment-notice.pdf", "Recruitment/opportunity public notice placeholder."),
    )


def _base_notices(institution_name: str, *, college: bool) -> tuple[DemoNotice, ...]:
    return (
        _notice("welcome", "Welcome to the new official website", "announcement", f"{institution_name} has launched this editable sample public website structure for review and customization.", urgent=True),
        _notice("admission-info", "Admission information notice", "admission", "Admission schedule, brochure link and helpdesk details are available on the Admissions Information page."),
        _notice("academic-calendar", "Academic calendar published", "notice", "The public academic calendar document placeholder is available under Documents."),
        _notice("quality-cell", "IQAC public information updated", "notice", "Quality assurance and accreditation-related public information can be reviewed from the IQAC page."),
        _notice("public-documents", "Public documents section available", "circular", "Important public documents, reports and disclosure references are organized in the Documents section."),
        _notice("research-seminar", "Research seminar and innovation lecture series", "announcement", "The Research and Innovation page includes a sample seminar listing and public collaboration highlights."),
        _notice("scholarship-helpdesk", "Scholarship and student support helpdesk", "notice", "Scholarship and student-support contact information is available on the Student Support page."),
        _notice("public-feedback", "Website feedback and correction window", "circular", "Visitors may use the public contact directory to report corrections to sample website information before final launch."),
        _notice("rti-info", "RTI and public information page available", "notice", "Public Information Officer details and RTI guidance are available on the RTI and Public Information page."),
        _notice("anti-ragging", "Anti-ragging and student safety information", "notice", "Anti-ragging, student safety and support contact information is published for public reference."),
        _notice("tender-recruitment", "Tender and recruitment information board", "circular", "Tender, quotation, recruitment and opportunity notices are grouped under the public opportunities section."),
        _notice("naac-nirf", "Quality data and accreditation documents", "announcement", "NAAC, NIRF, AQAR and public quality data placeholders are ready for institutional review."),
    )


def _base_disclosures(prefix: str) -> tuple[DemoDisclosureExample, ...]:
    return (
        DemoDisclosureExample(
            code="INSTITUTION-PROFILE",
            section="Institution Profile",
            title="Institution profile and recognition details",
            content_type="mixed",
            sample_summary="Editable public disclosure summary for establishment, recognition, approval and institutional profile.",
            document_key="disclosure-index",
        ),
        DemoDisclosureExample(
            code="PROGRAMMES-FEES",
            section="Academics and Fee Information",
            title="Programmes, eligibility and fee information",
            content_type="document",
            sample_summary="Public programme and fee information linked to the prospectus and fee structure placeholders.",
            document_key="fee-structure",
        ),
        DemoDisclosureExample(
            code="ANNUAL-REPORTS",
            section="Reports and Quality Assurance",
            title="Annual reports and quality assurance documents",
            content_type="document",
            sample_summary="Annual report and IQAC document placeholder for public review.",
            document_key="annual-report",
        ),
        DemoDisclosureExample(
            code="CONTACT-RTI",
            section="Public Information and Contact",
            title="Public information officer and contact details",
            content_type="contact",
            sample_summary="Registrar, Public Information Officer, admissions contact and IQAC contact shown in the public contact directory.",
        ),
        DemoDisclosureExample(
            code="ACADEMIC-CALENDAR",
            section="Academic Information",
            title="Academic calendar and syllabus index",
            content_type="document",
            sample_summary="Academic calendar and syllabus index placeholders for public access.",
            document_key="academic-calendar",
        ),
        DemoDisclosureExample(
            code="COMMITTEES-CELLS",
            section="Committees and Cells",
            title="Mandatory committees and cells",
            content_type="document",
            sample_summary="Public committee/cell list placeholder for anti-ragging, ICC, grievance contact and quality bodies.",
            document_key="mandatory-committee-list",
        ),
        DemoDisclosureExample(
            code="APPROVALS-RECOGNITIONS",
            section="Approvals and Recognitions",
            title="Approvals, recognitions and affiliation status",
            content_type="document",
            sample_summary="Recognition and approval documents placeholder.",
            document_key="recognition-approval",
        ),
        DemoDisclosureExample(
            code="RESEARCH-PROFILE",
            section="Research and Innovation",
            title="Research profile and public innovation summary",
            content_type="document",
            sample_summary="Research profile placeholder for projects, publications, patents, MoUs and facilities.",
            document_key="research-profile",
        ),
    )


def _admissions(prefix: str, institution_name: str, short: str) -> DemoAdmissionsInformation:
    mail_prefix = short.lower().replace(" ", "")
    return DemoAdmissionsInformation(
        title=f"Admissions Information — {institution_name}",
        overview="Public admissions information only: external admission link, dates, notices, brochure documents and contact details.",
        admission_link=f"https://admissions.example.edu/{prefix}",
        important_dates=(
            {"label": "Admission notice publication", "date": "2026-06-20"},
            {"label": "Online information window opens", "date": "2026-06-25"},
            {"label": "Last date shown on public portal", "date": "2026-07-20"},
            {"label": "Helpdesk support period", "date": "2026-06-25 to 2026-07-25"},
        ),
        notice_keys=("admission-info",),
        document_keys=("prospectus", "fee-structure"),
        contact_email=f"admissions@{mail_prefix}.example.edu",
        contact_phone="+91-755-4001003",
        instructions=(
            "Read the public admission notice and prospectus before proceeding to the external admission portal.",
            "Use the published contact email or phone number for information queries.",
            "Replace all sample dates, links and documents with the institution-approved information.",
        ),
    )


def _home_sections(institution_name: str, head_title: str, *, research: bool, college: bool) -> tuple[DemoHomepageSection, ...]:
    sections = [
        _section(
            "hero",
            institution_name,
            "hero",
            "manual",
            "Main public identity banner with primary calls to action.",
            10,
            heading=institution_name,
            subheading="Official public website sample — edit every section before launch.",
            actions=[{"label": "Admissions", "url": "/admissions"}, {"label": "Public Documents", "url": "/documents"}, {"label": "Departments", "url": "/pages/departments"}],
        ),
        _section("notice-ticker", "Latest Notices", "notice_ticker", "notices", "Urgent notices and public announcements.", 20, limit=8),
        _section("quick-links", "Quick Links", "quick_links", "manual", "Common public visitor shortcuts.", 30, layout="cards"),
        _section("head-message", f"Message from the {head_title}", "authority_message", "manual", "Editable leadership message block.", 40, designation=head_title),
        _section("statistics", "Institution at a Glance", "statistics", "manual", "Public counters for programmes, departments, documents and activities.", 50, counters=[{"label": "Programmes", "value": "64+" if research and not college else "45+" if not college else "18+"}, {"label": "Departments", "value": "24+" if not college else "10+"}, {"label": "Public Documents", "value": "120+"}, {"label": "Research / Activities", "value": "250+" if research else "40+"}]),
        _section("academic-overview", "Academics", "programs_grid", "manual", "Departments, schools and programmes overview.", 60, link="/pages/academics"),
        _section("admission-panel", "Admissions Information", "custom_html_limited", "manual", "Dates, brochure, external admission link and helpdesk information.", 62, link="/admissions"),
        _section("student-support", "Student Support", "custom_html_limited", "manual", "Scholarships, anti-ragging, accessibility and support contact shortcuts.", 64, link="/pages/student-support"),
        _section("documents", "Important Documents", "document_list", "documents", "Prospectus, calendar, fee structure, reports and disclosures.", 70, limit=6),
        _section("gallery-strip", "Campus Gallery", "gallery_strip", "gallery", "Campus, laboratory, events and outreach photographs.", 80, limit=9),
        _section("accreditation", "Accreditation and Disclosures", "accreditation_badges", "disclosures", "Compliance and quality assurance shortcuts.", 90, links=[{"label": "Disclosures", "url": "/disclosures"}, {"label": "IQAC", "url": "/pages/iqac"}, {"label": "Downloads", "url": "/pages/downloads"}]),
    ]
    if research:
        sections.insert(8, _section("research", "Research and Innovation", "custom_html_limited", "manual", "Research profile, funded projects, collaborations and central facilities.", 66, link="/pages/research"))
    return tuple(sections)


def _navigation(*, research: bool, college: bool) -> tuple[DemoNavigationItem, ...]:
    about_children = (
        _nav("About", "/pages/about", 10),
        _nav("Vision & Mission", "/pages/vision-mission", 20),
        _nav("Administration", "/pages/administration", 30),
        _nav("Governance", "/pages/governance", 35),
        _nav("IQAC", "/pages/iqac", 40),
        _nav("RTI", "/pages/public-information-rti", 50),
        _nav("Policies", "/pages/policies", 60),
    )
    academics_children = (
        _nav("Academics", "/pages/academics", 10),
        _nav("Departments", "/pages/departments", 20),
        _nav("Programmes", "/pages/programmes", 25),
        _nav("Academic Calendar", "/pages/academic-calendar", 30),
        _nav("Facilities", "/pages/facilities", 40),
        _nav("Library", "/pages/library", 45),
    ) + ((_nav("Research", "/pages/research", 50), _nav("Central Facilities", "/pages/central-facilities", 60), _nav("MoUs", "/pages/international-collaboration", 70)) if research else (_nav("Activities", "/pages/activities", 50),))
    return (
        _nav("Home", "/", 10),
        _nav("Institution", "/pages/about", 20, children=about_children),
        _nav("Academics", "/pages/academics", 30, children=academics_children),
        _nav("Admissions", "/admissions", 40),
        _nav("Notices", "/notices", 50),
        _nav("Documents", "/documents", 60),
        _nav("Downloads", "/pages/downloads", 65),
        _nav("Notices Board", "/pages/notices-circulars", 68),
        _nav("Gallery", "/gallery", 70),
        _nav("Disclosures", "/disclosures", 80),
        _nav("Contact", "/contact", 90),
        _nav("Search", "/search", 100),
    )


def _quick_links() -> tuple[DemoQuickLinkGroup, ...]:
    return (
        DemoQuickLinkGroup(
            name="Visitor Shortcuts",
            area="homepage",
            sequence=10,
            links=(
                DemoQuickLink("Admissions Information", "/admissions", "admissions", 10),
                DemoQuickLink("Latest Notices", "/notices", "notice", 20),
                DemoQuickLink("Documents", "/documents", "document", 30),
                DemoQuickLink("Mandatory Disclosures", "/disclosures", "disclosure", 40),
                DemoQuickLink("Contact Directory", "/contact", "contact", 50),
                DemoQuickLink("Search Website", "/search", "search", 60),
            ),
        ),
        DemoQuickLinkGroup(
            name="Academic Shortcuts",
            area="homepage",
            sequence=20,
            links=(
                DemoQuickLink("Departments", "/pages/departments", "department", 10),
                DemoQuickLink("Programmes", "/pages/programmes", "programme", 20),
                DemoQuickLink("Academic Calendar", "/pages/academic-calendar", "calendar", 30),
                DemoQuickLink("Student Support", "/pages/student-support", "support", 40),
                DemoQuickLink("IQAC", "/pages/iqac", "quality", 50),
                DemoQuickLink("Downloads", "/pages/downloads", "download", 60),
                DemoQuickLink("RTI / Public Info", "/pages/public-information-rti", "info", 70),
                DemoQuickLink("Policies", "/pages/policies", "policy", 80),
            ),
        ),
    )


def _footer() -> tuple[DemoFooterColumn, ...]:
    return (
        DemoFooterColumn(
            title="Institution",
            sequence=10,
            links=(
                _footer_link("About", "/pages/about", 10),
                _footer_link("Administration", "/pages/administration", 20),
                _footer_link("Governance", "/pages/governance", 30),
                _footer_link("Academics", "/pages/academics", 40),
                _footer_link("IQAC", "/pages/iqac", 50),
                _footer_link("RTI", "/pages/public-information-rti", 60),
                _footer_link("Policies", "/pages/policies", 70),
            ),
        ),
        DemoFooterColumn(
            title="Public Information",
            sequence=20,
            links=(
                _footer_link("Admissions", "/admissions", 10),
                _footer_link("Notices", "/notices", 20),
                _footer_link("Documents", "/documents", 30),
                _footer_link("Disclosures", "/disclosures", 40),
                _footer_link("Downloads", "/pages/downloads", 50),
                _footer_link("Tenders / Recruitment", "/pages/tenders-recruitment", 60),
                _footer_link("NAAC / NIRF", "/pages/naac-nirf-aqar", 70),
            ),
        ),
        DemoFooterColumn(
            title="Academics",
            sequence=30,
            links=(
                _footer_link("Departments", "/pages/departments", 10),
                _footer_link("Programmes", "/pages/programmes", 20),
                _footer_link("Academic Calendar", "/pages/academic-calendar", 30),
                _footer_link("Student Support", "/pages/student-support", 40),
                _footer_link("Library", "/pages/library", 50),
            ),
        ),
        DemoFooterColumn(
            title="Utilities",
            sequence=40,
            links=(
                _footer_link("Gallery", "/gallery", 10),
                _footer_link("Contact", "/contact", 20),
                _footer_link("Search", "/search", 30),
                _footer_link("Sitemap", "/sitemap.xml", 40),
            ),
        ),
    )


def _gallery(college: bool) -> tuple[DemoGalleryAlbum, ...]:
    return (
        _gallery_album(
            "campus-life",
            "Campus Life" if not college else "College Campus Life",
            "Sample photographs for campus buildings, classrooms, laboratories and public spaces.",
            ("Main academic block", "Library reading area", "Laboratory learning session", "Green campus initiative"),
        ),
        _gallery_album(
            "events-and-activities",
            "Events and Activities",
            "Sample academic, cultural and public outreach activity gallery.",
            ("Orientation programme", "Workshop session", "Seminar lecture", "Community outreach activity"),
        ),
        _gallery_album(
            "research-and-facilities",
            "Research, Facilities and Outreach",
            "Sample photographs for research facilities, central laboratories, innovation activities and extension work.",
            ("Central facility demonstration", "Innovation showcase", "Faculty research interaction", "Public extension activity"),
        ),
    )


def _build_blueprint(
    *,
    key: str,
    institution_type: str,
    label: str,
    sample_institution_name: str,
    sample_short_name: str,
    city: str,
    state: str,
    theme_hint: str,
    summary: str,
    head_title: str,
    research: bool = False,
    college: bool = False,
) -> DemoWebsiteBlueprint:
    prefix = key.replace("_complete_demo", "")
    return DemoWebsiteBlueprint(
        key=key,
        institution_type=institution_type,
        label=label,
        sample_institution_name=sample_institution_name,
        sample_short_name=sample_short_name,
        city=city,
        state=state,
        theme_hint=theme_hint,
        summary=summary,
        route_keys=CORE_PUBLIC_ROUTE_KEYS,
        editable_scope=WEBSITE_BUILDER_SAMPLE_SCOPE,
        homepage_sections=_home_sections(sample_institution_name, head_title, research=research, college=college),
        navigation=_navigation(research=research, college=college),
        quick_link_groups=_quick_links(),
        footer_columns=_footer(),
        pages=_base_pages(sample_institution_name, head_title, research=research, college=college),
        notices=_base_notices(sample_institution_name, college=college),
        documents=_base_documents(prefix, college=college),
        gallery_albums=_gallery(college=college),
        contact_directory=_contacts(sample_short_name, "College" if college else "University"),
        disclosures=_base_disclosures(prefix),
        admissions=_admissions(prefix, sample_institution_name, sample_short_name),
        editing_guidance=(
            "Review the complete sample as a public visitor first.",
            "Edit institution name, address, documents, notices and contact details before sharing the link.",
            "Use the sample as ordinary website content; delete sections not relevant to the institution.",
            "Keep admissions informational unless a future admission-management module is explicitly enabled.",
        ),
    )


DEMO_WEBSITE_BLUEPRINTS: dict[str, DemoWebsiteBlueprint] = {
    "research_institute_complete_demo": _build_blueprint(
        key="research_institute_complete_demo",
        institution_type="research_institute",
        label="Research institute complete sample website",
        sample_institution_name="Indian Institute of Advanced Technology Demo",
        sample_short_name="IIAT Demo",
        city="New Delhi",
        state="Delhi",
        theme_hint="research_university",
        summary="A research-institute sample inspired by public HEI information architecture: academic units, research groups, admissions information, announcements, facilities, documents, gallery, contacts and disclosures.",
        head_title="Director",
        research=True,
    ),
    "central_university_complete_demo": _build_blueprint(
        key="central_university_complete_demo",
        institution_type="central_university",
        label="Central university complete sample website",
        sample_institution_name="National Central University Demo",
        sample_short_name="NCU Demo",
        city="New Delhi",
        state="Delhi",
        theme_hint="university_classic",
        summary="A central-university sample with statutory information, schools, departments, academic programmes, research, admissions information, public documents, gallery and disclosures.",
        head_title="Vice-Chancellor",
        research=True,
    ),
    "state_university_complete_demo": _build_blueprint(
        key="state_university_complete_demo",
        institution_type="state_university",
        label="State university complete sample website",
        sample_institution_name="Bundelkhand State University Demo",
        sample_short_name="BSU Demo",
        city="Chhatarpur",
        state="Madhya Pradesh",
        theme_hint="university_classic",
        summary="A comprehensive public state university sample with statutory pages, academics, admissions information, documents, gallery, contacts and disclosures.",
        head_title="Vice-Chancellor",
        research=True,
    ),
    "affiliating_university_complete_demo": _build_blueprint(
        key="affiliating_university_complete_demo",
        institution_type="affiliating_university",
        label="Affiliating university complete sample website",
        sample_institution_name="Kanthika Affiliating University Demo",
        sample_short_name="KAU Demo",
        city="Kanpur",
        state="Uttar Pradesh",
        theme_hint="university_classic",
        summary="An affiliating-university sample with public college-information links, academic circulars, programmes, admissions information, notices, disclosures and downloadable documents.",
        head_title="Vice-Chancellor",
        research=True,
    ),
    "non_affiliating_university_complete_demo": _build_blueprint(
        key="non_affiliating_university_complete_demo",
        institution_type="non_affiliating_university",
        label="Non-affiliating university complete sample website",
        sample_institution_name="Aarohan Campus University Demo",
        sample_short_name="ACU Demo",
        city="Indore",
        state="Madhya Pradesh",
        theme_hint="university_classic",
        summary="A campus-based non-affiliating university sample focused on programmes, admissions information, research, facilities, gallery, quality documents and contacts.",
        head_title="Vice-Chancellor",
        research=True,
    ),
    "deemed_university_complete_demo": _build_blueprint(
        key="deemed_university_complete_demo",
        institution_type="deemed_university",
        label="Deemed university compliance-first sample website",
        sample_institution_name="National Institute of Advanced Studies Demo",
        sample_short_name="NIAS Demo",
        city="Bhopal",
        state="Madhya Pradesh",
        theme_hint="research_university",
        summary="A research and compliance-heavy deemed university sample with public disclosures, research profile, documents and admissions information.",
        head_title="Director",
        research=True,
    ),
    "government_college_complete_demo": _build_blueprint(
        key="government_college_complete_demo",
        institution_type="government_college",
        label="Government college complete sample website",
        sample_institution_name="Government Excellence College Demo",
        sample_short_name="GEC Demo",
        city="Sagar",
        state="Madhya Pradesh",
        theme_hint="minimal_college",
        summary="A government college sample with public information pages, programmes, IQAC, notices, documents, gallery, admissions information and contact directory.",
        head_title="Principal",
        research=False,
        college=True,
    ),
    "autonomous_college_complete_demo": _build_blueprint(
        key="autonomous_college_complete_demo",
        institution_type="autonomous_college",
        label="Autonomous college complete sample website",
        sample_institution_name="Maharani Laxmi Bai Autonomous College Demo",
        sample_short_name="MLBA Demo",
        city="Gwalior",
        state="Madhya Pradesh",
        theme_hint="minimal_college",
        summary="A complete autonomous college website sample with academics, IQAC, public notices, documents, gallery, admissions information and contact directory.",
        head_title="Principal",
        research=False,
        college=True,
    ),
    "private_college_complete_demo": _build_blueprint(
        key="private_college_complete_demo",
        institution_type="private_college",
        label="Private college complete sample website",
        sample_institution_name="Sarvodaya Private College Demo",
        sample_short_name="SPC Demo",
        city="Bhopal",
        state="Madhya Pradesh",
        theme_hint="minimal_college",
        summary="A private college sample with programmes, approvals, admissions information, public notices, downloadable documents, gallery and contact pages.",
        head_title="Principal",
        research=False,
        college=True,
    ),
    # Legacy aliases kept so older generated tenants and docs continue to work.
    "private_university_complete_demo": _build_blueprint(
        key="private_university_complete_demo",
        institution_type="private_university",
        label="Private university legacy sample website",
        sample_institution_name="Aarohan Private University Demo",
        sample_short_name="APU Demo",
        city="Indore",
        state="Madhya Pradesh",
        theme_hint="university_classic",
        summary="Legacy alias for the non-affiliating/private university sample.",
        head_title="Vice-Chancellor",
        research=True,
    ),
    "affiliated_college_complete_demo": _build_blueprint(
        key="affiliated_college_complete_demo",
        institution_type="affiliated_college",
        label="Affiliated college legacy sample website",
        sample_institution_name="Saraswati Affiliated College Demo",
        sample_short_name="SAC Demo",
        city="Sagar",
        state="Madhya Pradesh",
        theme_hint="minimal_college",
        summary="Legacy affiliated-college sample retained for compatibility with older local data.",
        head_title="Principal",
        research=False,
        college=True,
    ),
    "college_complete_demo": _build_blueprint(
        key="college_complete_demo",
        institution_type="college",
        label="College legacy sample website",
        sample_institution_name="Shiksha Degree College Demo",
        sample_short_name="SDC Demo",
        city="Satna",
        state="Madhya Pradesh",
        theme_hint="minimal_college",
        summary="Legacy college public website sample for compatibility.",
        head_title="Principal",
        research=False,
        college=True,
    ),
    "general_hei_complete_demo": _build_blueprint(
        key="general_hei_complete_demo",
        institution_type="other",
        label="General HEI complete sample website",
        sample_institution_name="General Higher Education Institution Demo",
        sample_short_name="GHEI Demo",
        city="Bhopal",
        state="Madhya Pradesh",
        theme_hint="university_classic",
        summary="A generic HEI public website sample for legacy fallback institutions.",
        head_title="Head of Institution",
        research=False,
        college=False,
    ),
}


DEMO_BLUEPRINT_BY_INSTITUTION_TYPE: dict[str, str] = {
    blueprint.institution_type: key for key, blueprint in DEMO_WEBSITE_BLUEPRINTS.items()
}


def get_demo_blueprint(key: str | None) -> DemoWebsiteBlueprint:
    cleaned = (key or "").strip()
    if cleaned and cleaned in DEMO_WEBSITE_BLUEPRINTS:
        return DEMO_WEBSITE_BLUEPRINTS[cleaned]
    return DEMO_WEBSITE_BLUEPRINTS["general_hei_complete_demo"]


def recommended_demo_blueprint_key(institution_type: str | None) -> str:
    return DEMO_BLUEPRINT_BY_INSTITUTION_TYPE.get((institution_type or "").strip(), "general_hei_complete_demo")


def demo_blueprint_catalog_payload() -> list[dict[str, Any]]:
    return [
        DEMO_WEBSITE_BLUEPRINTS[key].summary_payload()
        for key in sorted(DEMO_WEBSITE_BLUEPRINTS.keys())
    ]


def _flatten_for_scope_check(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_flatten_for_scope_check(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return " ".join(_flatten_for_scope_check(item) for item in value)
    return str(value or "")


def _linked_page_slugs(blueprint: DemoWebsiteBlueprint) -> set[str]:
    slugs: set[str] = set()

    def collect_url(url: str) -> None:
        raw = (url or "").strip()
        if raw.startswith("/pages/"):
            slugs.add(raw.split("/pages/", 1)[1].strip("/").split("/", 1)[0])

    def walk_navigation(items: tuple[DemoNavigationItem, ...]) -> None:
        for item in items:
            collect_url(item.url)
            walk_navigation(item.children)

    walk_navigation(blueprint.navigation)
    for group in blueprint.quick_link_groups:
        for link in group.links:
            collect_url(link.url)
    for column in blueprint.footer_columns:
        for link in column.links:
            collect_url(link.url)
    for section in blueprint.homepage_sections:
        collect_url(str(section.content.get("link") or ""))
        for action in section.content.get("actions") or []:
            if isinstance(action, dict):
                collect_url(str(action.get("url") or ""))
        for link in section.content.get("links") or []:
            if isinstance(link, dict):
                collect_url(str(link.get("url") or ""))
    return slugs


def validate_demo_blueprint_catalog() -> list[str]:
    """Return catalog validation problems without mutating application state."""

    problems: list[str] = []
    required_page_slugs = {"about", "administration", "governance", "academics", "departments", "programmes", "admissions", "iqac", "facilities", "downloads", "public-information-rti", "policies", "notices-circulars", "tenders-recruitment", "naac-nirf-aqar"}
    required_nav_labels = {"Home", "Institution", "Academics", "Admissions", "Notices", "Documents", "Gallery", "Disclosures", "Contact", "Search"}

    for key, blueprint in sorted(DEMO_WEBSITE_BLUEPRINTS.items()):
        page_slugs = {page.slug for page in blueprint.pages}
        page_type_keys = {page.page_type_key for page in blueprint.pages}
        nav_labels = {item.label for item in blueprint.navigation}
        linked_page_slugs = _linked_page_slugs(blueprint)
        if blueprint.key != key:
            problems.append(f"{key}: dictionary key and blueprint.key differ")
        if not set(WEBSITE_BUILDER_SAMPLE_SCOPE).issubset(set(blueprint.editable_scope)):
            problems.append(f"{key}: editable scope is incomplete")
        if not set(CORE_PUBLIC_ROUTE_KEYS).issubset(set(blueprint.route_keys)):
            problems.append(f"{key}: public route coverage is incomplete")
        if not required_page_slugs.issubset(page_slugs):
            problems.append(f"{key}: missing required page slugs {sorted(required_page_slugs - page_slugs)}")
        if not required_nav_labels.issubset(nav_labels):
            problems.append(f"{key}: missing required navigation labels {sorted(required_nav_labels - nav_labels)}")
        unknown_page_types = sorted(page_type_keys - set(DEMO_KNOWN_PAGE_TYPE_KEYS))
        if unknown_page_types:
            problems.append(f"{key}: unknown page type keys {unknown_page_types}")
        unresolved_links = sorted(slug for slug in linked_page_slugs if slug not in page_slugs)
        if unresolved_links:
            problems.append(f"{key}: navigation/quick/footer links point to missing page slugs {unresolved_links}")
        if len(blueprint.homepage_sections) < 8:
            problems.append(f"{key}: expected at least 8 homepage sections")
        if len(blueprint.notices) < 8:
            problems.append(f"{key}: expected at least 8 notices")
        if len(blueprint.documents) < 10:
            problems.append(f"{key}: expected at least 10 document placeholders")
        if len(blueprint.gallery_albums) < 3 or any(len(album.images) < 4 for album in blueprint.gallery_albums):
            problems.append(f"{key}: expected at least 3 gallery albums with at least 4 images each")
        if len(blueprint.contact_directory) < 8:
            problems.append(f"{key}: expected at least 8 contact entries")
        if len(blueprint.disclosures) < 8:
            problems.append(f"{key}: expected at least 8 disclosure examples")
        if len(blueprint.admissions.important_dates) < 3 or not blueprint.admissions.admission_link:
            problems.append(f"{key}: admissions information is incomplete")
        serialized = _flatten_for_scope_check(blueprint.as_dict()).lower()
        forbidden = [term for term in OUT_OF_SCOPE_SAMPLE_TERMS if term in serialized]
        if forbidden:
            problems.append(f"{key}: contains out-of-scope workflow/ERP terms {forbidden}")
    return problems


__all__ = [
    "CORE_PUBLIC_ROUTE_KEYS",
    "DEMO_KNOWN_PAGE_TYPE_KEYS",
    "DEMO_BLUEPRINT_BY_INSTITUTION_TYPE",
    "DEMO_WEBSITE_BLUEPRINTS",
    "OUT_OF_SCOPE_SAMPLE_TERMS",
    "WEBSITE_BUILDER_SAMPLE_SCOPE",
    "DemoAdmissionsInformation",
    "DemoContactEntry",
    "DemoDisclosureExample",
    "DemoDocumentPlaceholder",
    "DemoFooterColumn",
    "DemoGalleryAlbum",
    "DemoGalleryImage",
    "DemoHomepageSection",
    "DemoNavigationItem",
    "DemoNotice",
    "DemoPage",
    "DemoQuickLink",
    "DemoQuickLinkGroup",
    "DemoWebsiteBlueprint",
    "demo_blueprint_catalog_payload",
    "get_demo_blueprint",
    "recommended_demo_blueprint_key",
    "validate_demo_blueprint_catalog",
]
