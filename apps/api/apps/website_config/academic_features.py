from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.public_site.models import ContentStatus as PublicContentStatus, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant

from .models import HomepageSection, PageTypeCatalog, PublicPageTemplateField
from .services import ensure_page_type_catalog, page_type_schema, validate_structured_page_fields


@dataclass(frozen=True)
class AcademicFeature:
    key: str
    name: str
    group_key: str
    description: str
    page_type_key: str
    slug: str
    title: str
    summary: str
    menu_label: str | None = None
    sequence: int = 100
    recommended_for: tuple[str, ...] = ("university", "state_university", "affiliated_college", "autonomous_college", "technical_institute", "research_university")
    required_by: tuple[str, ...] = ()
    data_source: str = "manual"
    owner_hint: str = "Website admin"
    homepage_section_type: str | None = None
    tags: tuple[str, ...] = ()

    def as_dict(self, tenant: Tenant | None = None) -> dict[str, Any]:
        payload = {
            "key": self.key,
            "name": self.name,
            "group_key": self.group_key,
            "description": self.description,
            "page_type_key": self.page_type_key,
            "slug": self.slug,
            "title": self.title,
            "summary": self.summary,
            "menu_label": self.menu_label or self.name,
            "sequence": self.sequence,
            "recommended_for": list(self.recommended_for),
            "required_by": list(self.required_by),
            "data_source": self.data_source,
            "owner_hint": self.owner_hint,
            "homepage_section_type": self.homepage_section_type,
            "tags": list(self.tags),
        }
        if tenant is not None:
            payload["public_url"] = f"/{tenant.slug}/pages/{self.slug}"
        return payload


ACADEMIC_FEATURE_GROUPS: list[dict[str, str]] = [
    {"key": "institution", "title": "Institution profile", "description": "Core identity, statutory identity, leadership, governance, and public contact pages."},
    {"key": "academics", "title": "Academics", "description": "Academic structure, departments, programmes, curriculum, calendar, timetable, and learning-outcome information."},
    {"key": "people", "title": "People directory", "description": "Authority profiles, faculty profiles, staff directory, office bearers, and data-driven department pages."},
    {"key": "admissions_fees", "title": "Admissions and fees", "description": "Public admission information, prospectus, eligibility, reservation, fee structure, refund policy, and international students."},
    {"key": "examinations", "title": "Examinations", "description": "Public examination timetable, notices, forms, results links, ordinances, revaluation, and certificate instructions."},
    {"key": "research_innovation", "title": "Research and innovation", "description": "Research areas, projects, publications, patents, consultancy, incubation, MoUs, collaborations, and central facilities."},
    {"key": "student_life", "title": "Student life and support", "description": "Student welfare, hostels, sports, NCC/NSS, placement, health, anti-ragging, grievance, equal opportunity, and accessibility."},
    {"key": "compliance", "title": "Compliance and accreditation", "description": "UGC public self-disclosure, IQAC, NAAC, NIRF, AISHE, RTI, annual reports, audited accounts, policies, committees, and statutory cells."},
    {"key": "public_updates", "title": "Public updates and media", "description": "Notices, circulars, announcements, news, events, recruitment, tenders, downloads, gallery, newsletter, press, and social channels."},
    {"key": "utility", "title": "Website utility", "description": "Search, sitemap, quick links, language switch, accessibility toolbar, feedback, emergency alerts, and footer policy links."},
]

ALL_RECOMMENDED = ("university", "state_university", "affiliated_college", "autonomous_college", "technical_institute", "research_university")
UNIVERSITY_LIKE = ("university", "state_university", "technical_institute", "research_university")
COLLEGE_LIKE = ("affiliated_college", "autonomous_college")


FEATURE_PARENT_NAVIGATION: dict[str, dict[str, Any]] = {
    "institution": {"label": "About", "url": "/{tenant}/pages/about", "sequence": 20, "icon_key": "building"},
    "academics": {"label": "Academics", "url": "/{tenant}/search?q=academics", "sequence": 30, "icon_key": "book"},
    "people": {"label": "People", "url": "/{tenant}/search?q=people", "sequence": 40, "icon_key": "users"},
    "admissions_fees": {"label": "Admissions", "url": "/{tenant}/pages/admissions", "sequence": 50, "icon_key": "graduation-cap"},
    "examinations": {"label": "Examinations", "url": "/{tenant}/pages/examinations", "sequence": 60, "icon_key": "file-text"},
    "research_innovation": {"label": "Research", "url": "/{tenant}/pages/research", "sequence": 70, "icon_key": "award"},
    "student_life": {"label": "Student Life", "url": "/{tenant}/search?q=student", "sequence": 80, "icon_key": "graduation-cap"},
    "compliance": {"label": "Compliance", "url": "/{tenant}/disclosures", "sequence": 90, "icon_key": "shield"},
    "public_updates": {"label": "Updates", "url": "/{tenant}/notices", "sequence": 100, "icon_key": "bell"},
    "utility": {"label": "Utilities", "url": "/{tenant}/search", "sequence": 110, "icon_key": "external-link"},
}

