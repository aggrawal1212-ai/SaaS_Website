from __future__ import annotations

import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO, TextIOWrapper
from typing import Any, Iterable

from openpyxl import Workbook, load_workbook

from django.db import transaction
from django.template.defaultfilters import slugify
from django.utils import timezone
from django.core.validators import URLValidator, validate_email
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.audit.services import record as audit_record
from apps.committees.models import Committee, CommitteeMember
from apps.people.models import PeopleProfile
from apps.public_site.export_inventory import append_page_inventory_sheet
from apps.public_site.models import ContentStatus, PublicNavigationItem, PublicPage

from .import_lifecycle import (
    build_import_lifecycle_payload,
    record_import_mutation,
)
from .document_disclosure_import import (
    analyse_document_disclosure_rows,
    append_document_disclosure_export_sheets,
    append_document_disclosure_sample_sheets,
    document_disclosure_result_payload,
    import_document_disclosure_rows,
    read_document_disclosure_sheet,
    reset_document_disclosure_counters,
    validate_document_disclosure_references,
)
from .models import Department, FeeStructure, MasterDataColumn, MasterDataImportBatch, Program, RecordStatus

CANONICAL_FIELD_ALIASES = {
    "s.no.": "serial_number",
    "s no": "serial_number",
    "serial": "serial_number",
    "serial number": "serial_number",
    "department": "department_name",
    "departments": "department_name",
    "department name": "department_name",
    "school": "department_name",
    "school name": "department_name",
    "schools": "department_name",
    "centre": "department_name",
    "center": "department_name",
    "centres": "department_name",
    "centers": "department_name",
    "department/schools/centers": "department_name",
    "department/schools/centres": "department_name",
    "department code": "department_code",
    "dept code": "department_code",
    "school/faculty": "school_name",
    "faculty/school": "school_name",
    "faculty": "employee_name",
    "employee": "employee_name",
    "employee name": "employee_name",
    "name": "employee_name",
    "staff": "employee_name",
    "designation": "designation",
    "post": "designation",
    "email": "email",
    "e-mail": "email",
    "mobile": "mobile",
    "phone": "mobile",
    "teaching years": "teaching_years",
    "teaching experience": "teaching_years",
    "experience": "teaching_years",
    "employee code": "employee_code",
    "employee id": "employee_code",
    "staff code": "employee_code",
    "profile type": "profile_type",
    "employee category": "employee_category",
    "qualification": "qualification",
    "specialization": "specialization",
    "specialisation": "specialization",
    "research area": "research_area",
    "research areas": "research_area",
    "office room": "office_room",
    "room": "office_room",
    "profile url": "profile_url",
    "profile link": "profile_url",
    "photo url": "photo_url",
    "display order": "display_order",
    "order": "display_order",
    "program": "programme_name",
    "program name": "programme_name",
    "programme": "programme_name",
    "programme name": "programme_name",
    "course": "programme_name",
    "course name": "programme_name",
    "program code": "programme_code",
    "programme code": "programme_code",
    "course code": "programme_code",
    "level": "programme_level",
    "programme level": "programme_level",
    "program level": "programme_level",
    "duration": "programme_duration",
    "duration text": "programme_duration",
    "programme duration": "programme_duration",
    "mode": "programme_mode",
    "programme mode": "programme_mode",
    "academic year": "academic_year",
    "fee head": "fee_head",
    "fee component": "fee_head",
    "component": "fee_head",
    "amount": "amount_inr",
    "amount inr": "amount_inr",
    "fee amount": "amount_inr",
    "notes": "notes",
    "committee": "committee_name",
    "committee name": "committee_name",
    "committee/cell name": "committee_name",
    "committee cell name": "committee_name",
    "cell name": "committee_name",
    "committee code": "committee_code",
    "cell code": "committee_code",
    "committee type": "committee_type",
    "committee category": "committee_type",
    "member name": "member_name",
    "convener name": "member_name",
    "member role": "member_role",
    "role in committee": "member_role",
    "convener role": "member_role",
    "member email": "member_email",
    "convener email": "member_email",
    "member employee code": "member_employee_code",
    "member code": "member_employee_code",
    "sequence": "sequence",
    "facility": "facility_name",
    "facility name": "facility_name",
    "facility code": "facility_code",
    "facility category": "facility_category",
    "category": "facility_category",
    "facility type": "facility_category",
    "location": "location",
    "contact person": "contact_person",
    "contact email": "contact_email",
    "contact phone": "contact_phone",
    "visibility": "visibility",
    "public visibility": "visibility",
}

DEFAULT_MASTER_DATA_COLUMN_DEFINITIONS = [
    {
        "column_key": "serial-number",
        "label": "S.No.",
        "canonical_field": "serial_number",
        "target_entity": MasterDataColumn.TargetEntity.METADATA,
        "data_type": MasterDataColumn.DataType.NUMBER,
        "is_required": False,
        "is_system": True,
        "sequence": 10,
        "help_text": "Serial number for the row. It is used only for reference in preview and errors.",
        "sample_value": "1",
        "aliases": ["Serial", "Serial Number", "S No"],
    },
    {
        "column_key": "department-name",
        "label": "Department/Schools/centers",
        "canonical_field": "department_name",
        "target_entity": MasterDataColumn.TargetEntity.DEPARTMENT,
        "data_type": MasterDataColumn.DataType.TEXT,
        "is_required": True,
        "is_system": True,
        "sequence": 20,
        "help_text": "Name of the department, school, faculty, centre, cell, or office section.",
        "sample_value": "Department of Physics",
        "aliases": ["Department", "School", "Centre", "Center", "Department Name"],
    },
    {
        "column_key": "employee-name",
        "label": "Employee",
        "canonical_field": "employee_name",
        "target_entity": MasterDataColumn.TargetEntity.PERSON,
        "data_type": MasterDataColumn.DataType.TEXT,
        "is_required": False,
        "is_system": True,
        "sequence": 30,
        "help_text": "Faculty, officer, staff, or employee name. Leave blank if the row is only for a department.",
        "sample_value": "Dr. A. Kumar",
        "aliases": ["Employee Name", "Faculty", "Staff", "Name"],
    },
    {
        "column_key": "designation",
        "label": "Designation",
        "canonical_field": "designation",
        "target_entity": MasterDataColumn.TargetEntity.PERSON,
        "data_type": MasterDataColumn.DataType.TEXT,
        "is_required": False,
        "is_system": True,
        "sequence": 40,
        "help_text": "Designation such as Professor, Head, Registrar, Librarian, Assistant, or Lab Technician.",
        "sample_value": "Professor and Head",
        "aliases": ["Post"],
    },
    {
        "column_key": "email",
        "label": "Email",
        "canonical_field": "email",
        "target_entity": MasterDataColumn.TargetEntity.PERSON,
        "data_type": MasterDataColumn.DataType.EMAIL,
        "is_required": False,
        "is_system": True,
        "sequence": 50,
        "help_text": "Public email address of the person or section.",
        "sample_value": "physics.head@example.edu",
        "aliases": ["E-mail"],
    },
    {
        "column_key": "mobile",
        "label": "Mobile",
        "canonical_field": "mobile",
        "target_entity": MasterDataColumn.TargetEntity.PERSON,
        "data_type": MasterDataColumn.DataType.PHONE,
        "is_required": False,
        "is_system": True,
        "sequence": 60,
        "help_text": "Public contact number, if the institution wants it visible.",
        "sample_value": "9876543210",
        "aliases": ["Phone", "Contact"],
    },
    {
        "column_key": "teaching-years",
        "label": "Teaching Years",
        "canonical_field": "teaching_years",
        "target_entity": MasterDataColumn.TargetEntity.PERSON,
        "data_type": MasterDataColumn.DataType.NUMBER,
        "is_required": False,
        "is_system": True,
        "sequence": 70,
        "help_text": "Teaching experience in years. Decimal values are allowed, for example 12.5.",
        "sample_value": "14",
        "aliases": ["Teaching Experience", "Experience"],
    },
    {
        "column_key": "employee-code",
        "label": "Employee code",
        "canonical_field": "employee_code",
        "target_entity": MasterDataColumn.TargetEntity.PERSON,
        "data_type": MasterDataColumn.DataType.TEXT,
        "is_required": False,
        "is_system": True,
        "sequence": 80,
        "help_text": "Stable employee code. This is the safest way to update existing people on future uploads.",
        "sample_value": "PHY001",
        "aliases": ["Employee ID", "Staff Code"],
    },
]

OPTIONAL_COLUMN_SUGGESTIONS = [
    {"label": "Department Code", "canonical_field": "department_code", "target_entity": "department", "data_type": "text", "sample_value": "PHY", "help_text": "Short department code used in listings and generated pages."},
    {"label": "School/Faculty", "canonical_field": "school_name", "target_entity": "department", "data_type": "text", "sample_value": "School of Physical Sciences", "help_text": "Parent school or faculty name where applicable."},
    {"label": "Department Type", "canonical_field": "department_type", "target_entity": "department", "data_type": "text", "sample_value": "Teaching Department", "help_text": "Department, School, Centre, Cell, Office, Library, Laboratory, etc."},
    {"label": "Department Overview", "canonical_field": "department_overview", "target_entity": "department", "data_type": "long_text", "sample_value": "The department offers UG and PG teaching with active research in materials science.", "help_text": "Overview shown on generated department pages."},
    {"label": "Department Email", "canonical_field": "department_email", "target_entity": "department", "data_type": "email", "sample_value": "physics@example.edu", "help_text": "Department-level public email."},
    {"label": "Department Phone", "canonical_field": "department_phone", "target_entity": "department", "data_type": "phone", "sample_value": "07682-123456", "help_text": "Department-level public phone."},
    {"label": "Employee Category", "canonical_field": "employee_category", "target_entity": "person", "data_type": "text", "sample_value": "Teaching", "help_text": "Teaching, Non-teaching, Technical, Administration, Library, etc."},
    {"label": "Profile Type", "canonical_field": "profile_type", "target_entity": "person", "data_type": "text", "sample_value": "Faculty", "help_text": "Faculty, Staff, Officer, Administration, Committee Member, Other."},
    {"label": "Qualification", "canonical_field": "qualification", "target_entity": "person", "data_type": "text", "sample_value": "Ph.D.", "help_text": "Highest qualification or qualification summary."},
    {"label": "Specialization", "canonical_field": "specialization", "target_entity": "person", "data_type": "long_text", "sample_value": "Condensed matter physics", "help_text": "Academic specialization or work area."},
    {"label": "Research Area", "canonical_field": "research_area", "target_entity": "person", "data_type": "long_text", "sample_value": "Photovoltaic materials", "help_text": "Research area shown on faculty profile lists."},
    {"label": "Teaching Subjects", "canonical_field": "teaching_subjects", "target_entity": "person", "data_type": "long_text", "sample_value": "Quantum Mechanics; Electromagnetism", "help_text": "Subjects or courses normally taught."},
    {"label": "Office Room", "canonical_field": "office_room", "target_entity": "person", "data_type": "text", "sample_value": "Science Block 204", "help_text": "Office or room number."},
    {"label": "Profile URL", "canonical_field": "profile_url", "target_entity": "person", "data_type": "url", "sample_value": "https://example.edu/physics/a-kumar", "help_text": "Existing external profile URL, if any."},
    {"label": "Photo URL", "canonical_field": "photo_url", "target_entity": "person", "data_type": "url", "sample_value": "https://example.edu/media/a-kumar.jpg", "help_text": "Public photo URL for future rendering workflows."},
    {"label": "ORCID", "canonical_field": "orcid", "target_entity": "person", "data_type": "text", "sample_value": "0000-0000-0000-0000", "help_text": "Researcher ORCID identifier."},
    {"label": "Google Scholar URL", "canonical_field": "google_scholar_url", "target_entity": "person", "data_type": "url", "sample_value": "https://scholar.google.com/", "help_text": "Research profile link."},
    {"label": "Joining Year", "canonical_field": "joining_year", "target_entity": "person", "data_type": "number", "sample_value": "2012", "help_text": "Joining year where the university wants to disclose it."},
    {"label": "Display Order", "canonical_field": "display_order", "target_entity": "both", "data_type": "number", "sample_value": "1", "help_text": "Manual display order for generated directory pages."},
]

