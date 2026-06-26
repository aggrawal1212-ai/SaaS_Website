from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class RecordStatus(models.TextChoices):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class MasterDataColumn(BaseModel):
    """Tenant-configurable column definition for the master data sheet.

    Master admins can add, edit, disable, or delete non-system columns without
    changing source code. The import service maps these columns into department
    and people records, while preserving custom values in extra_data.
    """

    class DataType(models.TextChoices):
        TEXT = "text", "Text"
        LONG_TEXT = "long_text", "Long text"
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        NUMBER = "number", "Number"
        DATE = "date", "Date"
        URL = "url", "URL"

    class TargetEntity(models.TextChoices):
        DEPARTMENT = "department", "Department / school / centre"
        PERSON = "person", "Faculty / staff / officer"
        BOTH = "both", "Both"
        METADATA = "metadata", "Reference only"

    class CanonicalField(models.TextChoices):
        SERIAL_NUMBER = "serial_number", "Serial number"
        DEPARTMENT_NAME = "department_name", "Department / school / centre name"
        DEPARTMENT_CODE = "department_code", "Department code"
        DEPARTMENT_TYPE = "department_type", "Department type"
        DEPARTMENT_OVERVIEW = "department_overview", "Department overview"
        DEPARTMENT_EMAIL = "department_email", "Department email"
        DEPARTMENT_PHONE = "department_phone", "Department phone"
        SCHOOL_NAME = "school_name", "School / faculty name"
        EMPLOYEE_NAME = "employee_name", "Employee name"
        DESIGNATION = "designation", "Designation"
        EMAIL = "email", "Person email"
        MOBILE = "mobile", "Person mobile"
        TEACHING_YEARS = "teaching_years", "Teaching years"
        EMPLOYEE_CODE = "employee_code", "Employee code"
        EMPLOYEE_CATEGORY = "employee_category", "Employee category"
        PROFILE_TYPE = "profile_type", "Profile type"
        QUALIFICATION = "qualification", "Qualification"
        SPECIALIZATION = "specialization", "Specialization"
        RESEARCH_AREA = "research_area", "Research area"
        TEACHING_SUBJECTS = "teaching_subjects", "Teaching subjects"
        OFFICE_ROOM = "office_room", "Office room"
        PROFILE_URL = "profile_url", "Profile URL"
        PHOTO_URL = "photo_url", "Photo URL"
        ORCID = "orcid", "ORCID"
        GOOGLE_SCHOLAR_URL = "google_scholar_url", "Google Scholar URL"
        JOINING_YEAR = "joining_year", "Joining year"
        DISPLAY_ORDER = "display_order", "Display order"
        OTHER = "other", "Other / custom"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="master_data_columns")
    column_key = models.SlugField(max_length=96)
    label = models.CharField(max_length=160)
    canonical_field = models.CharField(max_length=64, choices=CanonicalField.choices, default=CanonicalField.OTHER)
    target_entity = models.CharField(max_length=24, choices=TargetEntity.choices, default=TargetEntity.PERSON)
    data_type = models.CharField(max_length=24, choices=DataType.choices, default=DataType.TEXT)
    is_required = models.BooleanField(default=False)
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    sequence = models.PositiveIntegerField(default=100)
    help_text = models.TextField(blank=True)
    sample_value = models.CharField(max_length=255, blank=True)
    aliases = models.JSONField(default=list, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["sequence", "label"]
        constraints = [models.UniqueConstraint(fields=["tenant", "column_key"], name="uniq_master_data_column_tenant_key")]

    def __str__(self):
        return f"{self.tenant_id}:{self.label}"


class Department(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=128)
    code = models.CharField(max_length=32, blank=True)
    description = models.TextField(blank=True)
    extra_data = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "slug"], name="uniq_department_tenant_slug")]

    def __str__(self):
        return self.name


class Program(BaseModel):
    class Level(models.TextChoices):
        UG = "ug"
        PG = "pg"
        DIPLOMA = "diploma"
        CERTIFICATE = "certificate"
        PHD = "phd"
        OTHER = "other"

    class Mode(models.TextChoices):
        REGULAR = "regular"
        DISTANCE = "distance"
        ONLINE = "online"
        HYBRID = "hybrid"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="programs")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name="programs")
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=32)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.UG)
    duration_text = models.CharField(max_length=64, blank=True)
    mode = models.CharField(max_length=16, choices=Mode.choices, default=Mode.REGULAR)
    status = models.CharField(max_length=16, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="uniq_program_tenant_code")]

    def __str__(self):
        return self.name


class AcademicCalendar(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="academic_calendars")
    academic_year = models.CharField(max_length=16)  # e.g. "2025-26"
    title = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    file_asset = models.ForeignKey("documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "academic_year"], name="uniq_calendar_tenant_year")]


class FeeStructure(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="fee_structures")
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="fee_structures")
    academic_year = models.CharField(max_length=16)
    components = models.JSONField(default=list, blank=True)  # [{"head": "Tuition", "amount_inr": 25000}, ...]
    total_amount_inr = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "program", "academic_year"], name="uniq_fee_tenant_program_year"
            )
        ]


class MasterDataImportBatch(BaseModel):
    """Saved report for a master-data preview or committed import.

    The uploaded workbook itself is not stored here. This model stores the
    tenant-scoped import report so an institution can review who uploaded what,
    what rows passed validation, and what records were created or updated.
    """

    class SourceFormat(models.TextChoices):
        CSV = "csv", "CSV"
        XLSX = "xlsx", "Excel workbook"

    class Mode(models.TextChoices):
        PREVIEW = "preview", "Preview / dry run"
        IMPORT = "import", "Committed import"

    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="master_data_import_batches")
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="master_data_import_batches")
    source_format = models.CharField(max_length=12, choices=SourceFormat.choices)
    original_filename = models.CharField(max_length=255, blank=True)
    mode = models.CharField(max_length=16, choices=Mode.choices, default=Mode.PREVIEW)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.COMPLETED)
    dry_run = models.BooleanField(default=True)
    generate_pages = models.BooleanField(default=True)
    publish_pages = models.BooleanField(default=False)
    update_existing = models.BooleanField(default=True)
    rows_seen = models.PositiveIntegerField(default=0)
    rows_ready = models.PositiveIntegerField(default=0)
    rows_imported = models.PositiveIntegerField(default=0)
    departments_created = models.PositiveIntegerField(default=0)
    departments_updated = models.PositiveIntegerField(default=0)
    people_created = models.PositiveIntegerField(default=0)
    people_updated = models.PositiveIntegerField(default=0)
    pages_created = models.PositiveIntegerField(default=0)
    pages_updated = models.PositiveIntegerField(default=0)
    columns_seen = models.JSONField(default=list, blank=True)
    validation_errors = models.JSONField(default=list, blank=True)
    skipped_rows = models.JSONField(default=list, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    preview_rows = models.JSONField(default=list, blank=True)
    report = models.JSONField(default=dict, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "created_at"], name="idx_mdi_tenant_created"),
            models.Index(fields=["tenant", "mode"], name="idx_mdi_tenant_mode"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.mode}:{self.original_filename or self.id}"