ACADEMIC_FEATURES: list[AcademicFeature] = [
    AcademicFeature("about_institution", "About institution", "institution", "Institution overview, history, vision, mission, jurisdiction, recognition, and status.", "about_institution", "about", "About institution", "Overview, vision, mission, recognition, and institutional identity.", "About", 10, ALL_RECOMMENDED, ("UGC",), "manual", "Master admin", None, ("identity", "UGC")),
    AcademicFeature("act_statutes_moa", "Act, statutes or MoA", "institution", "Public statutory identity documents such as Act, statutes, MoA, ordinances, and regulations.", "ordinance_page", "act-statutes-moa", "Act, statutes and MoA", "Statutory documents governing the institution.", "Act & Statutes", 20, ALL_RECOMMENDED, ("UGC", "RTI"), "documents", "Registrar office", None, ("statutory", "documents")),
    AcademicFeature("institutional_development_plan", "Institutional development plan", "institution", "Institutional development plan, strategic plan, perspective plan, or road map.", "policy_page", "institutional-development-plan", "Institutional development plan", "Strategic and institutional development documents.", "Development Plan", 30, ALL_RECOMMENDED, ("UGC",), "documents", "Planning/development office", None, ("planning", "UGC")),
    AcademicFeature("constituent_units", "Constituent units / affiliated colleges", "institution", "List and profile of affiliated colleges, constituent units, centres, ODL support centres, and off-campus units.", "generic_page", "constituent-units", "Constituent units and affiliated colleges", "Constituent units, affiliated colleges, centres, and support units.", "Constituent Units", 40, UNIVERSITY_LIKE, ("UGC",), "manual_or_sheet", "Registrar/affiliation section", None, ("affiliation", "units")),
    AcademicFeature("authorities", "Institution authorities", "institution", "Profiles and messages of Chancellor, Vice-Chancellor, Principal, Registrar, Finance Officer, Controller of Examination, Ombudsperson, and other authorities.", "authority_profile", "authorities", "Institution authorities", "Leadership profiles, contact details, and official messages.", "Authorities", 50, ALL_RECOMMENDED, ("UGC",), "manual", "Master admin", "vc_message", ("leadership", "governance")),
    AcademicFeature("governance_bodies", "Governance bodies", "institution", "Executive Council, Board of Governors, Board of Management, Academic Council, Finance Committee, Board of Studies, and member particulars.", "committee_page", "governance-bodies", "Governance bodies", "Statutory councils, boards, committees, and member details.", "Governance", 60, ALL_RECOMMENDED, ("UGC",), "manual", "Registrar office", None, ("governance", "committee")),
    AcademicFeature("organogram", "Organogram", "institution", "Administrative and academic hierarchy shown as a structured chart.", "organogram_page", "organogram", "Organogram", "Administrative and academic reporting structure.", "Organogram", 70, ALL_RECOMMENDED, ("UGC",), "manual", "Administration", None, ("organisation", "chart")),
    AcademicFeature("campus_map", "Campus map", "institution", "Campus location map, address, buildings, schools, departments, hostels, facilities, and visitor guidance.", "contact_page", "campus-map", "Campus map", "Campus location and visitor guidance.", "Campus Map", 80, ALL_RECOMMENDED, (), "manual", "Website admin", None, ("map", "contact")),
    AcademicFeature("contact_directory", "Contact directory", "institution", "Public telephone, email, office, and helpdesk directory.", "contact_page", "contact", "Contact us", "Address, phone numbers, official emails, map, and telephone directory.", "Contact", 90, ALL_RECOMMENDED, ("UGC",), "manual_or_sheet", "Administration", None, ("contact", "directory")),

    AcademicFeature("schools_departments_centres", "Schools, departments and centres", "academics", "Department, school, centre, and faculty pages that can also be generated from the master data sheet.", "department_page", "departments", "Schools, departments and centres", "Academic units and department-wise faculty/staff details.", "Departments", 110, ALL_RECOMMENDED, ("UGC",), "master_data", "Academic section", "departments_grid", ("departments", "master-data")),
    AcademicFeature("academic_programmes", "Academic programmes", "academics", "UG, PG, diploma, certificate, PhD, integrated, professional and online/ODL programme information.", "program_page", "programmes", "Academic programmes", "Programmes offered, duration, intake, eligibility, outcomes, and syllabus links.", "Programmes", 120, ALL_RECOMMENDED, ("UGC",), "manual_or_sheet", "Academic section", "programs_grid", ("programmes", "students")),
    AcademicFeature("syllabus_curriculum", "Syllabus and curriculum", "academics", "Programme-wise syllabus, scheme, curriculum framework, CBCS/NEP structure, credits, and downloadable documents.", "syllabus_page", "syllabus", "Syllabus and curriculum", "Syllabus, scheme, curriculum, credits, and document links.", "Syllabus", 130, ALL_RECOMMENDED, (), "documents", "Academic section", None, ("syllabus", "documents")),
    AcademicFeature("academic_calendar", "Academic calendar", "academics", "Academic calendar, semester calendar, holiday list, admission/exam calendar, and important academic dates.", "academic_calendar_page", "academic-calendar", "Academic calendar", "Academic year calendar, holidays, and important dates.", "Academic Calendar", 140, ALL_RECOMMENDED, ("UGC",), "documents", "Academic section", None, ("calendar", "dates")),
    AcademicFeature("class_timetable", "Class timetable", "academics", "Department-wise and programme-wise class timetable documents or schedules.", "timetable_page", "class-timetable", "Class timetable", "Class and programme timetable information.", "Timetable", 150, ALL_RECOMMENDED, (), "documents", "Departments", None, ("timetable", "schedule")),
    AcademicFeature("academic_regulations", "Academic regulations", "academics", "Academic ordinances, examination ordinances, CBCS/NEP rules, promotion rules, and academic manuals.", "ordinance_page", "academic-regulations", "Academic regulations", "Academic ordinances, regulations, and rules.", "Academic Regulations", 160, ALL_RECOMMENDED, ("UGC",), "documents", "Academic section", None, ("rules", "ordinance")),
    AcademicFeature("learning_outcomes", "Learning outcomes", "academics", "Programme outcomes, programme-specific outcomes, course outcomes, graduate attributes, and NEP outcome mapping.", "generic_page", "learning-outcomes", "Learning outcomes", "Programme outcomes, course outcomes, and graduate attributes.", "Learning Outcomes", 170, ALL_RECOMMENDED, (), "manual_or_sheet", "Academic section", None, ("outcomes", "OBE")),
    AcademicFeature("online_odl_programmes", "Online / ODL programmes", "academics", "UGC-recognized online or Open and Distance Learning programme disclosures and support-centre information.", "program_page", "online-odl-programmes", "Online and ODL programmes", "Recognized online/ODL programmes and support information.", "Online/ODL", 180, UNIVERSITY_LIKE, ("UGC",), "manual", "Academic section", None, ("online", "ODL")),
    AcademicFeature("library", "Library", "academics", "Library profile, catalogue, e-resources, library rules, timings, downloads, and contact details.", "library_page", "library", "Library", "Library facilities, e-resources, catalogue, timings, and contact details.", "Library", 190, ALL_RECOMMENDED, ("UGC",), "manual", "Library", None, ("library", "e-resources")),

    AcademicFeature("faculty_profiles", "Faculty profiles", "people", "Individual faculty profiles with designation, department, contact, specialization, publications, and profile photo.", "faculty_profile", "faculty-profiles", "Faculty profiles", "Faculty directory, academic profiles, specialization, and publications.", "Faculty", 210, ALL_RECOMMENDED, ("UGC",), "master_data", "Departments", None, ("faculty", "profiles")),
    AcademicFeature("staff_directory", "Staff directory", "people", "Non-teaching, administrative, technical, laboratory, library, and support staff directory.", "staff_directory", "staff-directory", "Staff directory", "Administrative, technical, library, laboratory, and support staff details.", "Staff", 220, ALL_RECOMMENDED, ("UGC",), "master_data", "Administration", None, ("staff", "directory")),
    AcademicFeature("administrative_offices", "Administrative offices", "people", "Registrar, finance, examination, establishment, accounts, estate, engineering, IT, library, and student welfare offices.", "contact_page", "administrative-offices", "Administrative offices", "Office-wise contact and service information.", "Offices", 230, ALL_RECOMMENDED, (), "manual_or_sheet", "Administration", None, ("offices", "services")),
    AcademicFeature("research_scholars", "Research scholars", "people", "Research scholar directory, supervisor, topic, department, and research area.", "staff_directory", "research-scholars", "Research scholars", "Research scholar directory and research details.", "Research Scholars", 240, UNIVERSITY_LIKE, (), "manual_or_sheet", "Research cell", None, ("research", "scholars")),

    AcademicFeature("admission_information", "Admissions information", "admissions_fees", "Public admission link, dates, notices, brochure, fee structure, and contact details. This is informational only, not an applicant workflow.", "admission_page", "admissions", "Admissions", "Admission link, notices, prospectus, important dates, and helpdesk contact information.", "Admissions", 310, ALL_RECOMMENDED, ("UGC",), "manual", "Admission section", "admission_panel", ("admission", "prospectus")),
    AcademicFeature("prospectus_fee_structure", "Prospectus and fee structure", "admissions_fees", "Annual prospectus, fee structure, programme-wise fee, hostel fee, refund policy, and instructions.", "download_page", "prospectus-fee-structure", "Prospectus and fee structure", "Prospectus, programme-wise fee structure, and supporting documents.", "Prospectus & Fee", 320, ALL_RECOMMENDED, ("UGC",), "documents", "Admission section", None, ("fee", "documents")),
    AcademicFeature("fee_refund_policy", "Fee refund policy", "admissions_fees", "Fee refund policy and cancellation rules.", "policy_page", "fee-refund-policy", "Fee refund policy", "Fee refund and admission cancellation policy.", "Fee Refund", 330, ALL_RECOMMENDED, ("UGC",), "documents", "Admission/finance section", None, ("fee", "policy")),
    AcademicFeature("reservation_rules", "Reservation rules", "admissions_fees", "Reservation roster/rules, category certificates, EWS, disability, and other admission-related reservation information.", "policy_page", "reservation-rules", "Reservation rules", "Reservation rules, category guidelines, and supporting documents.", "Reservation", 340, ALL_RECOMMENDED, (), "documents", "Admission section", None, ("reservation", "policy")),
    AcademicFeature("international_students", "International students", "admissions_fees", "Admission procedure and facilities for international students.", "admission_page", "international-students", "International students", "Admission procedure, support, and facilities for international students.", "International Students", 350, UNIVERSITY_LIKE, ("UGC",), "manual", "International cell", None, ("international", "admission")),

    AcademicFeature("examination_information", "Examination information", "examinations", "Exam overview, timetable, result links, forms, ordinances, revaluation, and helpdesk.", "examination_page", "examinations", "Examinations", "Examination notices, timetables, result links, forms, ordinances, and helpdesk.", "Examinations", 410, ALL_RECOMMENDED, ("UGC",), "manual", "Examination section", "exam_panel", ("exam", "students")),
    AcademicFeature("exam_timetable", "Exam timetable", "examinations", "Public examination timetable and related circulars.", "timetable_page", "exam-timetable", "Exam timetable", "Public examination timetable and related notices.", "Exam Timetable", 420, ALL_RECOMMENDED, (), "documents", "Examination section", None, ("exam", "timetable")),
    AcademicFeature("result_links", "Result links", "examinations", "Links to result portal, result notices, revaluation, scrutiny, and result-related instructions.", "examination_page", "results", "Results", "Result links, result notices, revaluation, and scrutiny instructions.", "Results", 430, ALL_RECOMMENDED, (), "manual", "Examination section", None, ("results", "exam")),
    AcademicFeature("exam_forms_downloads", "Exam forms and downloads", "examinations", "Exam application, degree, transcript, migration, duplicate marksheet, revaluation, and certificate forms.", "download_page", "exam-forms-downloads", "Exam forms and downloads", "Downloadable examination forms and student instructions.", "Exam Forms", 440, ALL_RECOMMENDED, (), "documents", "Examination section", None, ("forms", "downloads")),

    AcademicFeature("research_development_cell", "Research and Development Cell", "research_innovation", "R&D Cell information, research policy, projects, consultancy, industry collaborations, foreign collaborations, and facilities.", "research_page", "research", "Research", "Research areas, projects, publications, consultancy, collaborations, and facilities.", "Research", 510, UNIVERSITY_LIKE, ("UGC",), "manual_or_sheet", "Research cell", "research_highlights", ("research", "projects")),
    AcademicFeature("publications_patents", "Publications and patents", "research_innovation", "Department or institution-wise publications, patents, copyrights, books, and research output.", "research_page", "publications-patents", "Publications and patents", "Publications, patents, copyrights, and research output.", "Publications", 520, UNIVERSITY_LIKE, (), "manual_or_sheet", "Research cell", None, ("publications", "patents")),
    AcademicFeature("mou_collaboration", "MoUs and collaborations", "research_innovation", "National and international MoUs, academic collaborations, industry linkages, and exchange programmes.", "mou_collaboration_page", "mous-collaborations", "MoUs and collaborations", "Institutional MoUs, collaborations, and industry linkages.", "MoUs", 530, ALL_RECOMMENDED, ("UGC",), "manual_or_sheet", "International/collaboration cell", None, ("MoU", "collaboration")),
    AcademicFeature("incubation_startup", "Incubation and entrepreneurship", "research_innovation", "Incubation centre, start-up cell, entrepreneurship cell, innovation council, IPR and technology transfer.", "central_facility_page", "incubation-entrepreneurship", "Incubation and entrepreneurship", "Incubation, entrepreneurship, innovation, IPR, and start-up support.", "Incubation", 540, UNIVERSITY_LIKE, ("UGC",), "manual", "Incubation/IPR cell", None, ("innovation", "startup")),
    AcademicFeature("central_facilities", "Central facilities", "research_innovation", "Central instrumentation, laboratories, computer centre, sports complex, health centre, guest house, hostel, and other shared facilities.", "central_facility_page", "central-facilities", "Central facilities", "Central facilities, instrumentation, shared services, and contact details.", "Facilities", 550, ALL_RECOMMENDED, ("UGC",), "manual", "Administration", None, ("facilities", "infrastructure")),

    AcademicFeature("sports_facilities", "Sports facilities", "student_life", "Sports facilities, teams, achievements, annual sports, infrastructure, and contact details.", "student_service_page", "sports", "Sports facilities", "Sports facilities, activities, and achievements.", "Sports", 610, ALL_RECOMMENDED, ("UGC",), "manual", "Sports officer", None, ("sports", "student-life")),
    AcademicFeature("ncc_nss", "NCC / NSS", "student_life", "NCC, NSS, units, activities, camps, coordinators, and achievements.", "student_service_page", "ncc-nss", "NCC and NSS", "NCC/NSS units, activities, coordinators, and achievements.", "NCC/NSS", 620, ALL_RECOMMENDED, ("UGC",), "manual", "Programme officers", None, ("NCC", "NSS")),
    AcademicFeature("hostel", "Hostel", "student_life", "Hostel facilities, rules, contact, allotment, fees, mess, and notices.", "student_service_page", "hostel", "Hostel", "Hostel facilities, rules, allotment, and contact details.", "Hostel", 630, ALL_RECOMMENDED, ("UGC",), "manual", "Hostel office", None, ("hostel", "students")),
    AcademicFeature("placement_cell", "Placement cell", "student_life", "Placement cell, training, internships, recruiters, activities, and placement contact details.", "student_service_page", "placement", "Placement cell", "Placement, training, internships, recruiters, and activities.", "Placement", 640, ALL_RECOMMENDED, ("UGC",), "manual", "Placement officer", None, ("placement", "career")),
    AcademicFeature("health_facilities", "Health facilities", "student_life", "Health centre, medical facility, ambulance, emergency contacts, and wellness support.", "student_service_page", "health-facilities", "Health facilities", "Health centre, medical support, ambulance, and emergency contacts.", "Health", 650, ALL_RECOMMENDED, ("UGC",), "manual", "Health centre", None, ("health", "emergency")),
    AcademicFeature("student_grievance", "Student grievance redressal", "student_life", "Student Grievance Redressal Committee, Ombudsperson, complaint process, and contact details.", "grievance_page", "student-grievance", "Student grievance redressal", "SGRC, Ombudsperson, complaint process, and contact details.", "Grievance", 660, ALL_RECOMMENDED, ("UGC",), "manual", "Grievance cell", None, ("grievance", "committee")),
    AcademicFeature("anti_ragging", "Anti-ragging", "student_life", "Anti-ragging cell, helpline, undertaking links, committee, squad, and regulations.", "grievance_page", "anti-ragging", "Anti-ragging", "Anti-ragging cell, helpline, committee, squad, and regulations.", "Anti-Ragging", 670, ALL_RECOMMENDED, ("UGC",), "manual", "Anti-ragging cell", None, ("anti-ragging", "safety")),
    AcademicFeature("equal_opportunity_sedg", "Equal opportunity and SEDG", "student_life", "Equal Opportunity Cell, SEDG Cell, SC/ST/OBC/EWS support, differently-abled facilities, and inclusion initiatives.", "student_service_page", "equal-opportunity-sedg", "Equal opportunity and SEDG", "Equal opportunity, SEDG support, and inclusion facilities.", "Equal Opportunity", 680, ALL_RECOMMENDED, ("UGC",), "manual", "Equal opportunity cell", None, ("inclusion", "accessibility")),
    AcademicFeature("scholarships", "Scholarships and fellowships", "student_life", "Scholarships, fellowships, freeship, financial assistance, schemes, and application links.", "scholarship_page", "scholarships", "Scholarships and fellowships", "Scholarship, fellowship, and financial-assistance information.", "Scholarships", 690, ALL_RECOMMENDED, (), "manual", "Student welfare", None, ("scholarship", "students")),
    AcademicFeature("alumni", "Alumni", "student_life", "Alumni association, registration, chapters, achievements, events, and alumni office contact.", "alumni_page", "alumni", "Alumni", "Alumni association, registration, events, and contact details.", "Alumni", 700, ALL_RECOMMENDED, ("UGC",), "manual", "Alumni office", None, ("alumni", "network")),

    AcademicFeature("ugc_public_self_disclosure", "UGC public self-disclosure", "compliance", "Single, easy-to-find public self-disclosure page with unrestricted access and links to required information.", "ugc_public_self_disclosure", "ugc-public-self-disclosure", "UGC public self-disclosure", "Public self-disclosure matrix and supporting documents.", "UGC Disclosure", 810, ALL_RECOMMENDED, ("UGC",), "documents", "Compliance officer", "document_list", ("UGC", "disclosure")),
    AcademicFeature("iqac", "IQAC", "compliance", "IQAC composition, minutes, AQAR, SSR, quality initiatives, and accreditation support material.", "iqac_page", "iqac", "IQAC", "IQAC members, minutes, AQAR, SSR, and quality initiatives.", "IQAC", 820, ALL_RECOMMENDED, ("UGC", "NAAC"), "documents", "IQAC coordinator", None, ("IQAC", "quality")),
    AcademicFeature("naac", "NAAC", "compliance", "NAAC profile, accreditation status, SSR, AQAR, DVV, peer-team report, and supporting documents.", "naac_page", "naac", "NAAC", "NAAC accreditation, SSR, AQAR, reports, and documents.", "NAAC", 830, ALL_RECOMMENDED, (), "documents", "IQAC coordinator", None, ("NAAC", "accreditation")),
    AcademicFeature("nirf", "NIRF", "compliance", "NIRF ranking participation, submitted reports, parameter data, and ranking links.", "nirf_page", "nirf", "NIRF", "NIRF data, reports, ranking links, and parameter summaries.", "NIRF", 840, ALL_RECOMMENDED, (), "documents", "NIRF nodal officer", None, ("NIRF", "ranking")),
    AcademicFeature("aishe", "AISHE", "compliance", "AISHE code, survey reports, nodal officer, and annual data documents.", "aishe_page", "aishe", "AISHE", "AISHE information, reports, and nodal-officer details.", "AISHE", 850, ALL_RECOMMENDED, (), "documents", "AISHE nodal officer", None, ("AISHE", "survey")),
    AcademicFeature("rti", "RTI", "compliance", "RTI manuals, CPIO, appellate authority, disclosures, rules, and contact details.", "rti_page", "rti", "Right to Information", "RTI manuals, CPIO, appellate authority, and disclosures.", "RTI", 860, ALL_RECOMMENDED, ("UGC", "RTI"), "documents", "RTI cell", None, ("RTI", "disclosure")),
    AcademicFeature("annual_reports_accounts", "Annual reports and audited accounts", "compliance", "Annual reports, annual accounts, balance sheet, income-expenditure, receipts-payments, and audit reports.", "download_page", "annual-reports-accounts", "Annual reports and audited accounts", "Annual reports, accounts, balance sheet, and audit reports.", "Reports & Accounts", 870, ALL_RECOMMENDED, ("UGC",), "documents", "Finance/registrar office", None, ("accounts", "reports")),
    AcademicFeature("mandatory_committees", "Mandatory committees and cells", "compliance", "Internal Complaint Committee, anti-ragging, grievance, equal opportunity, SC/ST/OBC, discipline, and other statutory cells.", "committee_page", "mandatory-committees", "Mandatory committees and cells", "Mandatory committees, cells, members, and contact details.", "Committees", 880, ALL_RECOMMENDED, ("UGC",), "manual", "Administration", None, ("committee", "statutory")),
    AcademicFeature("policies", "Policies", "compliance", "Website policy, privacy policy, security policy, accessibility statement, disclaimer, terms, archive policy, and content review policy.", "policy_page", "policies", "Policies", "Institution and website policy documents.", "Policies", 890, ALL_RECOMMENDED, (), "documents", "Website admin", None, ("policy", "website")),
    AcademicFeature("approvals_recognitions", "Approvals and recognitions", "compliance", "UGC 2(f)/12B, AICTE/NCTE/BCI/PCI/INC or other applicable recognitions and approval letters.", "download_page", "approvals-recognitions", "Approvals and recognitions", "Recognition, approval, accreditation, and affiliation documents.", "Approvals", 900, ALL_RECOMMENDED, ("UGC",), "documents", "Registrar office", None, ("approval", "recognition")),

    AcademicFeature("notice_board", "Notice board", "public_updates", "Public notices, circulars, office orders, announcements, admission notices, exam notices, and urgent alerts.", "notice_board_page", "notice-board", "Notice board", "Public notices, circulars, office orders, and announcements.", "Notices", 1010, ALL_RECOMMENDED, ("UGC",), "system", "All sub-admins", "notice_ticker", ("notices", "updates")),
    AcademicFeature("news_events", "News and events", "public_updates", "News, recent events, achievements, seminars, conferences, workshops, and public announcements.", "event_page", "news-events", "News and events", "News, recent events, achievements, seminars, and workshops.", "News & Events", 1020, ALL_RECOMMENDED, ("UGC",), "manual", "PR/media cell", "news_events", ("news", "events")),
    AcademicFeature("recruitment", "Recruitment", "public_updates", "Teaching and non-teaching recruitment advertisements, instructions, results, and downloads.", "recruitment_page", "recruitment", "Recruitment", "Recruitment advertisements, instructions, results, and downloads.", "Recruitment", 1030, ALL_RECOMMENDED, ("UGC",), "manual", "Establishment section", None, ("jobs", "career")),
    AcademicFeature("tenders_procurement", "Tenders and procurement", "public_updates", "Tender notices, bids, corrigendum, procurement policy, and awarded-contract information.", "tender_page", "tenders", "Tenders", "Tender notices, bids, corrigendum, and procurement information.", "Tenders", 1040, ALL_RECOMMENDED, (), "manual", "Purchase section", None, ("tender", "procurement")),
    AcademicFeature("downloads", "Downloads", "public_updates", "Forms, formats, manuals, student documents, office orders, and public downloads.", "download_page", "downloads", "Downloads", "Public forms, formats, manuals, and documents.", "Downloads", 1050, ALL_RECOMMENDED, (), "documents", "Website admin", None, ("downloads", "forms")),
    AcademicFeature("gallery", "Picture gallery", "public_updates", "Campus gallery, event gallery, album pages, captions, and public media library.", "gallery_page", "gallery", "Picture gallery", "Photo albums, campus images, event images, and captions.", "Gallery", 1060, ALL_RECOMMENDED, ("UGC",), "media", "Media cell", "gallery_strip", ("gallery", "media")),
    AcademicFeature("newsletter_press", "Newsletter and press", "public_updates", "Newsletters, press releases, media coverage, publications, and social-media links.", "generic_page", "newsletter-press", "Newsletter and press", "Newsletters, press releases, media coverage, and social links.", "Newsletter", 1070, ALL_RECOMMENDED, ("UGC",), "documents", "PR/media cell", None, ("newsletter", "press")),

    AcademicFeature("site_search", "Site search", "utility", "Public unrestricted search over pages, notices, documents, disclosures, and people data.", "generic_page", "search-help", "Search help", "How to use public search and find information.", "Search", 1110, ALL_RECOMMENDED, ("UGC", "GIGW"), "system", "Website admin", None, ("search", "utility")),
    AcademicFeature("sitemap", "Sitemap", "utility", "Human-readable sitemap and machine-readable sitemap for search engines and user navigation.", "generic_page", "sitemap", "Sitemap", "Public sitemap and important navigation links.", "Sitemap", 1120, ALL_RECOMMENDED, ("GIGW",), "system", "Website admin", None, ("sitemap", "navigation")),
    AcademicFeature("quick_links", "Quick links", "utility", "Homepage quick links for admissions, examinations, syllabus, RTI, anti-ragging, contact, and important portals.", "generic_page", "quick-links", "Quick links", "Important links for students, applicants, faculty, and public users.", "Quick Links", 1130, ALL_RECOMMENDED, (), "manual", "Website admin", "quick_links", ("links", "homepage")),
    AcademicFeature("accessibility_language", "Accessibility and language options", "utility", "Accessibility toolbar, language switch, screen-reader labels, high-contrast mode, keyboard navigation, and bilingual public labels.", "policy_page", "accessibility-language", "Accessibility and language options", "Accessibility support, language options, and inclusive website use.", "Accessibility", 1140, ALL_RECOMMENDED, ("GIGW",), "system", "Website admin", None, ("accessibility", "language")),
    AcademicFeature("feedback_helpdesk", "Feedback and helpdesk", "utility", "Public feedback page, helpdesk emails, grievance routing links, and website-contact person details.", "contact_page", "feedback-helpdesk", "Feedback and helpdesk", "Feedback, helpdesk, and website-contact details.", "Feedback", 1150, ALL_RECOMMENDED, (), "manual", "Website admin", None, ("feedback", "helpdesk")),
    AcademicFeature("emergency_alerts", "Emergency alerts", "utility", "Emergency alert strip, temporary urgent notices, disaster/weather closure messages, and helpline display.", "generic_page", "emergency-alerts", "Emergency alerts", "Emergency information, urgent notices, and helpline details.", "Emergency Alerts", 1160, ALL_RECOMMENDED, (), "manual", "Website admin", None, ("alerts", "urgent")),
]