# Backward compatible names used by older tests and views.
MASTER_DATA_COLUMNS = [item["label"] for item in DEFAULT_MASTER_DATA_COLUMN_DEFINITIONS]
MASTER_DATA_SAMPLE_ROWS = []


PROGRAMME_SHEET_TITLES = {"programmes", "programs", "courses", "academic programmes", "academic programs"}
FEE_STRUCTURE_SHEET_TITLES = {"fee structures", "fees", "fee", "programme fees", "program fees"}
COMMITTEE_SHEET_TITLES = {"committees and cells", "committees", "cells", "committees/cells", "statutory committees"}
FACILITY_SHEET_TITLES = {"facilities", "central facilities", "infrastructure", "facility"}
HELPER_SHEET_TITLES = {"instructions", "readme", "help"}

PROGRAMME_HEADERS = [
    "Department Code",
    "Department/Schools/centers",
    "Programme Name",
    "Programme Code",
    "Level",
    "Duration",
    "Mode",
    "Status",
]

FEE_STRUCTURE_HEADERS = [
    "Programme Code",
    "Academic Year",
    "Fee Head",
    "Amount INR",
    "Notes",
]

PROGRAMME_SAMPLE_ROWS = [
    {
        "Department Code": "PHY",
        "Department/Schools/centers": "Department of Physics",
        "Programme Name": "B.Sc. Physics",
        "Programme Code": "BSC-PHY",
        "Level": "UG",
        "Duration": "3 Years",
        "Mode": "Regular",
        "Status": "Active",
    },
    {
        "Department Code": "CHEM",
        "Department/Schools/centers": "Department of Chemistry",
        "Programme Name": "M.Sc. Chemistry",
        "Programme Code": "MSC-CHEM",
        "Level": "PG",
        "Duration": "2 Years",
        "Mode": "Regular",
        "Status": "Active",
    },
]

FEE_STRUCTURE_SAMPLE_ROWS = [
    {
        "Programme Code": "BSC-PHY",
        "Academic Year": "2026-27",
        "Fee Head": "Tuition Fee",
        "Amount INR": "12000",
        "Notes": "Annual fee component",
    },
    {
        "Programme Code": "BSC-PHY",
        "Academic Year": "2026-27",
        "Fee Head": "Laboratory Fee",
        "Amount INR": "3000",
        "Notes": "Annual fee component",
    },
]

COMMITTEE_HEADERS = [
    "Committee Code",
    "Committee/Cell Name",
    "Committee Type",
    "Description",
    "Member Name",
    "Member Role",
    "Member Email",
    "Member Employee Code",
    "Sequence",
    "Status",
]

FACILITY_HEADERS = [
    "Facility Code",
    "Facility Name",
    "Facility Category",
    "Description",
    "Location",
    "Contact Person",
    "Contact Email",
    "Contact Phone",
    "Status",
]

COMMITTEE_SAMPLE_ROWS = [
    {
        "Committee Code": "IQAC",
        "Committee/Cell Name": "Internal Quality Assurance Cell",
        "Committee Type": "IQAC",
        "Description": "Quality assurance and accreditation coordination committee.",
        "Member Name": "Dr. A. Kumar",
        "Member Role": "Coordinator",
        "Member Email": "iqac@example.edu",
        "Member Employee Code": "IQAC001",
        "Sequence": "1",
        "Status": "Active",
    },
    {
        "Committee Code": "ICC",
        "Committee/Cell Name": "Internal Complaints Committee",
        "Committee Type": "ICC",
        "Description": "Statutory internal complaints committee.",
        "Member Name": "Dr. B. Sharma",
        "Member Role": "Convener",
        "Member Email": "icc@example.edu",
        "Member Employee Code": "ICC001",
        "Sequence": "1",
        "Status": "Active",
    },
]

FACILITY_SAMPLE_ROWS = [
    {
        "Facility Code": "LIB",
        "Facility Name": "Central Library",
        "Facility Category": "Library",
        "Description": "Central library with reading room and digital resources.",
        "Location": "Academic Block",
        "Contact Person": "Librarian",
        "Contact Email": "library@example.edu",
        "Contact Phone": "07682-123456",
        "Status": "Published",
    },
    {
        "Facility Code": "SPORTS",
        "Facility Name": "Sports Complex",
        "Facility Category": "Sports",
        "Description": "Indoor and outdoor sports facilities for students.",
        "Location": "Sports Ground",
        "Contact Person": "Sports Officer",
        "Contact Email": "sports@example.edu",
        "Contact Phone": "07682-123457",
        "Status": "Draft",
    },
]


@dataclass
class ParsedMasterDataRow:
    row_number: int
    fields: dict[str, str]
    extra_data: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Master Data"

    @property
    def department_name(self) -> str:
        return _clean(self.fields.get("department_name"))

    @property
    def employee_name(self) -> str:
        return _clean(self.fields.get("employee_name"))


@dataclass
class ParsedProgrammeRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Programmes"

    @property
    def department_name(self) -> str:
        return _clean(self.fields.get("department_name"))

    @property
    def department_code(self) -> str:
        return _clean(self.fields.get("department_code"))

    @property
    def programme_name(self) -> str:
        return _clean(self.fields.get("programme_name"))

    @property
    def programme_code(self) -> str:
        return _clean(self.fields.get("programme_code"))


@dataclass
class ParsedFeeStructureRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Fee Structures"

    @property
    def programme_code(self) -> str:
        return _clean(self.fields.get("programme_code"))

    @property
    def academic_year(self) -> str:
        return _clean(self.fields.get("academic_year"))

    @property
    def fee_head(self) -> str:
        return _clean(self.fields.get("fee_head"))

    @property
    def amount_inr(self) -> str:
        return _clean(self.fields.get("amount_inr"))


@dataclass
class ParsedCommitteeRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Committees and Cells"

    @property
    def committee_name(self) -> str:
        return _clean(self.fields.get("committee_name"))

    @property
    def committee_code(self) -> str:
        return _clean(self.fields.get("committee_code"))

    @property
    def member_name(self) -> str:
        return _clean(self.fields.get("member_name"))


@dataclass
class ParsedFacilityRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Facilities"

    @property
    def facility_name(self) -> str:
        return _clean(self.fields.get("facility_name"))

    @property
    def facility_code(self) -> str:
        return _clean(self.fields.get("facility_code"))


@dataclass
class MasterDataImportResult:
    rows_seen: int = 0
    rows_imported: int = 0
    rows_ready: int = 0
    departments_created: int = 0
    departments_updated: int = 0
    people_created: int = 0
    people_updated: int = 0
    pages_created: int = 0
    pages_updated: int = 0
    programmes_created: int = 0
    programmes_updated: int = 0
    fee_structures_created: int = 0
    fee_structures_updated: int = 0
    committees_created: int = 0
    committees_updated: int = 0
    committee_members_created: int = 0
    committee_members_updated: int = 0
    facilities_created: int = 0
    facilities_updated: int = 0
    skipped_rows: list[dict[str, str]] = field(default_factory=list)
    warnings: list[dict[str, str]] = field(default_factory=list)
    validation_errors: list[dict[str, str]] = field(default_factory=list)
    columns_seen: list[str] = field(default_factory=list)
    preview_rows: list[dict[str, str]] = field(default_factory=list)
    is_preview: bool = False
    source_format: str = "csv"
    import_batch_id: str = ""
    programme_rows: list[ParsedProgrammeRow] = field(default_factory=list, repr=False)
    fee_structure_rows: list[ParsedFeeStructureRow] = field(default_factory=list, repr=False)
    committee_rows: list[ParsedCommitteeRow] = field(default_factory=list, repr=False)
    facility_rows: list[ParsedFacilityRow] = field(default_factory=list, repr=False)
    mutation_log: list[dict[str, Any]] = field(default_factory=list, repr=False)
    reconciliation: dict[str, Any] = field(default_factory=dict, repr=False)

    def as_dict(self):
        return {
            "rows_seen": self.rows_seen,
            "rows_imported": self.rows_imported,
            "rows_ready": self.rows_ready,
            "departments_created": self.departments_created,
            "departments_updated": self.departments_updated,
            "people_created": self.people_created,
            "people_updated": self.people_updated,
            "pages_created": self.pages_created,
            "pages_updated": self.pages_updated,
            "programmes_created": self.programmes_created,
            "programmes_updated": self.programmes_updated,
            "fee_structures_created": self.fee_structures_created,
            "fee_structures_updated": self.fee_structures_updated,
            "committees_created": self.committees_created,
            "committees_updated": self.committees_updated,
            "committee_members_created": self.committee_members_created,
            "committee_members_updated": self.committee_members_updated,
            "facilities_created": self.facilities_created,
            "facilities_updated": self.facilities_updated,
            **document_disclosure_result_payload(self),
            **build_import_lifecycle_payload(self),
            "skipped_rows": self.skipped_rows,
            "warnings": self.warnings,
            "validation_errors": self.validation_errors,
            "columns_seen": self.columns_seen,
            "preview_rows": self.preview_rows,
            "is_preview": self.is_preview,
            "source_format": self.source_format,
            "import_batch_id": self.import_batch_id,
        }


def ensure_default_master_data_columns(tenant) -> None:
    existing = set(MasterDataColumn.objects.for_tenant(tenant).values_list("column_key", flat=True))
    for definition in DEFAULT_MASTER_DATA_COLUMN_DEFINITIONS:
        if definition["column_key"] in existing:
            continue
        MasterDataColumn.objects.create(tenant=tenant, is_active=True, **definition)


def reset_master_data_columns(tenant) -> None:
    MasterDataColumn.objects.for_tenant(tenant).filter(is_system=True).delete()
    for definition in DEFAULT_MASTER_DATA_COLUMN_DEFINITIONS:
        MasterDataColumn.objects.create(tenant=tenant, is_active=True, **definition)


def get_master_data_columns(tenant, *, include_inactive: bool = False):
    ensure_default_master_data_columns(tenant)
    qs = MasterDataColumn.objects.for_tenant(tenant).order_by("sequence", "label")
    if not include_inactive:
        qs = qs.filter(is_active=True)
    return list(qs)


def serialise_master_data_column(column: MasterDataColumn) -> dict[str, Any]:
    return {
        "id": str(column.id),
        "column_key": column.column_key,
        "label": column.label,
        "canonical_field": column.canonical_field,
        "target_entity": column.target_entity,
        "data_type": column.data_type,
        "is_required": column.is_required,
        "is_system": column.is_system,
        "is_active": column.is_active,
        "sequence": column.sequence,
        "help_text": column.help_text,
        "sample_value": column.sample_value,
        "aliases": column.aliases or [],
    }


