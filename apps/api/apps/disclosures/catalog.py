"""UGC Compliance Matrix seed data (project plan section 19.3).

Every UGC-listed item is a mandatory checklist entry. Items that may not
apply to a given HEI type set allow_not_applicable=True; tenants can then
mark them Not Applicable with a reason + approval, never delete them.
"""

# (code, name, sequence)
DISCLOSURE_SECTIONS = [
    ("ABOUT_HEI", "About HEI", 1),
    ("ADMINISTRATION", "Administration", 2),
    ("ACADEMICS", "Academics", 3),
    ("ADMISSIONS_AND_FEE", "Admissions & Fee", 4),
    ("RESEARCH", "Research", 5),
    ("STUDENT_LIFE", "Student Life", 6),
    ("ALUMNI", "Alumni", 7),
    ("INFORMATION_CORNER", "Information Corner", 8),
    ("PICTURE_GALLERY", "Picture Gallery", 9),
    ("CONTACT_US", "Contact Us", 10),
]

# (code, section_code, title, sequence, allow_not_applicable, expected_content_type)
DISCLOSURE_ITEMS = [
    ("UGC-A-01", "ABOUT_HEI", "About us: Overview", 1, False, "rich_text"),
    ("UGC-A-02", "ABOUT_HEI", "Act and Statutes or MoA", 2, False, "document"),
    ("UGC-A-03", "ABOUT_HEI", "Institutional Development Plan", 3, False, "document"),
    ("UGC-A-04", "ABOUT_HEI", "Constituent Units / Affiliated Colleges / Affiliating University / Off-campus / Offshore / ODL Learning Support Centres", 4, True, "structured_record"),
    ("UGC-A-05", "ABOUT_HEI", "Accreditation / Ranking status: NAAC, NBA, NIRF", 5, True, "structured_record"),
    ("UGC-A-06", "ABOUT_HEI", "Recognition / Approval: 2(f), 12B, etc.", 6, True, "structured_record"),
    ("UGC-A-07", "ABOUT_HEI", "Annual Reports", 7, False, "document"),
    ("UGC-A-08", "ABOUT_HEI", "Annual Accounts including Balance Sheet, Income and Expenditure, Receipts and Payments, Audit Report", 8, False, "document"),
    ("UGC-A-09", "ABOUT_HEI", "Sponsoring body details, if any", 9, True, "mixed"),
    ("UGC-B-01", "ADMINISTRATION", "Chancellor profile with photograph and contact", 1, True, "structured_record"),
    ("UGC-B-02", "ADMINISTRATION", "Pro-Chancellor profile", 2, True, "structured_record"),
    ("UGC-B-03", "ADMINISTRATION", "Vice-Chancellor profile", 3, True, "structured_record"),
    ("UGC-B-04", "ADMINISTRATION", "Pro-Vice-Chancellor profile", 4, True, "structured_record"),
    ("UGC-B-05", "ADMINISTRATION", "Registrar profile", 5, True, "structured_record"),
    ("UGC-B-06", "ADMINISTRATION", "Principal profile", 6, True, "structured_record"),
    ("UGC-B-07", "ADMINISTRATION", "Finance Officer profile", 7, True, "structured_record"),
    ("UGC-B-08", "ADMINISTRATION", "Controller of Examination profile", 8, True, "structured_record"),
    ("UGC-B-09", "ADMINISTRATION", "Chief Vigilance Officer profile", 9, True, "structured_record"),
    ("UGC-B-10", "ADMINISTRATION", "Ombudsperson profile", 10, False, "structured_record"),
    ("UGC-B-11", "ADMINISTRATION", "Executive Council / Board of Governors / Board of Management / Academic Council / Board of Studies / Finance Committee composition", 11, True, "structured_record"),
    ("UGC-B-12", "ADMINISTRATION", "Internal Complaint Committee", 12, False, "structured_record"),
    ("UGC-B-13", "ADMINISTRATION", "Academic Leadership: Dean / HoD of Schools / Departments / Centres", 13, False, "structured_record"),
    ("UGC-C-01", "ACADEMICS", "Details of Academic Programs", 1, False, "structured_record"),
    ("UGC-C-02", "ACADEMICS", "Academic Calendar", 2, False, "document"),
    ("UGC-C-03", "ACADEMICS", "Statutes/Ordinances pertaining to Academics/Examinations", 3, False, "document"),
    ("UGC-C-04", "ACADEMICS", "Schools / Departments / Centres", 4, False, "structured_record"),
    ("UGC-C-05", "ACADEMICS", "Department/School/Centre-wise faculty/staff details with photographs", 5, False, "structured_record"),
    ("UGC-C-06", "ACADEMICS", "List of UGC-recognized ODL/Online programs, if any", 6, True, "structured_record"),
    ("UGC-C-07", "ACADEMICS", "Internal Quality Assurance Cell (IQAC)", 7, False, "mixed"),
    ("UGC-C-08", "ACADEMICS", "Library", 8, False, "rich_text"),
    ("UGC-C-09", "ACADEMICS", "Academic collaborations", 9, True, "structured_record"),
    ("UGC-D-01", "ADMISSIONS_AND_FEE", "Prospectus including fee structure for various programs", 1, False, "mixed"),
    ("UGC-D-02", "ADMISSIONS_AND_FEE", "Admission process and guidelines", 2, False, "rich_text"),
    ("UGC-D-03", "ADMISSIONS_AND_FEE", "Fee refund policy", 3, False, "rich_text"),
    ("UGC-E-01", "RESEARCH", "Research and Development Cell including research and consultancy projects, foreign collaboration, industry collaborations", 1, True, "mixed"),
    ("UGC-E-02", "RESEARCH", "Incubation Centre / Start-ups / Entrepreneurship Cell", 2, True, "mixed"),
    ("UGC-E-03", "RESEARCH", "Central facilities", 3, True, "structured_record"),
    ("UGC-F-01", "STUDENT_LIFE", "Sports facilities", 1, False, "rich_text"),
    ("UGC-F-02", "STUDENT_LIFE", "NCC/NSS details", 2, True, "structured_record"),
    ("UGC-F-03", "STUDENT_LIFE", "Hostel details", 3, True, "structured_record"),
    ("UGC-F-04", "STUDENT_LIFE", "Placement Cell and activities", 4, False, "mixed"),
    ("UGC-F-05", "STUDENT_LIFE", "Student Grievance Redressal Committee and Ombudsperson", 5, False, "mixed"),
    ("UGC-F-06", "STUDENT_LIFE", "Health facilities", 6, False, "structured_record"),
    ("UGC-F-07", "STUDENT_LIFE", "Internal Complaint Committee", 7, False, "structured_record"),
    ("UGC-F-08", "STUDENT_LIFE", "Anti-Ragging Cell", 8, False, "structured_record"),
    ("UGC-F-09", "STUDENT_LIFE", "Equal Opportunity Cell", 9, False, "structured_record"),
    ("UGC-F-10", "STUDENT_LIFE", "Socio-Economically Disadvantaged Groups Cell", 10, False, "structured_record"),
    ("UGC-F-11", "STUDENT_LIFE", "Facilities for differently-abled, e.g., barrier-free environment", 11, False, "mixed"),
    ("UGC-G-01", "ALUMNI", "Alumni Association with details", 1, True, "mixed"),
    ("UGC-H-01", "INFORMATION_CORNER", "RTI: CPIO and Appellate Authority details", 1, True, "contact"),
    ("UGC-H-02", "INFORMATION_CORNER", "Circulars and Notices", 2, False, "structured_record"),
    ("UGC-H-03", "INFORMATION_CORNER", "Announcements", 3, False, "structured_record"),
    ("UGC-H-04", "INFORMATION_CORNER", "Newsletters", 4, True, "document"),
    ("UGC-H-05", "INFORMATION_CORNER", "News, Recent Events and Achievements", 5, False, "structured_record"),
    ("UGC-H-06", "INFORMATION_CORNER", "Job openings", 6, True, "structured_record"),
    ("UGC-H-07", "INFORMATION_CORNER", "Reservation roster", 7, True, "document"),
    ("UGC-H-08", "INFORMATION_CORNER", "Study in India", 8, True, "rich_text"),
    ("UGC-H-09", "INFORMATION_CORNER", "International student admission procedure and facilities", 9, True, "rich_text"),
    ("UGC-I-01", "PICTURE_GALLERY", "Picture Gallery", 1, False, "gallery"),
    ("UGC-J-01", "CONTACT_US", "Phone number, official email ID, address, location map", 1, False, "contact"),
    ("UGC-J-02", "CONTACT_US", "Telephone Directory", 2, False, "structured_record"),
]

DEFAULT_DISCLOSURE_FRAMEWORK_CODE = "UGC-PUBLIC"

COMPLIANCE_FRAMEWORKS = [
    (
        "UGC-PUBLIC",
        "UGC Public Self-Disclosure",
        "UGC",
        "Mandatory public self-disclosure as mandated by the University Grants Commission.",
        "regulatory",
        "University Grants Commission",
        "https://www.ugc.gov.in/",
        "ugc_disclosure",
        "checklist_enabled",
        1,
        True,
    ),
]