FEATURE_BY_KEY = {feature.key: feature for feature in ACADEMIC_FEATURES}
GROUP_BY_KEY = {group["key"]: group for group in ACADEMIC_FEATURE_GROUPS}


@dataclass
class FeatureGenerationResult:
    requested: int = 0
    created: dict[str, int] = field(default_factory=lambda: {"pages": 0, "navigation": 0, "homepage_sections": 0})
    updated: dict[str, int] = field(default_factory=lambda: {"pages": 0, "navigation": 0, "homepage_sections": 0})
    skipped: dict[str, int] = field(default_factory=lambda: {"unknown_features": 0, "existing_pages": 0, "existing_navigation": 0, "existing_homepage_sections": 0})
    invalid_feature_keys: list[str] = field(default_factory=list)
    feature_results: list[dict[str, Any]] = field(default_factory=list)
    dry_run: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "requested": self.requested,
            "created": self.created,
            "updated": self.updated,
            "skipped": self.skipped,
            "invalid_feature_keys": self.invalid_feature_keys,
            "feature_results": self.feature_results,
            "dry_run": self.dry_run,
        }


def academic_feature_catalog_payload(tenant: Tenant | None = None) -> dict[str, Any]:
    ensure_page_type_catalog()
    existing_pages = {}
    existing_nav = set()
    existing_sections = set()
    if tenant is not None:
        existing_pages = {page.slug: page for page in PublicPage.objects.for_tenant(tenant).only("id", "slug", "title", "status", "page_type_key")}
        existing_nav = set(PublicNavigationItem.objects.for_tenant(tenant).values_list("url", flat=True))
        existing_sections = set(HomepageSection.objects.for_tenant(tenant).values_list("section_key", flat=True))

    grouped: list[dict[str, Any]] = []
    for group in ACADEMIC_FEATURE_GROUPS:
        features = []
        for feature in ACADEMIC_FEATURES:
            if feature.group_key != group["key"]:
                continue
            feature_payload = feature.as_dict(tenant)
            page = existing_pages.get(feature.slug)
            feature_payload["existing"] = {
                "page_id": str(page.id) if page else None,
                "page_status": page.status if page else None,
                "has_page": page is not None,
                "has_navigation": tenant is not None and f"/{tenant.slug}/pages/{feature.slug}" in existing_nav,
                "has_homepage_section": bool(feature.homepage_section_type and feature.key in existing_sections),
            }
            feature_payload["page_type"] = page_type_schema(feature.page_type_key, ensure=False)
            features.append(feature_payload)
        grouped.append({**group, "features": features})

    return {
        "groups": grouped,
        "summary": {
            "groups": len(grouped),
            "features": len(ACADEMIC_FEATURES),
            "ugc_marked_features": len([feature for feature in ACADEMIC_FEATURES if "UGC" in feature.required_by]),
            "system_page_types": PageTypeCatalog.objects.filter(is_active=True).count(),
        },
    }