def master_data_schema_payload(tenant) -> dict[str, Any]:
    columns = get_master_data_columns(tenant, include_inactive=True)
    active_columns = [column for column in columns if column.is_active]
    sample_rows = _sample_rows(active_columns)
    return {
        "columns": [serialise_master_data_column(column) for column in columns],
        "active_column_labels": [column.label for column in active_columns],
        "required_columns": [column.label for column in active_columns if column.is_required],
        "recommended_columns": MASTER_DATA_COLUMNS,
        "sample_rows": sample_rows,
        "optional_column_suggestions": OPTIONAL_COLUMN_SUGGESTIONS,
        "preview_rules": [
            "First configure the columns, then download the sample sheet. The uploaded file should keep the same column headers.",
            "Department/Schools/centers is required. Each unique value creates or updates one department, school, centre, cell, or office section.",
            "When Employee is filled, the row creates or updates one faculty/staff/officer profile under that department.",
            "Employee code is used first for updates; email is used second; name + department is used third.",
            "Custom columns are preserved in extra data and can later be shown on department or faculty pages.",
            "Use Preview before Import. Preview does not change database records.",
            "Generated department pages remain draft unless the Publish option is selected.",
            "The Excel workbook may also include Programmes and Fee Structures sheets for broader academic master data.",
            "Programmes can reference departments by Department Code or Department/Schools/centers.",
            "Fee Structures can reference programmes by Programme Code and can include multiple fee components per programme/year.",
            "Committees and Cells can create/update statutory committees and attach convener/member rows.",
            "Facilities can create/update central facility public pages such as library, sports complex, laboratories, hostels, or instrumentation centres.",
            "Document Categories and Documents can create/update tenant-owned document metadata without uploading binary files through Excel.",
            "Disclosure Items and Disclosure Attachments can create draft disclosure content and map tenant-owned documents; publication still requires the disclosure workflow.",
            "Private or restricted document URLs are never exported. Public exposure remains controlled by document visibility and disclosure publication state.",
        ],
    }


def master_data_template_payload(extra_columns: Iterable[str] | None = None, *, tenant=None) -> dict:
    if tenant is not None:
        payload = master_data_schema_payload(tenant)
        if extra_columns:
            labels = set(payload["active_column_labels"])
            for item in extra_columns:
                item = str(item).strip()
                if item and item not in labels:
                    payload["active_column_labels"].append(item)
            payload["sample_rows"] = _sample_rows_from_labels(payload["active_column_labels"])
        return {
            "columns": payload["active_column_labels"],
            "required_columns": payload["required_columns"],
            "recommended_columns": payload["recommended_columns"],
            "sample_rows": payload["sample_rows"],
            "preview_rules": payload["preview_rules"],
        }
    columns = _merge_columns(extra_columns or [])
    return {
        "columns": columns,
        "required_columns": ["Department/Schools/centers"],
        "recommended_columns": MASTER_DATA_COLUMNS,
        "sample_rows": _sample_rows_from_labels(columns),
        "preview_rules": [
            "One department record is created for every unique Department/Schools/centers value.",
            "One faculty/staff profile is created when Employee is filled.",
            "Employee code is used to update an existing profile; otherwise email is used; otherwise employee name + department is used.",
            "Additional uploaded columns are preserved in extra_data so each university can keep its own format.",
            "When page generation is enabled, a public department page is created or updated for every imported department.",
        ],
    }


def sample_csv_text(extra_columns: Iterable[str] | None = None, *, tenant=None) -> str:
    labels, rows = _master_data_sample_labels_and_rows(extra_columns, tenant=tenant)
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=labels, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return output.getvalue()


def sample_xlsx_bytes(extra_columns: Iterable[str] | None = None, *, tenant=None) -> bytes:
    labels, rows = _master_data_sample_labels_and_rows(extra_columns, tenant=tenant)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Departments and People"
    sheet.append(labels)
    for row in rows:
        sheet.append([row.get(label, "") for label in labels])
    for index, label in enumerate(labels, start=1):
        width = max(14, min(36, len(str(label)) + 4))
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = width

    _append_workbook_sheet(workbook, "Programmes", PROGRAMME_HEADERS, PROGRAMME_SAMPLE_ROWS)
    _append_workbook_sheet(workbook, "Fee Structures", FEE_STRUCTURE_HEADERS, FEE_STRUCTURE_SAMPLE_ROWS)
    _append_workbook_sheet(workbook, "Committees and Cells", COMMITTEE_HEADERS, COMMITTEE_SAMPLE_ROWS)
    _append_workbook_sheet(workbook, "Facilities", FACILITY_HEADERS, FACILITY_SAMPLE_ROWS)
    append_document_disclosure_sample_sheets(workbook)

    readme = workbook.create_sheet("Instructions")
    readme.append(["Instruction", "Details"])
    for rule in master_data_template_payload(tenant=tenant).get("preview_rules", []):
        readme.append(["Rule", rule])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def export_master_data_xlsx(tenant) -> bytes:
    """Export current departments and people as a workbook usable for review/editing."""
    columns = get_master_data_columns(tenant)
    labels = [column.label for column in columns]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Departments and People"
    sheet.append(labels)

    departments = Department.objects.for_tenant(tenant).order_by("name")
    for department in departments:
        people = list(PeopleProfile.objects.for_tenant(tenant).filter(department=department).order_by("full_name"))
        if people:
            for person in people:
                sheet.append(_export_row_for_department_person(labels, department, person))
        else:
            sheet.append(_export_row_for_department_person(labels, department, None))

    for index, label in enumerate(labels, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = max(14, min(40, len(str(label)) + 4))

    _append_programmes_export_sheet(workbook, tenant)
    _append_fee_structures_export_sheet(workbook, tenant)
    _append_committees_export_sheet(workbook, tenant)
    _append_facilities_export_sheet(workbook, tenant)
    append_document_disclosure_export_sheets(workbook, tenant)
    append_page_inventory_sheet(workbook, tenant)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def preview_master_data_csv(tenant, uploaded_file, *, generate_pages: bool = True, actor=None) -> MasterDataImportResult:
    return preview_master_data_file(tenant, uploaded_file, generate_pages=generate_pages, actor=actor)


def preview_master_data_file(tenant, uploaded_file, *, generate_pages: bool = True, actor=None) -> MasterDataImportResult:
    parsed_rows, result = _read_master_data_rows(tenant, uploaded_file)
    result.is_preview = True
    _analyse_rows(tenant, parsed_rows, result, generate_pages=generate_pages)
    _save_master_data_import_batch(tenant, result, uploaded_file, actor=actor, generate_pages=generate_pages, publish_pages=False, dry_run=True)
    return result


@transaction.atomic
def import_master_data_csv(tenant, uploaded_file, *, generate_pages: bool = True, publish_pages: bool = False, actor=None) -> MasterDataImportResult:
    return import_master_data_file(tenant, uploaded_file, generate_pages=generate_pages, publish_pages=publish_pages, actor=actor)


@transaction.atomic
def import_master_data_file(tenant, uploaded_file, *, generate_pages: bool = True, publish_pages: bool = False, actor=None) -> MasterDataImportResult:
    parsed_rows, result = _read_master_data_rows(tenant, uploaded_file)
    _analyse_rows(tenant, parsed_rows, result, generate_pages=generate_pages)

    if result.validation_errors and result.rows_ready == 0:
        _save_master_data_import_batch(tenant, result, uploaded_file, actor=actor, generate_pages=generate_pages, publish_pages=publish_pages, dry_run=False, status=MasterDataImportBatch.Status.FAILED)
        return result

    for parsed in parsed_rows:
        if not parsed.department_name:
            continue
        department, department_created = _upsert_department(tenant, parsed)
        if department_created:
            result.departments_created += 1
        else:
            result.departments_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="academics.department",
            obj=department,
            action="created" if department_created else "updated",
            display=department.name,
            lookup={"slug": department.slug, "code": department.code},
        )

        if parsed.employee_name:
            person, person_created = _upsert_person(tenant, department, parsed)
            if person_created:
                result.people_created += 1
            else:
                result.people_updated += 1
            record_import_mutation(
                result,
                sheet=parsed.sheet_name,
                model_label="people.profile",
                obj=person,
                action="created" if person_created else "updated",
                display=person.full_name,
                lookup={"employee_code": person.employee_code, "email": person.email},
            )

        if generate_pages:
            page, page_created = _upsert_department_page(tenant, department, actor=actor, publish=publish_pages)
            if page_created:
                result.pages_created += 1
            else:
                result.pages_updated += 1
            record_import_mutation(
                result,
                sheet=parsed.sheet_name,
                model_label="public_site.page",
                obj=page,
                action="created" if page_created else "updated",
                display=page.title,
                lookup={"slug": page.slug, "page_type_key": page.page_type_key},
            )

        result.rows_imported += 1

    for parsed in result.programme_rows:
        programme, created = _upsert_programme(tenant, parsed)
        if created:
            result.programmes_created += 1
        else:
            result.programmes_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="academics.program",
            obj=programme,
            action="created" if created else "updated",
            display=programme.name,
            lookup={"code": programme.code},
        )
        result.rows_imported += 1

    imported_fee_keys: set[tuple[str, str]] = set()
    for parsed in result.fee_structure_rows:
        fee_key = (_normalise_header(parsed.programme_code), parsed.academic_year)
        if fee_key in imported_fee_keys:
            continue
        imported_fee_keys.add(fee_key)
        setattr(parsed, "_all_fee_rows", result.fee_structure_rows)
        fee_structure, created = _upsert_fee_structure(tenant, parsed)
        if created:
            result.fee_structures_created += 1
        else:
            result.fee_structures_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="academics.fee_structure",
            obj=fee_structure,
            action="created" if created else "updated",
            display=f"{fee_structure.program.code} {fee_structure.academic_year}",
            lookup={"programme_code": fee_structure.program.code, "academic_year": fee_structure.academic_year},
        )
        result.rows_imported += 1

    for parsed in result.committee_rows:
        committee, committee_created = _upsert_committee(tenant, parsed)
        if committee_created:
            result.committees_created += 1
        else:
            result.committees_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="committees.committee",
            obj=committee,
            action="created" if committee_created else "updated",
            display=committee.name,
            lookup={"code": committee.code},
        )
        if parsed.member_name:
            member, member_created = _upsert_committee_member(tenant, committee, parsed)
            if member_created:
                result.committee_members_created += 1
            else:
                result.committee_members_updated += 1
            record_import_mutation(
                result,
                sheet=parsed.sheet_name,
                model_label="committees.member",
                obj=member,
                action="created" if member_created else "updated",
                display=f"{member.person.full_name} — {committee.name}",
                lookup={"committee_code": committee.code, "person_id": str(member.person_id)},
            )
        result.rows_imported += 1

    for parsed in result.facility_rows:
        page, created = _upsert_facility_page(tenant, parsed, actor=actor)
        if created:
            result.facilities_created += 1
        else:
            result.facilities_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="public_site.page",
            obj=page,
            action="created" if created else "updated",
            display=page.title,
            lookup={"slug": page.slug, "page_type_key": page.page_type_key},
        )
        result.rows_imported += 1

    import_document_disclosure_rows(tenant, result, actor=actor)

    final_status = MasterDataImportBatch.Status.FAILED if result.validation_errors and result.rows_imported == 0 else None
    _save_master_data_import_batch(tenant, result, uploaded_file, actor=actor, generate_pages=generate_pages, publish_pages=publish_pages, dry_run=False, status=final_status)
    return result



def _master_data_sample_labels_and_rows(extra_columns: Iterable[str] | None = None, *, tenant=None) -> tuple[list[str], list[dict[str, str]]]:
    if tenant is not None:
        columns = get_master_data_columns(tenant)
        labels = [column.label for column in columns]
        if extra_columns:
            for item in extra_columns:
                item = str(item).strip()
                if item and item not in labels:
                    labels.append(item)
            rows = _sample_rows_from_labels(labels)
        else:
            rows = _sample_rows(columns)
        return labels, rows
    labels = _merge_columns(extra_columns or [])
    return labels, _sample_rows_from_labels(labels)


def _export_row_for_department_person(labels: list[str], department: Department, person: PeopleProfile | None) -> list[str]:
    department_extra = department.extra_data or {}
    person_extra = person.extra_data if person is not None and person.extra_data else {}
    values = {
        "serial_number": "",
        "department_name": department.name,
        "department_code": department.code,
        "department_overview": department.description,
        "school_name": department_extra.get("school_name", ""),
        "department_type": department_extra.get("department_type", ""),
        "department_email": department_extra.get("department_email", ""),
        "department_phone": department_extra.get("department_phone", ""),
        "employee_name": person.full_name if person else "",
        "designation": person.designation if person else "",
        "email": person.email if person else "",
        "mobile": person.phone if person else "",
        "teaching_years": str(person.teaching_years) if person and person.teaching_years is not None else "",
        "employee_code": person.employee_code if person else "",
        "profile_type": person.profile_type if person else "",
    }
    for key, value in department_extra.items():
        values.setdefault(key, value)
    for key, value in person_extra.items():
        values.setdefault(key, value)

    exported: list[str] = []
    for label in labels:
        canonical = CANONICAL_FIELD_ALIASES.get(_normalise_header(label), "extra")
        exported.append(str(values.get(canonical, values.get(label, "")) or ""))
    return exported


def _save_master_data_import_batch(tenant, result: MasterDataImportResult, uploaded_file, *, actor=None, generate_pages=True, publish_pages=False, dry_run=True, status=None) -> MasterDataImportBatch:
    payload = result.as_dict()
    batch = MasterDataImportBatch.objects.create(
        tenant=tenant,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        source_format=result.source_format,
        original_filename=getattr(uploaded_file, "name", "")[:255],
        mode=MasterDataImportBatch.Mode.PREVIEW if dry_run else MasterDataImportBatch.Mode.IMPORT,
        status=status or MasterDataImportBatch.Status.COMPLETED,
        dry_run=dry_run,
        generate_pages=generate_pages,
        publish_pages=publish_pages,
        rows_seen=result.rows_seen,
        rows_ready=result.rows_ready,
        rows_imported=result.rows_imported,
        departments_created=result.departments_created,
        departments_updated=result.departments_updated,
        people_created=result.people_created,
        people_updated=result.people_updated,
        pages_created=result.pages_created,
        pages_updated=result.pages_updated,
        columns_seen=result.columns_seen,
        validation_errors=result.validation_errors,
        skipped_rows=result.skipped_rows,
        warnings=result.warnings,
        preview_rows=result.preview_rows,
        report=payload,
    )
    result.import_batch_id = str(batch.id)
    batch.report = result.as_dict()
    batch.save(update_fields=["report", "updated_at"])
    audit_record("master_data.previewed" if dry_run else "master_data.imported", tenant=tenant, actor=actor, obj=batch, after=batch.report)
    return batch

def _merge_columns(extra_columns: Iterable[str]) -> list[str]:
    columns = list(MASTER_DATA_COLUMNS)
    for item in extra_columns:
        item = str(item).strip()
        if item and item not in columns:
            columns.append(item)
    return columns


def _sample_rows(columns: list[MasterDataColumn]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    base_values = [
        {
            "serial_number": "1",
            "department_name": "Department of Physics",
            "department_code": "PHY",
            "department_type": "Teaching Department",
            "department_overview": "The department offers undergraduate and postgraduate teaching with research activity in materials science.",
            "school_name": "School of Physical Sciences",
            "employee_name": "Dr. A. Kumar",
            "designation": "Professor and Head",
            "email": "physics.head@example.edu",
            "mobile": "9876543210",
            "teaching_years": "14",
            "employee_code": "PHY001",
            "employee_category": "Teaching",
            "profile_type": "Faculty",
            "qualification": "Ph.D.",
            "specialization": "Condensed matter physics",
            "research_area": "Photovoltaic materials",
            "office_room": "Science Block 204",
            "profile_url": "https://example.edu/physics/a-kumar",
            "photo_url": "https://example.edu/media/a-kumar.jpg",
            "display_order": "1",
        },
        {
            "serial_number": "2",
            "department_name": "Department of Chemistry",
            "department_code": "CHEM",
            "department_type": "Teaching Department",
            "department_overview": "The department supports teaching and laboratory work for science programmes.",
            "school_name": "School of Chemical Sciences",
            "employee_name": "Dr. B. Sharma",
            "designation": "Associate Professor",
            "email": "chemistry@example.edu",
            "mobile": "9876543211",
            "teaching_years": "10",
            "employee_code": "CHEM002",
            "employee_category": "Teaching",
            "profile_type": "Faculty",
            "qualification": "Ph.D.",
            "specialization": "Organic chemistry",
            "research_area": "Green synthesis",
            "office_room": "Science Block 108",
            "profile_url": "https://example.edu/chemistry/b-sharma",
            "photo_url": "",
            "display_order": "2",
        },
    ]
    for base in base_values:
        row = {}
        for column in columns:
            row[column.label] = column.sample_value or base.get(column.canonical_field, "")
        rows.append(row)
    return rows


def _sample_rows_from_labels(labels: list[str]) -> list[dict[str, str]]:
    fake_columns = []
    for index, label in enumerate(labels, start=1):
        canonical = CANONICAL_FIELD_ALIASES.get(_normalise_header(label), "extra")
        fake_columns.append(type("FakeColumn", (), {"label": label, "canonical_field": canonical, "sample_value": "", "sequence": index})())
    return _sample_rows(fake_columns)  # type: ignore[arg-type]


def _clean(value) -> str:
    return str(value or "").strip()


def _normalise_header(header: str) -> str:
    return " ".join(str(header or "").strip().lower().replace("_", " ").split())


def _safe_slug(value: str, fallback: str) -> str:
    return (slugify(value) or fallback)[:128]


def _department_code(name: str) -> str:
    parts = [part[0] for part in name.replace("&", " ").replace("/", " ").split() if part]
    return "".join(parts).upper()[:32]


def _decimal_or_none(value: str):
    if not value:
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError):
        return None


def _int_or_zero(value: str) -> int:
    try:
        return max(0, int(Decimal(value)))
    except (InvalidOperation, ValueError):
        return 0


def _profile_type_from_value(profile_type: str, designation: str) -> str:
    value = (profile_type or "").strip().lower().replace("-", "_").replace(" ", "_")
    mapping = {
        "administration": PeopleProfile.ProfileType.ADMINISTRATION,
        "admin": PeopleProfile.ProfileType.ADMINISTRATION,
        "faculty": PeopleProfile.ProfileType.FACULTY,
        "teaching": PeopleProfile.ProfileType.FACULTY,
        "staff": PeopleProfile.ProfileType.STAFF,
        "non_teaching": PeopleProfile.ProfileType.STAFF,
        "committee_member": PeopleProfile.ProfileType.COMMITTEE_MEMBER,
        "committee": PeopleProfile.ProfileType.COMMITTEE_MEMBER,
        "officer": PeopleProfile.ProfileType.OFFICER,
        "other": PeopleProfile.ProfileType.OTHER,
    }
    if value in mapping:
        return mapping[value]
    return _profile_type_from_designation(designation)


def _profile_type_from_designation(designation: str) -> str:
    designation_l = designation.lower()
    if any(token in designation_l for token in ["professor", "lecturer", "faculty", "teacher", "tutor"]):
        return PeopleProfile.ProfileType.FACULTY
    if any(token in designation_l for token in ["registrar", "officer", "dean", "director", "controller", "head", "principal", "librarian"]):
        return PeopleProfile.ProfileType.OFFICER
    return PeopleProfile.ProfileType.STAFF


def _read_master_data_rows(tenant, uploaded_file) -> tuple[list[ParsedMasterDataRow], MasterDataImportResult]:
    source_format = _detect_upload_format(uploaded_file)
    if source_format == "xlsx":
        return _read_master_data_xlsx_rows(tenant, uploaded_file)
    return _read_master_data_csv_rows(tenant, uploaded_file)


def _detect_upload_format(uploaded_file) -> str:
    name = getattr(uploaded_file, "name", "").lower()
    if name.endswith(".xlsx"):
        return "xlsx"
    return "csv"


def _read_master_data_csv_rows(tenant, uploaded_file) -> tuple[list[ParsedMasterDataRow], MasterDataImportResult]:
    uploaded_file.seek(0)
    text = TextIOWrapper(uploaded_file, encoding="utf-8-sig", newline="")
    reader = csv.DictReader(text)
    result = MasterDataImportResult(columns_seen=list(reader.fieldnames or []), source_format="csv")
    configured_columns = get_master_data_columns(tenant)
    header_map = _header_to_column_map(configured_columns)
    parsed_rows: list[ParsedMasterDataRow] = []

    if not reader.fieldnames:
        result.skipped_rows.append({"row": "1", "reason": "The uploaded file has no header row."})
        return parsed_rows, result

    _add_missing_required_header_warnings(result, configured_columns, reader.fieldnames, sheet_name="CSV")

    for row_number, raw_row in enumerate(reader, start=2):
        result.rows_seen += 1
        parsed = _normalise_row(row_number, raw_row or {}, header_map, sheet_name="CSV")
        _append_validated_row(parsed_rows, result, parsed, configured_columns)
    _add_duplicate_warnings(parsed_rows, result)
    return parsed_rows, result


def _read_master_data_xlsx_rows(tenant, uploaded_file) -> tuple[list[ParsedMasterDataRow], MasterDataImportResult]:
    uploaded_file.seek(0)
    workbook = load_workbook(filename=uploaded_file, read_only=True, data_only=True)
    configured_columns = get_master_data_columns(tenant)
    header_map = _header_to_column_map(configured_columns)
    parsed_rows: list[ParsedMasterDataRow] = []
    result = MasterDataImportResult(source_format="xlsx")

    for sheet in workbook.worksheets:
        sheet_key = _normalise_header(sheet.title)
        if sheet_key in HELPER_SHEET_TITLES:
            continue
        if sheet_key in PROGRAMME_SHEET_TITLES:
            _read_programme_sheet_rows(sheet, result)
            continue
        if sheet_key in FEE_STRUCTURE_SHEET_TITLES:
            _read_fee_structure_sheet_rows(sheet, result)
            continue
        if sheet_key in COMMITTEE_SHEET_TITLES:
            _read_committee_sheet_rows(sheet, result)
            continue
        if sheet_key in FACILITY_SHEET_TITLES:
            _read_facility_sheet_rows(sheet, result)
            continue
        if read_document_disclosure_sheet(tenant, sheet, result):
            continue

        rows = sheet.iter_rows(values_only=True)
        try:
            header_values = next(rows)
        except StopIteration:
            continue
        headers = [_clean(value) for value in header_values if _clean(value)]
        if not headers:
            result.skipped_rows.append({"sheet": sheet.title, "row": "1", "reason": "The sheet has no header row."})
            continue
        _record_seen_headers(result, sheet.title, headers)
        _add_missing_required_header_warnings(result, configured_columns, headers, sheet_name=sheet.title)
        for row_number, values in enumerate(rows, start=2):
            raw_row = {headers[index]: values[index] if index < len(values) else "" for index in range(len(headers))}
            if not any(_clean(value) for value in raw_row.values()):
                continue
            result.rows_seen += 1
            parsed = _normalise_row(row_number, raw_row, header_map, sheet_name=sheet.title)
            _append_validated_row(parsed_rows, result, parsed, configured_columns)

    if not result.columns_seen:
        result.skipped_rows.append({"row": "1", "reason": "The uploaded workbook has no readable data sheet."})
    _validate_programme_and_fee_references(tenant, parsed_rows, result)
    validate_document_disclosure_references(tenant, result)
    _add_duplicate_warnings(parsed_rows, result)
    _add_programme_duplicate_warnings(result)
    _add_committee_facility_duplicate_warnings(result)
    return parsed_rows, result