def feature_selection_preview(tenant: Tenant, feature_keys: list[str]) -> dict[str, Any]:
    payload = academic_feature_catalog_payload(tenant)
    features = [FEATURE_BY_KEY[key] for key in feature_keys if key in FEATURE_BY_KEY]
    invalid = [key for key in feature_keys if key not in FEATURE_BY_KEY]
    existing_slugs = set(PublicPage.objects.for_tenant(tenant).values_list("slug", flat=True))
    return {
        "tenant": tenant.slug,
        "selected_count": len(features),
        "invalid_feature_keys": invalid,
        "will_create_pages": [feature.as_dict(tenant) for feature in features if feature.slug not in existing_slugs],
        "already_existing_pages": [feature.as_dict(tenant) for feature in features if feature.slug in existing_slugs],
        "catalog_summary": payload["summary"],
    }


@transaction.atomic
def generate_academic_website_features(
    tenant: Tenant,
    feature_keys: list[str],
    *,
    actor=None,
    publish_pages: bool = False,
    create_navigation: bool = True,
    create_homepage_sections: bool = True,
    force_update_existing: bool = False,
    dry_run: bool = False,
) -> FeatureGenerationResult:
    ensure_page_type_catalog()
    result = FeatureGenerationResult(requested=len(feature_keys), dry_run=dry_run)
    unique_keys = []
    seen = set()
    for key in feature_keys:
        key = str(key or "").strip()
        if key and key not in seen:
            unique_keys.append(key)
            seen.add(key)

    for key in unique_keys:
        feature = FEATURE_BY_KEY.get(key)
        if feature is None:
            result.skipped["unknown_features"] += 1
            result.invalid_feature_keys.append(key)
            continue
        feature_result = {"key": feature.key, "name": feature.name, "actions": []}
        if dry_run:
            feature_result["actions"].append({"type": "page", "operation": "would_create_or_update", "slug": feature.slug})
            if create_navigation and feature.menu_label:
                feature_result["actions"].append({"type": "navigation", "operation": "would_create_or_update", "label": feature.menu_label})
            if create_homepage_sections and feature.homepage_section_type:
                feature_result["actions"].append({"type": "homepage_section", "operation": "would_create_or_update", "section_key": feature.key})
            result.feature_results.append(feature_result)
            continue

        page, page_created = _create_or_update_feature_page(
            tenant,
            feature,
            actor=actor,
            publish=publish_pages,
            force_update_existing=force_update_existing,
        )
        if page_created:
            result.created["pages"] += 1
            feature_result["actions"].append({"type": "page", "operation": "created", "id": str(page.id), "slug": page.slug})
        elif force_update_existing:
            result.updated["pages"] += 1
            feature_result["actions"].append({"type": "page", "operation": "updated", "id": str(page.id), "slug": page.slug})
        else:
            result.skipped["existing_pages"] += 1
            feature_result["actions"].append({"type": "page", "operation": "skipped_existing", "id": str(page.id), "slug": page.slug})

        if create_navigation and feature.menu_label:
            nav, nav_created = _create_or_update_feature_navigation(tenant, feature, force_update_existing=force_update_existing)
            if nav_created:
                result.created["navigation"] += 1
                feature_result["actions"].append({"type": "navigation", "operation": "created", "id": str(nav.id), "label": nav.label})
            elif force_update_existing:
                result.updated["navigation"] += 1
                feature_result["actions"].append({"type": "navigation", "operation": "updated", "id": str(nav.id), "label": nav.label})
            else:
                result.skipped["existing_navigation"] += 1

        if create_homepage_sections and feature.homepage_section_type:
            section, section_created = _create_or_update_feature_homepage_section(tenant, feature, force_update_existing=force_update_existing)
            if section_created:
                result.created["homepage_sections"] += 1
                feature_result["actions"].append({"type": "homepage_section", "operation": "created", "id": str(section.id), "section_key": section.section_key})
            elif force_update_existing:
                result.updated["homepage_sections"] += 1
                feature_result["actions"].append({"type": "homepage_section", "operation": "updated", "id": str(section.id), "section_key": section.section_key})
            else:
                result.skipped["existing_homepage_sections"] += 1

        result.feature_results.append(feature_result)

    return result


def _create_or_update_feature_page(tenant: Tenant, feature: AcademicFeature, *, actor=None, publish: bool = False, force_update_existing: bool = False):
    status = PublicContentStatus.PUBLISHED if publish else PublicContentStatus.DRAFT
    defaults = {
        "title": feature.title,
        "summary": feature.summary,
        "page_type_key": feature.page_type_key,
        "content_body": f"This page was generated from the academic feature library. Replace this text with verified {feature.name.lower()} information before publishing.",
        "structured_content": _sample_structured_content(feature.page_type_key, feature),
        "layout": {"template": feature.page_type_key, "generated_from_feature": feature.key, "data_source": feature.data_source},
        "seo_title": feature.title,
        "seo_description": feature.summary[:250],
        "status": status,
        "published_at": timezone.now() if publish else None,
        "updated_by": actor,
    }
    page, created = PublicPage.objects.get_or_create(tenant=tenant, slug=feature.slug, defaults=defaults)
    if created:
        if actor is not None:
            page.created_by = actor
            page.save(update_fields=["created_by", "updated_at"])
        return page, True
    if force_update_existing:
        for field_name, value in defaults.items():
            setattr(page, field_name, value)
        page.save()
    return page, False


def _tokenized_feature_parent_url(tenant: Tenant, template: str) -> str:
    return (template or f"/{tenant.slug}").replace("/{tenant}", f"/{tenant.slug}").replace("{tenant}", tenant.slug)