def _record_seen_headers(result: MasterDataImportResult, sheet_name: str, headers: list[str]) -> None:
    for header in headers:
        display = f"{sheet_name}: {header}"
        if display not in result.columns_seen:
            result.columns_seen.append(display)


def _append_workbook_sheet(workbook: Workbook, title: str, headers: list[str], rows: list[dict[str, str]]):
    sheet = workbook.create_sheet(title)
    sheet.append(headers)
    for row in rows:
        sheet.append([row.get(header, "") for header in headers])
    for index, label in enumerate(headers, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = max(14, min(34, len(str(label)) + 4))
    return sheet


def _append_programmes_export_sheet(workbook: Workbook, tenant) -> None:
    rows = []
    for programme in Program.objects.for_tenant(tenant).select_related("department").order_by("code"):
        rows.append({
            "Department Code": programme.department.code if programme.department else "",
            "Department/Schools/centers": programme.department.name if programme.department else "",
            "Programme Name": programme.name,
            "Programme Code": programme.code,
            "Level": programme.level,
            "Duration": programme.duration_text,
            "Mode": programme.mode,
            "Status": programme.status,
        })
    _append_workbook_sheet(workbook, "Programmes", PROGRAMME_HEADERS, rows)


def _append_fee_structures_export_sheet(workbook: Workbook, tenant) -> None:
    rows = []
    for fee in FeeStructure.objects.for_tenant(tenant).select_related("program").order_by("program__code", "academic_year"):
        components = fee.components or []
        if components:
            for component in components:
                rows.append({
                    "Programme Code": fee.program.code,
                    "Academic Year": fee.academic_year,
                    "Fee Head": component.get("head", ""),
                    "Amount INR": str(component.get("amount_inr", "")),
                    "Notes": fee.notes,
                })
        else:
            rows.append({
                "Programme Code": fee.program.code,
                "Academic Year": fee.academic_year,
                "Fee Head": "Total",
                "Amount INR": str(fee.total_amount_inr),
                "Notes": fee.notes,
            })
    _append_workbook_sheet(workbook, "Fee Structures", FEE_STRUCTURE_HEADERS, rows)



def _append_committees_export_sheet(workbook: Workbook, tenant) -> None:
    rows = []
    for committee in Committee.objects.for_tenant(tenant).prefetch_related("members__person").order_by("code", "name"):
        members = list(committee.members.all())
        if members:
            for member in members:
                person = member.person
                rows.append({
                    "Committee Code": committee.code,
                    "Committee/Cell Name": committee.name,
                    "Committee Type": committee.committee_type,
                    "Description": committee.description,
                    "Member Name": person.full_name if person else "",
                    "Member Role": member.role_in_committee,
                    "Member Email": person.email if person else "",
                    "Member Employee Code": person.employee_code if person else "",
                    "Sequence": str(member.sequence),
                    "Status": committee.status,
                })
        else:
            rows.append({
                "Committee Code": committee.code,
                "Committee/Cell Name": committee.name,
                "Committee Type": committee.committee_type,
                "Description": committee.description,
                "Member Name": "",
                "Member Role": "",
                "Member Email": "",
                "Member Employee Code": "",
                "Sequence": "",
                "Status": committee.status,
            })
    _append_workbook_sheet(workbook, "Committees and Cells", COMMITTEE_HEADERS, rows)


def _append_facilities_export_sheet(workbook: Workbook, tenant) -> None:
    rows = []
    pages = PublicPage.objects.for_tenant(tenant).filter(page_type_key="central_facility_page").order_by("title")
    for page in pages:
        structured = page.structured_content or {}
        facility_details = structured.get("facilities") or []
        first = facility_details[0] if facility_details and isinstance(facility_details[0], dict) else {}
        rows.append({
            "Facility Code": page.slug.removeprefix("facility-"),
            "Facility Name": page.title,
            "Facility Category": first.get("category", ""),
            "Description": first.get("description", "") or structured.get("overview", "") or page.content_body,
            "Location": first.get("location", ""),
            "Contact Person": structured.get("contact_person", "") or first.get("contact_person", ""),
            "Contact Email": first.get("contact_email", ""),
            "Contact Phone": first.get("contact_phone", ""),
            "Status": page.status,
        })
    _append_workbook_sheet(workbook, "Facilities", FACILITY_HEADERS, rows)


def _read_committee_sheet_rows(sheet, result: MasterDataImportResult) -> None:
    rows = sheet.iter_rows(values_only=True)
    try:
        header_values = next(rows)
    except StopIteration:
        return
    headers = [_clean(value) for value in header_values if _clean(value)]
    if not headers:
        result.skipped_rows.append({"sheet": sheet.title, "row": "1", "reason": "The sheet has no header row."})
        return
    _record_seen_headers(result, sheet.title, headers)
    header_map = _committee_header_map(headers)
    if "committee_name" not in header_map.values():
        result.validation_errors.append({"sheet": sheet.title, "row": "header", "column": "Committee/Cell Name", "reason": "Required column is missing: Committee/Cell Name."})
    for row_number, values in enumerate(rows, start=2):
        raw = {headers[index]: values[index] if index < len(values) else "" for index in range(len(headers))}
        if not any(_clean(value) for value in raw.values()):
            continue
        result.rows_seen += 1
        fields = {canonical: _clean(raw.get(header, "")) for header, canonical in header_map.items()}
        parsed = ParsedCommitteeRow(row_number=row_number, fields=fields, raw={key: _clean(value) for key, value in raw.items()}, sheet_name=sheet.title)
        _append_validated_committee_row(result, parsed)


def _read_facility_sheet_rows(sheet, result: MasterDataImportResult) -> None:
    rows = sheet.iter_rows(values_only=True)
    try:
        header_values = next(rows)
    except StopIteration:
        return
    headers = [_clean(value) for value in header_values if _clean(value)]
    if not headers:
        result.skipped_rows.append({"sheet": sheet.title, "row": "1", "reason": "The sheet has no header row."})
        return
    _record_seen_headers(result, sheet.title, headers)
    header_map = _facility_header_map(headers)
    if "facility_name" not in header_map.values():
        result.validation_errors.append({"sheet": sheet.title, "row": "header", "column": "Facility Name", "reason": "Required column is missing: Facility Name."})
    for row_number, values in enumerate(rows, start=2):
        raw = {headers[index]: values[index] if index < len(values) else "" for index in range(len(headers))}
        if not any(_clean(value) for value in raw.values()):
            continue
        result.rows_seen += 1
        fields = {canonical: _clean(raw.get(header, "")) for header, canonical in header_map.items()}
        parsed = ParsedFacilityRow(row_number=row_number, fields=fields, raw={key: _clean(value) for key, value in raw.items()}, sheet_name=sheet.title)
        _append_validated_facility_row(result, parsed)

def _read_programme_sheet_rows(sheet, result: MasterDataImportResult) -> None:
    rows = sheet.iter_rows(values_only=True)
    try:
        header_values = next(rows)
    except StopIteration:
        return
    headers = [_clean(value) for value in header_values if _clean(value)]
    if not headers:
        result.skipped_rows.append({"sheet": sheet.title, "row": "1", "reason": "The sheet has no header row."})
        return
    _record_seen_headers(result, sheet.title, headers)
    header_map = _programme_header_map(headers)
    for required in ["programme_name", "programme_code"]:
        if required not in header_map.values():
            label = "Programme Name" if required == "programme_name" else "Programme Code"
            result.validation_errors.append({"sheet": sheet.title, "row": "header", "column": label, "reason": f"Required column is missing: {label}."})
    if "department_code" not in header_map.values() and "department_name" not in header_map.values():
        result.validation_errors.append({"sheet": sheet.title, "row": "header", "column": "Department Code", "reason": "Programmes must include Department Code or Department/Schools/centers."})
    for row_number, values in enumerate(rows, start=2):
        raw = {headers[index]: values[index] if index < len(values) else "" for index in range(len(headers))}
        if not any(_clean(value) for value in raw.values()):
            continue
        result.rows_seen += 1
        fields = {canonical: _clean(raw.get(header, "")) for header, canonical in header_map.items()}
        parsed = ParsedProgrammeRow(row_number=row_number, fields=fields, raw={key: _clean(value) for key, value in raw.items()}, sheet_name=sheet.title)
        _append_validated_programme_row(result, parsed)


def _read_fee_structure_sheet_rows(sheet, result: MasterDataImportResult) -> None:
    rows = sheet.iter_rows(values_only=True)
    try:
        header_values = next(rows)
    except StopIteration:
        return
    headers = [_clean(value) for value in header_values if _clean(value)]
    if not headers:
        result.skipped_rows.append({"sheet": sheet.title, "row": "1", "reason": "The sheet has no header row."})
        return
    _record_seen_headers(result, sheet.title, headers)
    header_map = _fee_header_map(headers)
    for required, label in [("programme_code", "Programme Code"), ("academic_year", "Academic Year"), ("fee_head", "Fee Head"), ("amount_inr", "Amount INR")]:
        if required not in header_map.values():
            result.validation_errors.append({"sheet": sheet.title, "row": "header", "column": label, "reason": f"Required column is missing: {label}."})
    for row_number, values in enumerate(rows, start=2):
        raw = {headers[index]: values[index] if index < len(values) else "" for index in range(len(headers))}
        if not any(_clean(value) for value in raw.values()):
            continue
        result.rows_seen += 1
        fields = {canonical: _clean(raw.get(header, "")) for header, canonical in header_map.items()}
        parsed = ParsedFeeStructureRow(row_number=row_number, fields=fields, raw={key: _clean(value) for key, value in raw.items()}, sheet_name=sheet.title)
        _append_validated_fee_structure_row(result, parsed)


def _programme_header_map(headers: list[str]) -> dict[str, str]:
    mapping = {}
    for header in headers:
        normalised = _normalise_header(header)
        canonical = CANONICAL_FIELD_ALIASES.get(normalised)
        if canonical in {"department_code", "department_name", "programme_name", "programme_code", "programme_level", "programme_duration", "programme_mode", "status"}:
            mapping[header] = canonical
        elif normalised == "status":
            mapping[header] = "status"
    return mapping


def _fee_header_map(headers: list[str]) -> dict[str, str]:
    mapping = {}
    for header in headers:
        normalised = _normalise_header(header)
        canonical = CANONICAL_FIELD_ALIASES.get(normalised)
        if canonical in {"programme_code", "academic_year", "fee_head", "amount_inr", "notes"}:
            mapping[header] = canonical
    return mapping


def _committee_header_map(headers: list[str]) -> dict[str, str]:
    mapping = {}
    allowed = {"committee_name", "committee_code", "committee_type", "description", "member_name", "member_role", "member_email", "member_employee_code", "sequence", "status"}
    for header in headers:
        normalised = _normalise_header(header)
        canonical = CANONICAL_FIELD_ALIASES.get(normalised)
        if canonical in allowed:
            mapping[header] = canonical
        elif normalised in allowed:
            mapping[header] = normalised
    return mapping


def _facility_header_map(headers: list[str]) -> dict[str, str]:
    mapping = {}
    allowed = {"facility_name", "facility_code", "facility_category", "description", "location", "contact_person", "contact_email", "contact_phone", "status", "visibility"}
    for header in headers:
        normalised = _normalise_header(header)
        canonical = CANONICAL_FIELD_ALIASES.get(normalised)
        if canonical in allowed:
            mapping[header] = canonical
        elif normalised in allowed:
            mapping[header] = normalised
    return mapping


def _append_validated_programme_row(result: MasterDataImportResult, parsed: ParsedProgrammeRow) -> None:
    row_label = _row_label(parsed)
    errors = []
    if not parsed.programme_name:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Programme Name", "reason": "Programme Name is required."})
    if not parsed.programme_code:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Programme Code", "reason": "Programme Code is required."})
    if not parsed.department_code and not parsed.department_name:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Department Code", "reason": "Department Code or Department/Schools/centers is required."})
    if parsed.fields.get("programme_level") and _program_level(parsed.fields["programme_level"]) not in dict(Program.Level.choices):
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Level", "reason": "Enter a valid programme level such as UG, PG, Diploma, Certificate, PhD, or Other."})
    if parsed.fields.get("programme_mode") and _program_mode(parsed.fields["programme_mode"]) not in dict(Program.Mode.choices):
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Mode", "reason": "Enter a valid mode such as Regular, Distance, Online, or Hybrid."})
    if errors:
        result.validation_errors.extend(errors)
        result.skipped_rows.append({"sheet": parsed.sheet_name, "row": row_label, "reason": "Programme row has validation errors and was not imported."})
        return
    result.programme_rows.append(parsed)


def _append_validated_fee_structure_row(result: MasterDataImportResult, parsed: ParsedFeeStructureRow) -> None:
    row_label = _row_label(parsed)
    errors = []
    if not parsed.programme_code:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Programme Code", "reason": "Programme Code is required."})
    if not parsed.academic_year:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Academic Year", "reason": "Academic Year is required."})
    if not parsed.fee_head:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Fee Head", "reason": "Fee Head is required."})
    if not parsed.amount_inr:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Amount INR", "reason": "Amount INR is required."})
    else:
        try:
            Decimal(parsed.amount_inr)
        except (InvalidOperation, ValueError):
            errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Amount INR", "reason": "Enter a valid amount."})
    if errors:
        result.validation_errors.extend(errors)
        result.skipped_rows.append({"sheet": parsed.sheet_name, "row": row_label, "reason": "Fee structure row has validation errors and was not imported."})
        return
    result.fee_structure_rows.append(parsed)


def _append_validated_committee_row(result: MasterDataImportResult, parsed: ParsedCommitteeRow) -> None:
    row_label = _row_label(parsed)
    errors = []
    if not parsed.committee_name:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Committee/Cell Name", "reason": "Committee/Cell Name is required."})
    if parsed.fields.get("member_email"):
        try:
            validate_email(parsed.fields["member_email"])
        except DjangoValidationError:
            errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Member Email", "reason": "Enter a valid email address."})
    if parsed.fields.get("sequence") and _int_or_zero(parsed.fields["sequence"]) < 0:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Sequence", "reason": "Enter a valid sequence number."})
    if errors:
        result.validation_errors.extend(errors)
        result.skipped_rows.append({"sheet": parsed.sheet_name, "row": row_label, "reason": "Committee row has validation errors and was not imported."})
        return
    result.committee_rows.append(parsed)


def _append_validated_facility_row(result: MasterDataImportResult, parsed: ParsedFacilityRow) -> None:
    row_label = _row_label(parsed)
    errors = []
    if not parsed.facility_name:
        errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Facility Name", "reason": "Facility Name is required."})
    if parsed.fields.get("contact_email"):
        try:
            validate_email(parsed.fields["contact_email"])
        except DjangoValidationError:
            errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": "Contact Email", "reason": "Enter a valid email address."})
    if errors:
        result.validation_errors.extend(errors)
        result.skipped_rows.append({"sheet": parsed.sheet_name, "row": row_label, "reason": "Facility row has validation errors and was not imported."})
        return
    result.facility_rows.append(parsed)


def _validate_programme_and_fee_references(tenant, department_rows: list[ParsedMasterDataRow], result: MasterDataImportResult) -> None:
    upload_department_names = {_normalise_header(row.department_name) for row in department_rows if row.department_name}
    upload_department_codes = {_normalise_header(row.fields.get("department_code", "")) for row in department_rows if row.fields.get("department_code")}
    valid_programme_rows: list[ParsedProgrammeRow] = []
    for parsed in result.programme_rows:
        row_label = _row_label(parsed)
        department_exists = _department_for_programme_row(tenant, parsed) is not None
        department_in_upload = bool(parsed.department_name and _normalise_header(parsed.department_name) in upload_department_names) or bool(parsed.department_code and _normalise_header(parsed.department_code) in upload_department_codes)
        if not department_exists and not department_in_upload:
            error = {"sheet": parsed.sheet_name, "row": row_label, "column": "Department Code", "reason": "Referenced department was not found in the database or Departments and People sheet."}
            result.validation_errors.append(error)
            result.skipped_rows.append(error)
            continue
        valid_programme_rows.append(parsed)
    result.programme_rows = valid_programme_rows

    upload_programme_codes = {_normalise_header(row.programme_code) for row in result.programme_rows if row.programme_code}
    existing_programme_codes = set(Program.objects.for_tenant(tenant).values_list("code", flat=True))
    existing_programme_codes = {_normalise_header(code) for code in existing_programme_codes}
    valid_fee_rows: list[ParsedFeeStructureRow] = []
    for parsed in result.fee_structure_rows:
        row_label = _row_label(parsed)
        code_key = _normalise_header(parsed.programme_code)
        if code_key not in upload_programme_codes and code_key not in existing_programme_codes:
            error = {"sheet": parsed.sheet_name, "row": row_label, "column": "Programme Code", "reason": "Referenced programme was not found in the database or Programmes sheet."}
            result.validation_errors.append(error)
            result.skipped_rows.append(error)
            continue
        valid_fee_rows.append(parsed)
    result.fee_structure_rows = valid_fee_rows

def _append_validated_row(parsed_rows: list[ParsedMasterDataRow], result: MasterDataImportResult, parsed: ParsedMasterDataRow, configured_columns: list[MasterDataColumn]) -> None:
    if not any(parsed.raw.values()):
        return
    row_label = _row_label(parsed)
    if not parsed.department_name:
        error = {"sheet": parsed.sheet_name, "row": row_label, "column": "Department/Schools/centers", "reason": "Department/Schools/centers is required."}
        result.validation_errors.append(error)
        result.skipped_rows.append(error)
        return
    row_errors = _validate_row_values(parsed, configured_columns)
    if row_errors:
        result.validation_errors.extend(row_errors)
        result.skipped_rows.append({"sheet": parsed.sheet_name, "row": row_label, "reason": "Row has validation errors and was not imported."})
        return
    parsed_rows.append(parsed)


def _add_missing_required_header_warnings(result: MasterDataImportResult, configured_columns: list[MasterDataColumn], headers: list[str], *, sheet_name: str) -> None:
    for missing in _missing_required_headers(configured_columns, headers):
        result.validation_errors.append({"sheet": sheet_name, "row": "header", "column": missing, "reason": f"Required column is missing: {missing}. Matching aliases are also accepted."})


def _validate_row_values(parsed: ParsedMasterDataRow, configured_columns: list[MasterDataColumn]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    columns_by_canonical = {column.canonical_field: column for column in configured_columns if column.canonical_field}
    row_label = _row_label(parsed)
    for canonical, value in parsed.fields.items():
        value = _clean(value)
        if not value:
            continue
        column = columns_by_canonical.get(canonical)
        if not column:
            continue
        if column.data_type == MasterDataColumn.DataType.EMAIL:
            try:
                validate_email(value)
            except DjangoValidationError:
                errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": column.label, "reason": "Enter a valid email address."})
        elif column.data_type == MasterDataColumn.DataType.NUMBER:
            try:
                Decimal(value)
            except (InvalidOperation, ValueError):
                errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": column.label, "reason": "Enter a valid number."})
        elif column.data_type == MasterDataColumn.DataType.URL:
            try:
                URLValidator()(value)
            except DjangoValidationError:
                errors.append({"sheet": parsed.sheet_name, "row": row_label, "column": column.label, "reason": "Enter a valid URL."})
    return errors


def _add_duplicate_warnings(parsed_rows: list[ParsedMasterDataRow], result: MasterDataImportResult) -> None:
    departments: dict[str, ParsedMasterDataRow] = {}
    employees: dict[str, ParsedMasterDataRow] = {}
    for parsed in parsed_rows:
        dept_key = _normalise_header(parsed.department_name)
        if dept_key in departments:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": f"Department appears more than once in this upload. Rows will be merged into one department: {parsed.department_name}."})
        else:
            departments[dept_key] = parsed
        if parsed.employee_name:
            employee_key = parsed.fields.get("employee_code") or parsed.fields.get("email") or f"{dept_key}:{_normalise_header(parsed.employee_name)}"
            employee_key = _normalise_header(employee_key)
            if employee_key in employees:
                result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": f"Possible duplicate employee in upload: {parsed.employee_name}. Import will update the same matched profile."})
            else:
                employees[employee_key] = parsed


def _row_label(parsed: ParsedMasterDataRow) -> str:
    return str(parsed.row_number)


def _header_to_column_map(columns: list[MasterDataColumn]) -> dict[str, MasterDataColumn]:
    header_map: dict[str, MasterDataColumn] = {}
    for column in columns:
        header_map[_normalise_header(column.label)] = column
        header_map[_normalise_header(column.column_key)] = column
        for alias in column.aliases or []:
            header_map[_normalise_header(str(alias))] = column
    return header_map


def _missing_required_headers(columns: list[MasterDataColumn], headers: list[str]) -> list[str]:
    normalised_headers = {_normalise_header(header) for header in headers}
    missing = []
    for column in columns:
        if not column.is_required:
            continue
        accepted = {_normalise_header(column.label), _normalise_header(column.column_key)} | {_normalise_header(str(alias)) for alias in (column.aliases or [])}
        if not normalised_headers.intersection(accepted):
            missing.append(column.label)
    return missing


def _normalise_row(row_number: int, row: dict, header_map: dict[str, MasterDataColumn], *, sheet_name: str = "Master Data") -> ParsedMasterDataRow:
    fields: dict[str, str] = {}
    extra_data: dict[str, str] = {}
    raw: dict[str, str] = {}
    for key, value in row.items():
        clean_key = str(key or "").strip()
        clean_value = _clean(value)
        if not clean_key:
            continue
        raw[clean_key] = clean_value
        column = header_map.get(_normalise_header(clean_key))
        canonical = column.canonical_field if column else CANONICAL_FIELD_ALIASES.get(_normalise_header(clean_key), "extra")
        if canonical and canonical not in {"extra", "other"}:
            fields[canonical] = clean_value
        if clean_value and (column is None or not column.is_system or canonical in {"extra", "other"}):
            extra_data[clean_key] = clean_value
    return ParsedMasterDataRow(row_number=row_number, fields=fields, extra_data=extra_data, raw=raw, sheet_name=sheet_name)


def _analyse_rows(tenant, parsed_rows: list[ParsedMasterDataRow], result: MasterDataImportResult, *, generate_pages: bool) -> None:
    seen_departments: set[str] = set()
    for parsed in parsed_rows:
        department_slug = _safe_slug(parsed.department_name, "department")
        department = Department.objects.for_tenant(tenant).filter(slug=department_slug).first()
        department_action = "update" if department else "create"
        if department_slug not in seen_departments:
            if department:
                result.departments_updated += 1
            else:
                result.departments_created += 1
            if generate_pages:
                page_slug = f"department-{department_slug}"[:128]
                if PublicPage.objects.for_tenant(tenant).filter(slug=page_slug).exists():
                    result.pages_updated += 1
                else:
                    result.pages_created += 1
            seen_departments.add(department_slug)

        person_action = "none"
        if parsed.employee_name:
            lookup_department = department or Department(tenant=tenant, slug=department_slug, name=parsed.department_name)
            person = _person_lookup(tenant, lookup_department, parsed)
            person_action = "update" if person else "create"
            if person:
                result.people_updated += 1
            else:
                result.people_created += 1

        result.rows_ready += 1
        if len(result.preview_rows) < 15:
            result.preview_rows.append({
                "sheet": parsed.sheet_name,
                "row": str(parsed.row_number),
                "record_type": "department/person",
                "department": parsed.department_name,
                "department_action": department_action,
                "employee": parsed.employee_name,
                "person_action": person_action,
                "extra_columns": str(len(parsed.extra_data)),
            })

    _analyse_programme_rows(tenant, result)
    _analyse_fee_structure_rows(tenant, result)
    _analyse_committee_rows(tenant, result)
    _analyse_facility_rows(tenant, result)
    analyse_document_disclosure_rows(tenant, result)

    if result.is_preview:
        result.rows_imported = 0
    else:
        # Actual counters are recalculated during import to report committed changes, not planned changes.
        result.departments_created = 0
        result.departments_updated = 0
        result.people_created = 0
        result.people_updated = 0
        result.pages_created = 0
        result.pages_updated = 0
        result.programmes_created = 0
        result.programmes_updated = 0
        result.fee_structures_created = 0
        result.fee_structures_updated = 0
        result.committees_created = 0
        result.committees_updated = 0
        result.committee_members_created = 0
        result.committee_members_updated = 0
        result.facilities_created = 0
        result.facilities_updated = 0
        reset_document_disclosure_counters(result)



def _analyse_programme_rows(tenant, result: MasterDataImportResult) -> None:
    for parsed in result.programme_rows:
        exists = Program.objects.for_tenant(tenant).filter(code__iexact=parsed.programme_code).exists()
        if exists:
            result.programmes_updated += 1
        else:
            result.programmes_created += 1
        result.rows_ready += 1
        if len(result.preview_rows) < 15:
            result.preview_rows.append({
                "sheet": parsed.sheet_name,
                "row": str(parsed.row_number),
                "record_type": "programme",
                "programme": parsed.programme_name,
                "programme_code": parsed.programme_code,
                "programme_action": "update" if exists else "create",
            })


def _analyse_fee_structure_rows(tenant, result: MasterDataImportResult) -> None:
    grouped: set[tuple[str, str]] = set()
    for parsed in result.fee_structure_rows:
        key = (_normalise_header(parsed.programme_code), parsed.academic_year)
        if key in grouped:
            continue
        grouped.add(key)
        program = Program.objects.for_tenant(tenant).filter(code__iexact=parsed.programme_code).first()
        exists = bool(program and FeeStructure.objects.for_tenant(tenant).filter(program=program, academic_year=parsed.academic_year).exists())
        if exists:
            result.fee_structures_updated += 1
        else:
            result.fee_structures_created += 1
        result.rows_ready += 1
        if len(result.preview_rows) < 15:
            result.preview_rows.append({
                "sheet": parsed.sheet_name,
                "row": str(parsed.row_number),
                "record_type": "fee_structure",
                "programme_code": parsed.programme_code,
                "academic_year": parsed.academic_year,
                "fee_structure_action": "update" if exists else "create",
            })



def _analyse_committee_rows(tenant, result: MasterDataImportResult) -> None:
    for parsed in result.committee_rows:
        code = _committee_code(parsed)
        exists = Committee.objects.for_tenant(tenant).filter(code__iexact=code).exists()
        if exists:
            result.committees_updated += 1
        else:
            result.committees_created += 1
        if parsed.member_name:
            committee = Committee.objects.for_tenant(tenant).filter(code__iexact=code).first()
            person = _committee_person_lookup(tenant, parsed)
            member_exists = bool(committee and person and CommitteeMember.objects.for_tenant(tenant).filter(committee=committee, person=person).exists())
            if member_exists:
                result.committee_members_updated += 1
            else:
                result.committee_members_created += 1
        result.rows_ready += 1
        if len(result.preview_rows) < 15:
            result.preview_rows.append({
                "sheet": parsed.sheet_name,
                "row": str(parsed.row_number),
                "record_type": "committee",
                "committee": parsed.committee_name,
                "committee_code": code,
                "committee_action": "update" if exists else "create",
                "member": parsed.member_name,
            })


def _analyse_facility_rows(tenant, result: MasterDataImportResult) -> None:
    for parsed in result.facility_rows:
        slug = _facility_slug(parsed)
        exists = PublicPage.objects.for_tenant(tenant).filter(slug=slug).exists()
        if exists:
            result.facilities_updated += 1
        else:
            result.facilities_created += 1
        result.rows_ready += 1
        if len(result.preview_rows) < 15:
            result.preview_rows.append({
                "sheet": parsed.sheet_name,
                "row": str(parsed.row_number),
                "record_type": "facility",
                "facility": parsed.facility_name,
                "facility_slug": slug,
                "facility_action": "update" if exists else "create",
            })

def _department_for_programme_row(tenant, parsed: ParsedProgrammeRow):
    qs = Department.objects.for_tenant(tenant)
    if parsed.department_code:
        department = qs.filter(code__iexact=parsed.department_code).first()
        if department:
            return department
    if parsed.department_name:
        return qs.filter(slug=_safe_slug(parsed.department_name, "department")).first() or qs.filter(name__iexact=parsed.department_name).first()
    return None


def _upsert_programme(tenant, parsed: ParsedProgrammeRow):
    department = _department_for_programme_row(tenant, parsed)
    if department is None and parsed.department_name:
        department_slug = _safe_slug(parsed.department_name, "department")
        department, _ = Department.objects.update_or_create(
            tenant=tenant,
            slug=department_slug,
            defaults={
                "name": parsed.department_name,
                "code": parsed.department_code or _department_code(parsed.department_name),
                "status": RecordStatus.ACTIVE,
            },
        )
    defaults = {
        "department": department,
        "name": parsed.programme_name,
        "level": _program_level(parsed.fields.get("programme_level", "")),
        "duration_text": parsed.fields.get("programme_duration", ""),
        "mode": _program_mode(parsed.fields.get("programme_mode", "")),
        "status": _record_status(parsed.fields.get("status", "")),
    }
    return Program.objects.update_or_create(tenant=tenant, code=parsed.programme_code, defaults=defaults)


def _upsert_fee_structure(tenant, parsed: ParsedFeeStructureRow):
    program = Program.objects.for_tenant(tenant).filter(code__iexact=parsed.programme_code).first()
    if program is None:
        raise ValueError(f"Programme not found for fee structure row: {parsed.programme_code}")
    siblings = [row for row in parsed._all_fee_rows if _normalise_header(row.programme_code) == _normalise_header(parsed.programme_code) and row.academic_year == parsed.academic_year] if hasattr(parsed, "_all_fee_rows") else [parsed]
    components = []
    total = Decimal("0")
    notes = ""
    for row in siblings:
        amount = Decimal(row.amount_inr)
        components.append({"head": row.fee_head, "amount_inr": str(amount)})
        total += amount
        notes = notes or row.fields.get("notes", "")
    return FeeStructure.objects.update_or_create(
        tenant=tenant,
        program=program,
        academic_year=parsed.academic_year,
        defaults={"components": components, "total_amount_inr": total, "notes": notes},
    )


def _program_level(value: str) -> str:
    normalised = _normalise_header(value).replace(".", "")
    mapping = {
        "ug": Program.Level.UG,
        "undergraduate": Program.Level.UG,
        "pg": Program.Level.PG,
        "postgraduate": Program.Level.PG,
        "diploma": Program.Level.DIPLOMA,
        "certificate": Program.Level.CERTIFICATE,
        "phd": Program.Level.PHD,
        "ph d": Program.Level.PHD,
        "doctorate": Program.Level.PHD,
        "other": Program.Level.OTHER,
        "": Program.Level.UG,
    }
    return mapping.get(normalised, value.lower())


def _program_mode(value: str) -> str:
    normalised = _normalise_header(value)
    mapping = {
        "regular": Program.Mode.REGULAR,
        "distance": Program.Mode.DISTANCE,
        "online": Program.Mode.ONLINE,
        "hybrid": Program.Mode.HYBRID,
        "": Program.Mode.REGULAR,
    }
    return mapping.get(normalised, value.lower())


def _record_status(value: str) -> str:
    normalised = _normalise_header(value)
    mapping = {
        "active": RecordStatus.ACTIVE,
        "inactive": RecordStatus.INACTIVE,
        "archived": RecordStatus.ARCHIVED,
        "": RecordStatus.ACTIVE,
    }
    return mapping.get(normalised, RecordStatus.ACTIVE)


def _add_programme_duplicate_warnings(result: MasterDataImportResult) -> None:
    seen_programmes: set[str] = set()
    for parsed in result.programme_rows:
        code = _normalise_header(parsed.programme_code)
        if code in seen_programmes:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": f"Programme code appears more than once in this upload and will update the same programme: {parsed.programme_code}."})
        else:
            seen_programmes.add(code)

    seen_fees: set[tuple[str, str]] = set()
    for parsed in result.fee_structure_rows:
        setattr(parsed, "_all_fee_rows", result.fee_structure_rows)
        key = (_normalise_header(parsed.programme_code), parsed.academic_year)
        if key in seen_fees:
            continue
        seen_fees.add(key)


def _add_committee_facility_duplicate_warnings(result: MasterDataImportResult) -> None:
    seen_committees: set[str] = set()
    for parsed in result.committee_rows:
        code = _normalise_header(_committee_code(parsed))
        if code in seen_committees:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": f"Committee code appears more than once in this upload and will update the same committee: {_committee_code(parsed)}."})
        else:
            seen_committees.add(code)

    seen_facilities: set[str] = set()
    for parsed in result.facility_rows:
        slug = _facility_slug(parsed)
        if slug in seen_facilities:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": f"Facility appears more than once in this upload and will update the same facility page: {parsed.facility_name}."})
        else:
            seen_facilities.add(slug)

def _committee_code(parsed: ParsedCommitteeRow) -> str:
    return parsed.committee_code or _safe_slug(parsed.committee_name, "committee").upper().replace("-", "_")[:64]


def _committee_type(value: str) -> str:
    normalised = _normalise_header(value).replace(" ", "_").replace("-", "_")
    mapping = {
        "governance": Committee.CommitteeType.GOVERNANCE,
        "statutory": Committee.CommitteeType.STATUTORY,
        "grievance": Committee.CommitteeType.GRIEVANCE,
        "anti_ragging": Committee.CommitteeType.ANTI_RAGGING,
        "anti ragging": Committee.CommitteeType.ANTI_RAGGING,
        "icc": Committee.CommitteeType.ICC,
        "iqac": Committee.CommitteeType.IQAC,
        "finance": Committee.CommitteeType.FINANCE,
        "academic": Committee.CommitteeType.ACADEMIC,
        "other": Committee.CommitteeType.OTHER,
        "": Committee.CommitteeType.OTHER,
    }
    return mapping.get(normalised, Committee.CommitteeType.OTHER)


def _upsert_committee(tenant, parsed: ParsedCommitteeRow):
    defaults = {
        "name": parsed.committee_name,
        "description": parsed.fields.get("description", ""),
        "committee_type": _committee_type(parsed.fields.get("committee_type", "")),
        "status": _record_status(parsed.fields.get("status", "")),
    }
    return Committee.objects.update_or_create(tenant=tenant, code=_committee_code(parsed), defaults=defaults)


def _committee_person_lookup(tenant, parsed: ParsedCommitteeRow):
    employee_code = parsed.fields.get("member_employee_code", "")
    email = parsed.fields.get("member_email", "")
    qs = PeopleProfile.objects.for_tenant(tenant)
    if employee_code:
        person = qs.filter(employee_code__iexact=employee_code).first()
        if person:
            return person
    if email:
        person = qs.filter(email__iexact=email).first()
        if person:
            return person
    if parsed.member_name:
        return qs.filter(full_name__iexact=parsed.member_name).first()
    return None


def _upsert_committee_member(tenant, committee: Committee, parsed: ParsedCommitteeRow):
    person = _committee_person_lookup(tenant, parsed)
    if person is None:
        person = PeopleProfile.objects.create(
            tenant=tenant,
            full_name=parsed.member_name,
            email=parsed.fields.get("member_email", ""),
            employee_code=parsed.fields.get("member_employee_code", ""),
            profile_type=PeopleProfile.ProfileType.COMMITTEE_MEMBER,
            status=PeopleProfile.Status.ACTIVE,
        )
    role = parsed.fields.get("member_role", "") or "Member"
    sequence = _int_or_zero(parsed.fields.get("sequence", ""))
    return CommitteeMember.objects.update_or_create(
        tenant=tenant,
        committee=committee,
        person=person,
        defaults={"role_in_committee": role, "sequence": sequence},
    )


def _facility_slug(parsed: ParsedFacilityRow) -> str:
    base = parsed.facility_code or parsed.facility_name
    return f"facility-{_safe_slug(base, 'facility')}"[:128]


def _content_status(value: str) -> str:
    normalised = _normalise_header(value)
    mapping = {
        "published": ContentStatus.PUBLISHED,
        "publish": ContentStatus.PUBLISHED,
        "public": ContentStatus.PUBLISHED,
        "yes": ContentStatus.PUBLISHED,
        "draft": ContentStatus.DRAFT,
        "private": ContentStatus.DRAFT,
        "no": ContentStatus.DRAFT,
        "archived": ContentStatus.ARCHIVED,
        "archive": ContentStatus.ARCHIVED,
        "": ContentStatus.DRAFT,
    }
    return mapping.get(normalised, ContentStatus.DRAFT)


def _upsert_facility_page(tenant, parsed: ParsedFacilityRow, *, actor=None):
    description = parsed.fields.get("description", "")
    category = parsed.fields.get("facility_category", "")
    location = parsed.fields.get("location", "")
    contact_person = parsed.fields.get("contact_person", "")
    facility_detail = {
        "name": parsed.facility_name,
        "category": category,
        "description": description,
        "location": location,
        "contact_person": contact_person,
        "contact_email": parsed.fields.get("contact_email", ""),
        "contact_phone": parsed.fields.get("contact_phone", ""),
    }
    status_value = parsed.fields.get("status") or parsed.fields.get("visibility", "")
    status = _content_status(status_value)
    defaults = {
        "title": parsed.facility_name,
        "summary": " | ".join(item for item in [category, location] if item),
        "page_type_key": "central_facility_page",
        "content_body": description,
        "structured_content": {
            "overview": description or f"{parsed.facility_name} facility details.",
            "facilities": [facility_detail],
            "contact_person": contact_person,
        },
        "layout": {"variant": "central_facility"},
        "status": status,
        "seo_title": parsed.facility_name,
        "seo_description": description[:300],
        "updated_by": actor if getattr(actor, "is_authenticated", False) else None,
    }
    page, created = PublicPage.objects.update_or_create(tenant=tenant, slug=_facility_slug(parsed), defaults=defaults)
    if created and getattr(actor, "is_authenticated", False):
        page.created_by = actor
        page.save(update_fields=["created_by", "updated_at"])
    return page, created


def _upsert_department(tenant, parsed: ParsedMasterDataRow):
    department_name = parsed.department_name
    slug = _safe_slug(department_name, "department")
    department_code = parsed.fields.get("department_code") or _department_code(department_name)
    description = parsed.fields.get("department_overview") or parsed.raw.get("Description", "")
    extra_data = dict(parsed.extra_data)
    for key in ["school_name", "department_type", "department_email", "department_phone", "display_order"]:
        if parsed.fields.get(key):
            extra_data[key] = parsed.fields[key]
    defaults = {
        "name": department_name,
        "code": department_code,
        "description": description,
        "extra_data": extra_data,
        "status": RecordStatus.ACTIVE,
    }
    return Department.objects.update_or_create(tenant=tenant, slug=slug, defaults=defaults)


def _person_lookup(tenant, department, parsed: ParsedMasterDataRow):
    employee_code = parsed.fields.get("employee_code", "")
    email = parsed.fields.get("email", "")
    employee_name = parsed.employee_name
    qs = PeopleProfile.objects.for_tenant(tenant)
    if employee_code:
        match = qs.filter(employee_code__iexact=employee_code).first()
        if match:
            return match
    if email:
        match = qs.filter(email__iexact=email).first()
        if match:
            return match
    if getattr(department, "id", None):
        return qs.filter(department=department, full_name__iexact=employee_name).first()
    return qs.filter(full_name__iexact=employee_name).first()


def _upsert_person(tenant, department, parsed: ParsedMasterDataRow):
    designation = parsed.fields.get("designation", "")
    extra_data = dict(parsed.extra_data)
    for key in [
        "employee_category",
        "qualification",
        "specialization",
        "research_area",
        "teaching_subjects",
        "office_room",
        "profile_url",
        "photo_url",
        "orcid",
        "google_scholar_url",
        "joining_year",
        "display_order",
    ]:
        if parsed.fields.get(key):
            extra_data[key] = parsed.fields[key]
    defaults = {
        "department": department,
        "full_name": parsed.employee_name,
        "designation": designation,
        "email": parsed.fields.get("email", ""),
        "phone": parsed.fields.get("mobile", ""),
        "teaching_years": _decimal_or_none(parsed.fields.get("teaching_years", "")),
        "employee_code": parsed.fields.get("employee_code", ""),
        "profile_type": _profile_type_from_value(parsed.fields.get("profile_type", ""), designation),
        "status": PeopleProfile.Status.ACTIVE,
        "extra_data": extra_data,
    }
    person = _person_lookup(tenant, department, parsed)
    if person is None:
        return PeopleProfile.objects.create(tenant=tenant, **defaults), True
    for key, value in defaults.items():
        setattr(person, key, value)
    person.save()
    return person, False


def _person_display_order(person: PeopleProfile) -> tuple[int, str]:
    extra = person.extra_data or {}
    return (_int_or_zero(str(extra.get("display_order", "0"))), person.full_name.lower())


def _people_row_payload(person: PeopleProfile) -> dict[str, Any]:
    extra = person.extra_data or {}
    return {
        "name": person.full_name,
        "designation": person.designation,
        "email": person.email,
        "mobile": person.phone,
        "employee_code": person.employee_code,
        "teaching_years": str(person.teaching_years) if person.teaching_years is not None else "",
        "profile_type": person.profile_type,
        "employee_category": extra.get("employee_category", ""),
        "qualification": extra.get("qualification", ""),
        "specialization": extra.get("specialization", ""),
        "research_area": extra.get("research_area", ""),
        "teaching_subjects": extra.get("teaching_subjects", ""),
        "office_room": extra.get("office_room", ""),
        "profile_url": extra.get("profile_url", ""),
        "photo_url": extra.get("photo_url", ""),
        "orcid": extra.get("orcid", ""),
        "google_scholar_url": extra.get("google_scholar_url", ""),
        "extra_data": extra,
    }


def _upsert_department_page(tenant, department: Department, *, actor=None, publish: bool = False):
    people = sorted(
        PeopleProfile.objects.for_tenant(tenant).filter(department=department, status=PeopleProfile.Status.ACTIVE),
        key=_person_display_order,
    )
    slug = f"department-{department.slug}"[:128]
    status = ContentStatus.PUBLISHED if publish else ContentStatus.DRAFT
    department_extra = department.extra_data or {}
    people_rows = [_people_row_payload(person) for person in people]
    content = {
        "department_id": str(department.id),
        "department_name": department.name,
        "department_code": department.code,
        "department_type": department_extra.get("department_type", ""),
        "school_name": department_extra.get("school_name", ""),
        "overview": department.description or f"Overview and academic details for {department.name}.",
        "hod": _head_of_department_name(people),
        "contact": {
            "email": department_extra.get("department_email", ""),
            "phone": department_extra.get("department_phone", ""),
        },
        "department_extra_data": department_extra,
        "faculty_members": people_rows,
        "people": people_rows,
        "programmes": [],
    }
    page, created = PublicPage.objects.update_or_create(
        tenant=tenant,
        slug=slug,
        defaults={
            "title": department.name,
            "summary": f"Academic and staff details for {department.name}.",
            "page_type_key": "department_page",
            "content_body": f"This draft page was generated from the master data sheet for {department.name}. Review and polish it before publishing.",
            "structured_content": content,
            "layout": {"template": "department_people", "source": "master_data"},
            "status": status,
            "published_at": timezone.now() if publish else None,
            "updated_by": actor,
        },
    )
    if created and actor is not None:
        page.created_by = actor
        page.save(update_fields=["created_by", "updated_at"])
    if created:
        parent, _ = PublicNavigationItem.objects.get_or_create(
            tenant=tenant,
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            parent=None,
            label="Academics",
            url="/pages/academics",
            defaults={"sequence": 80, "is_active": True, "link_type": PublicNavigationItem.LinkType.INTERNAL},
        )
        PublicNavigationItem.objects.get_or_create(
            tenant=tenant,
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            parent=parent,
            label=department.name[:120],
            url=f"/pages/{page.slug}",
            page=page,
            defaults={"sequence": 100 + _int_or_zero((department.extra_data or {}).get("display_order", "0")), "is_active": True, "link_type": PublicNavigationItem.LinkType.INTERNAL_PAGE},
        )
    return page, created


def _head_of_department_name(people: list[PeopleProfile]) -> str:
    for person in people:
        designation = person.designation.lower()
        if "head" in designation or "hod" in designation or "coordinator" in designation:
            return person.full_name
    return people[0].full_name if people else ""