def _get_or_create_feature_parent_navigation(tenant: Tenant, feature: AcademicFeature, *, force_update_existing: bool = False):
    parent_config = FEATURE_PARENT_NAVIGATION.get(feature.group_key)
    if not parent_config:
        return None

    parent_label = parent_config["label"]
    parent = PublicNavigationItem.objects.for_tenant(tenant).filter(
        menu_area=PublicNavigationItem.MenuArea.MAIN,
        parent__isnull=True,
        label=parent_label,
    ).first()
    parent_defaults = {
        "url": _tokenized_feature_parent_url(tenant, parent_config["url"]),
        "link_type": PublicNavigationItem.LinkType.INTERNAL,
        "sequence": parent_config["sequence"],
        "icon_key": parent_config.get("icon_key", ""),
        "audience": PublicNavigationItem.Audience.PUBLIC,
        "is_active": True,
    }
    if parent is None:
        parent = PublicNavigationItem.objects.create(
            tenant=tenant,
            label=parent_label,
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            **parent_defaults,
        )
    elif force_update_existing:
        for field_name, value in parent_defaults.items():
            setattr(parent, field_name, value)
        parent.save(update_fields=["url", "link_type", "sequence", "icon_key", "audience", "is_active", "updated_at"])
    return parent


def _create_or_update_feature_navigation(tenant: Tenant, feature: AcademicFeature, *, force_update_existing: bool = False):
    url = f"/{tenant.slug}/pages/{feature.slug}"
    parent = _get_or_create_feature_parent_navigation(tenant, feature, force_update_existing=force_update_existing)
    defaults = {
        "parent": parent,
        "menu_area": PublicNavigationItem.MenuArea.MAIN,
        "link_type": PublicNavigationItem.LinkType.INTERNAL,
        "sequence": feature.sequence,
        "is_active": True,
    }
    nav, created = PublicNavigationItem.objects.get_or_create(
        tenant=tenant,
        label=feature.menu_label or feature.name,
        url=url,
        defaults=defaults,
    )
    if not created and force_update_existing:
        for field_name, value in defaults.items():
            setattr(nav, field_name, value)
        nav.save(update_fields=["parent", "menu_area", "link_type", "sequence", "is_active", "updated_at"])
    return nav, created


def _create_or_update_feature_homepage_section(tenant: Tenant, feature: AcademicFeature, *, force_update_existing: bool = False):
    section_type = feature.homepage_section_type or HomepageSection.SectionType.CUSTOM_HTML_LIMITED
    defaults = {
        "title": feature.name,
        "subtitle": feature.summary,
        "section_type": section_type,
        "source_type": _source_type_for_feature(feature),
        "source_query": {"feature_key": feature.key, "limit": 6},
        "content": {"title": feature.name, "summary": feature.summary, "url": f"/{tenant.slug}/pages/{feature.slug}"},
        "layout": {"generated_from_feature": feature.key, "card_style": "professional"},
        "sequence": feature.sequence,
        "is_active": True,
    }
    section, created = HomepageSection.objects.get_or_create(tenant=tenant, section_key=feature.key, defaults=defaults)
    if not created and force_update_existing:
        for field_name, value in defaults.items():
            setattr(section, field_name, value)
        section.save()
    return section, created


def _source_type_for_feature(feature: AcademicFeature) -> str:
    if feature.homepage_section_type == HomepageSection.SectionType.NOTICE_TICKER:
        return HomepageSection.SourceType.NOTICES
    if feature.homepage_section_type == HomepageSection.SectionType.GALLERY_STRIP:
        return HomepageSection.SourceType.GALLERY
    if feature.homepage_section_type == HomepageSection.SectionType.DEPARTMENTS_GRID:
        return HomepageSection.SourceType.DEPARTMENTS
    if feature.homepage_section_type == HomepageSection.SectionType.PROGRAMS_GRID:
        return HomepageSection.SourceType.PROGRAMS
    if feature.homepage_section_type == HomepageSection.SectionType.DOCUMENT_LIST:
        return HomepageSection.SourceType.DISCLOSURES if "disclosure" in feature.key else HomepageSection.SourceType.DOCUMENTS
    return HomepageSection.SourceType.MANUAL


def _sample_structured_content(page_type_key: str, feature: AcademicFeature) -> dict[str, Any]:
    schema = page_type_schema(page_type_key)
    content: dict[str, Any] = {}
    for field in schema.get("fields", []):
        content[field["field_key"]] = _sample_value_for_field(field, feature)
    readiness = validate_structured_page_fields(page_type_key, content)
    if not readiness.get("publish_ready"):
        # Keep generated draft usable even if future templates add required fields.
        for missing in readiness.get("missing_required_fields", []):
            key = missing.get("field_key")
            if key:
                content[key] = f"Enter {missing.get('label', key)} here."
    return content


def _sample_value_for_field(field: dict[str, Any], feature: AcademicFeature) -> Any:
    key = field.get("field_key", "")
    field_type = field.get("field_type")
    choices = (field.get("validation") or {}).get("choices") or []
    if key in {"body", "overview", "disclosure_body", "exam_overview"}:
        return feature.summary
    if key == "vision":
        return "Enter institution vision here."
    if key == "mission":
        return "Enter institution mission here."
    if key == "name":
        return "Name to be entered"
    if key == "designation":
        return feature.owner_hint
    if key == "email":
        return "office@example.ac.in"
    if key in {"phone", "mobile"}:
        return "+91-0000000000"
    if key == "department_code":
        return "DEPT"
    if key == "academic_year":
        return "2026-27"
    if key == "session":
        return "2026-27"
    if key in {"members", "documents", "links", "important_dates", "programmes", "faculty_members", "research_areas", "projects", "publications", "patents", "forms", "result_links", "facilities", "mous", "gallery_items"}:
        return [{"title": feature.name, "description": feature.summary, "url": f"/pages/{feature.slug}"}]
    if choices:
        return choices[0]
    if field_type == PublicPageTemplateField.FieldType.NUMBER:
        return 1
    if field_type == PublicPageTemplateField.FieldType.BOOLEAN:
        return True
    if field_type == PublicPageTemplateField.FieldType.DATE:
        return "2026-07-01"
    if field_type == PublicPageTemplateField.FieldType.DATETIME:
        return "2026-07-01T10:30:00"
    if field_type == PublicPageTemplateField.FieldType.URL:
        return f"/pages/{feature.slug}"
    if field_type == PublicPageTemplateField.FieldType.EMAIL:
        return "office@example.ac.in"
    if field_type == PublicPageTemplateField.FieldType.PHONE:
        return "+91-0000000000"
    if field_type == PublicPageTemplateField.FieldType.REPEATER:
        return [{"title": feature.name, "description": feature.summary}]
    if field_type == PublicPageTemplateField.FieldType.JSON_LIMITED:
        return {"title": feature.name, "items": []}
    if field_type in {PublicPageTemplateField.FieldType.FILE, PublicPageTemplateField.FieldType.IMAGE}:
        return ""
    return f"Enter {field.get('label', feature.name)} here."
