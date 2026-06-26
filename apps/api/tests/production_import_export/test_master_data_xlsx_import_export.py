from datetime import timedelta
from io import BytesIO, StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from apps.academics.models import Department, MasterDataImportBatch
from apps.audit.models import AuditLog
from apps.people.models import PeopleProfile
from apps.public_site.models import ContentStatus, PublicPage
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "p4.heiplatform.local"


def _xlsx_upload(rows, *, name="master-data.xlsx"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Departments and People"
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    buffer.name = name
    return buffer


class MasterDataXlsxImportExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="P4 University",
            slug="p4",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="Other University",
            slug="other-p4",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-p4@example.com", "TENANT_ADMIN")
        cls.other_admin = create_member(cls.other_tenant, "other-admin-p4@example.com", "TENANT_ADMIN")

    def _client(self, user=None, host=HOST):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        client.defaults["HTTP_HOST"] = host
        return client

    def test_xlsx_sample_download_is_real_workbook(self):
        response = self._client().get("/api/v1/master-data/sample.xlsx")
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml.sheet", response["Content-Type"])
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Departments and People", workbook.sheetnames)
        headers = [cell.value for cell in next(workbook["Departments and People"].iter_rows(max_row=1))]
        self.assertIn("Department/Schools/centers", headers)
        self.assertIn("Employee", headers)

    def test_xlsx_preview_saves_dry_run_batch_without_importing(self):
        upload = _xlsx_upload([
            ["S.No.", "Department/Schools/centers", "Employee", "Designation", "Email", "Mobile", "Teaching Years", "Employee code"],
            [1, "Department of Botany", "Dr. E. Rao", "Professor", "botany@example.edu", "9876543220", 11, "BOT001"],
        ])
        response = self._client().post(
            "/api/v1/master-data/preview/",
            {"file": upload, "generate_pages": "true"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source_format"], "xlsx")
        self.assertEqual(response.data["rows_ready"], 1)
        self.assertTrue(response.data["is_preview"])
        self.assertTrue(response.data["import_batch_id"])
        self.assertFalse(Department.objects.filter(tenant=self.tenant, slug="department-of-botany").exists())
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertEqual(batch.tenant, self.tenant)
        self.assertEqual(batch.mode, MasterDataImportBatch.Mode.PREVIEW)
        self.assertTrue(batch.dry_run)
        self.assertEqual(batch.source_format, MasterDataImportBatch.SourceFormat.XLSX)

    def test_xlsx_import_creates_records_and_saved_report(self):
        upload = _xlsx_upload([
            ["S.No.", "Department/Schools/centers", "Employee", "Designation", "Email", "Mobile", "Teaching Years", "Employee code", "Research Area"],
            [1, "Department of Botany", "Dr. E. Rao", "Professor", "botany@example.edu", "9876543220", 11, "BOT001", "Plant physiology"],
        ])
        response = self._client().post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "true", "publish_pages": "false"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rows_imported"], 1)
        self.assertEqual(response.data["departments_created"], 1)
        department = Department.objects.get(tenant=self.tenant, slug="department-of-botany")
        person = PeopleProfile.objects.get(tenant=self.tenant, employee_code="BOT001")
        self.assertEqual(person.department, department)
        self.assertEqual(person.extra_data["Research Area"], "Plant physiology")
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertEqual(batch.mode, MasterDataImportBatch.Mode.IMPORT)
        self.assertFalse(batch.dry_run)
        self.assertEqual(batch.rows_imported, 1)
        self.assertEqual(batch.report["rows_imported"], 1)

    def test_xlsx_validation_errors_are_row_and_column_level(self):
        upload = _xlsx_upload([
            ["S.No.", "Department/Schools/centers", "Employee", "Email", "Teaching Years", "Employee code"],
            [1, "Department of Zoology", "Dr. Bad Email", "not-an-email", "abc", "ZOO001"],
        ])
        response = self._client().post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "false"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rows_imported"], 0)
        self.assertEqual(len(response.data["validation_errors"]), 2)
        columns = {item["column"] for item in response.data["validation_errors"]}
        self.assertEqual(columns, {"Email", "Teaching Years"})
        self.assertFalse(PeopleProfile.objects.filter(tenant=self.tenant, employee_code="ZOO001").exists())
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertEqual(batch.status, MasterDataImportBatch.Status.FAILED)

    def test_import_batch_list_and_detail_are_tenant_scoped(self):
        upload = _xlsx_upload([
            ["Department/Schools/centers", "Employee", "Email"],
            ["Department of Music", "Dr. F. Khan", "music@example.edu"],
        ])
        response = self._client().post("/api/v1/master-data/preview/", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, 200)
        batch_id = response.data["import_batch_id"]

        other_client = self._client(self.other_admin, host="other-p4.heiplatform.local")
        list_response = other_client.get("/api/v1/master-data/batches/")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.data, [])
        detail_response = other_client.get(f"/api/v1/master-data/batches/{batch_id}/")
        self.assertEqual(detail_response.status_code, 404)

    def test_export_xlsx_contains_current_departments_and_people(self):
        department = Department.objects.create(tenant=self.tenant, name="Department of History", slug="department-of-history", code="HIS")
        PeopleProfile.objects.create(
            tenant=self.tenant,
            department=department,
            full_name="Dr. G. Verma",
            designation="Associate Professor",
            email="history@example.edu",
            employee_code="HIS001",
        )
        response = self._client().get("/api/v1/master-data/export.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        sheet = workbook["Departments and People"]
        rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
        self.assertIn("Department/Schools/centers", rows[0])
        flattened = [str(value) for row in rows for value in row if value is not None]
        self.assertIn("Department of History", flattened)
        self.assertIn("Dr. G. Verma", flattened)

    def test_export_xlsx_contains_tenant_scoped_page_inventory(self):
        own_page = PublicPage.objects.create(
            tenant=self.tenant,
            title="IQAC",
            slug="iqac",
            page_type_key="iqac_page",
            status=ContentStatus.PUBLISHED,
            summary="Internal Quality Assurance Cell",
            seo_title="IQAC Cell",
        )
        PublicPage.objects.create(
            tenant=self.other_tenant,
            title="Other University Secret Page",
            slug="other-secret",
            page_type_key="generic_page",
            status=ContentStatus.DRAFT,
        )

        response = self._client().get("/api/v1/master-data/export.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Page Inventory", workbook.sheetnames)
        rows = list(workbook["Page Inventory"].iter_rows(values_only=True))
        headers = list(rows[0])
        self.assertIn("Page ID", headers)
        self.assertIn("Page Type", headers)
        flattened = [str(value) for row in rows for value in row if value is not None]
        self.assertIn(str(own_page.id), flattened)
        self.assertIn("IQAC", flattened)
        self.assertIn("iqac_page", flattened)
        self.assertNotIn("Other University Secret Page", flattened)

    def test_import_batch_report_tracks_mutations_and_reconciliation(self):
        upload = _xlsx_upload([
            ["S.No.", "Department/Schools/centers", "Employee", "Designation", "Email", "Employee code"],
            [1, "Department of Sanskrit", "Dr. H. Mishra", "Professor", "sanskrit@example.edu", "SAN001"],
        ])
        response = self._client().post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "false"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertIn("mutation_log", batch.report)
        self.assertIn("reconciliation", batch.report)
        self.assertEqual(batch.report["reconciliation"]["created_records"], 2)
        models = {entry["model"] for entry in batch.report["mutation_log"]}
        self.assertIn("academics.department", models)
        self.assertIn("people.profile", models)
        self.assertEqual(batch.report["sheet_counters"], {"Departments and People": 2})

    def test_import_batch_paginated_filters_and_summary_payloads(self):
        good_upload = _xlsx_upload([
            ["Department/Schools/centers", "Employee", "Email"],
            ["Department of Fine Arts", "Dr. Good", "finearts@example.edu"],
        ], name="good-batch.xlsx")
        good_response = self._client().post("/api/v1/master-data/preview/", {"file": good_upload}, format="multipart")
        self.assertEqual(good_response.status_code, 200)

        bad_upload = _xlsx_upload([
            ["Department/Schools/centers", "Employee", "Email"],
            ["Department of Broken", "Dr. Bad", "not-an-email"],
        ], name="bad-batch.xlsx")
        bad_response = self._client().post("/api/v1/master-data/import/", {"file": bad_upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(bad_response.status_code, 200)
        bad_batch_id = bad_response.data["import_batch_id"]

        page_response = self._client().get("/api/v1/master-data/batches/?paginated=1&page_size=1")
        self.assertEqual(page_response.status_code, 200)
        self.assertGreaterEqual(page_response.data["count"], 2)
        self.assertEqual(page_response.data["page_size"], 1)
        self.assertEqual(len(page_response.data["results"]), 1)
        self.assertIn("summary", page_response.data["results"][0])

        error_response = self._client().get(
            f"/api/v1/master-data/batches/?paginated=1&mode=import&source_format=xlsx&status=failed&has_errors=true&date_from={timezone.localdate().isoformat()}"
        )
        self.assertEqual(error_response.status_code, 200)
        self.assertEqual(error_response.data["count"], 1)
        batch = error_response.data["results"][0]
        self.assertEqual(batch["id"], bad_batch_id)
        self.assertTrue(batch["summary"]["has_validation_errors"])
        self.assertEqual(batch["summary"]["validation_error_count"], 1)
        self.assertTrue(batch["issues_by_sheet"])

        detail_response = self._client().get(f"/api/v1/master-data/batches/{bad_batch_id}/")
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data["summary"]["validation_error_count"], 1)
        self.assertGreaterEqual(detail_response.data["summary"]["issue_count"], 1)
        self.assertEqual(detail_response.data["issues_by_sheet"][0]["sheet"], "Departments and People")

    def test_import_batch_error_report_json_is_tenant_scoped(self):
        upload = _xlsx_upload([
            ["Department/Schools/centers", "Employee", "Email"],
            ["Department of Invalid", "Dr. Bad", "not-an-email"],
        ])
        response = self._client().post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "false"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        batch_id = response.data["import_batch_id"]
        report_response = self._client().get(f"/api/v1/master-data/batches/{batch_id}/error-report.json")
        self.assertEqual(report_response.status_code, 200)
        self.assertEqual(report_response.data["import_batch_id"], batch_id)
        self.assertEqual(report_response.data["validation_errors"][0]["column"], "Email")
        other_client = self._client(self.other_admin, host="other-p4.heiplatform.local")
        other_response = other_client.get(f"/api/v1/master-data/batches/{batch_id}/error-report.json")
        self.assertEqual(other_response.status_code, 404)

    def test_rollback_deletes_created_records_but_not_cross_tenant_batches(self):
        upload = _xlsx_upload([
            ["Department/Schools/centers", "Employee", "Email", "Employee code"],
            ["Department of Philosophy", "Dr. I. Sen", "philosophy@example.edu", "PHIL001"],
        ])
        response = self._client().post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "false"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        batch_id = response.data["import_batch_id"]
        self.assertTrue(Department.objects.filter(tenant=self.tenant, slug="department-of-philosophy").exists())
        self.assertTrue(PeopleProfile.objects.filter(tenant=self.tenant, employee_code="PHIL001").exists())

        other_client = self._client(self.other_admin, host="other-p4.heiplatform.local")
        other_response = other_client.post(f"/api/v1/master-data/batches/{batch_id}/rollback/")
        self.assertEqual(other_response.status_code, 404)

        rollback_response = self._client().post(f"/api/v1/master-data/batches/{batch_id}/rollback/")
        self.assertEqual(rollback_response.status_code, 200)
        self.assertEqual(rollback_response.data["status"], "completed")
        self.assertEqual(rollback_response.data["deleted_count"], 2)
        self.assertFalse(Department.objects.filter(tenant=self.tenant, slug="department-of-philosophy").exists())
        self.assertFalse(PeopleProfile.objects.filter(tenant=self.tenant, employee_code="PHIL001").exists())
        batch = MasterDataImportBatch.objects.get(pk=batch_id)
        self.assertEqual(batch.report["rollback"]["status"], "completed")

    def _batch(self, *, tenant=None, mode=MasterDataImportBatch.Mode.PREVIEW, dry_run=True, filename="batch.xlsx"):
        return MasterDataImportBatch.objects.create(
            tenant=tenant or self.tenant,
            actor=self.admin,
            source_format=MasterDataImportBatch.SourceFormat.XLSX,
            original_filename=filename,
            mode=mode,
            dry_run=dry_run,
            status=MasterDataImportBatch.Status.COMPLETED,
        )

    def test_cleanup_import_batches_command_is_dry_run_and_tenant_scoped_by_default(self):
        old_preview = self._batch(filename="old-preview.xlsx")
        recent_preview = self._batch(filename="recent-preview.xlsx")
        other_old_preview = self._batch(tenant=self.other_tenant, filename="other-old-preview.xlsx")
        old_committed = self._batch(mode=MasterDataImportBatch.Mode.IMPORT, dry_run=False, filename="old-committed.xlsx")
        cutoff_age = timezone.now() - timedelta(days=45)
        MasterDataImportBatch.objects.filter(pk__in=[old_preview.pk, other_old_preview.pk, old_committed.pk]).update(created_at=cutoff_age)

        dry_run_out = StringIO()
        call_command(
            "cleanup_import_batches",
            "--older-than-days",
            "30",
            "--tenant-slug",
            self.tenant.slug,
            "--json",
            stdout=dry_run_out,
        )
        self.assertIn(str(old_preview.id), dry_run_out.getvalue())
        self.assertNotIn(str(other_old_preview.id), dry_run_out.getvalue())
        self.assertNotIn(str(old_committed.id), dry_run_out.getvalue())
        self.assertTrue(MasterDataImportBatch.objects.filter(pk=old_preview.pk).exists())

        delete_out = StringIO()
        call_command(
            "cleanup_import_batches",
            "--older-than-days",
            "30",
            "--tenant-slug",
            self.tenant.slug,
            "--delete",
            stdout=delete_out,
        )
        self.assertFalse(MasterDataImportBatch.objects.filter(pk=old_preview.pk).exists())
        self.assertTrue(MasterDataImportBatch.objects.filter(pk=recent_preview.pk).exists())
        self.assertTrue(MasterDataImportBatch.objects.filter(pk=other_old_preview.pk).exists())
        self.assertTrue(MasterDataImportBatch.objects.filter(pk=old_committed.pk).exists())

    def test_preview_batch_delete_endpoint_rejects_committed_and_cross_tenant_batches(self):
        preview = self._batch(filename="delete-preview.xlsx")
        committed = self._batch(mode=MasterDataImportBatch.Mode.IMPORT, dry_run=False, filename="committed.xlsx")

        other_client = self._client(self.other_admin, host="other-p4.heiplatform.local")
        other_response = other_client.delete(f"/api/v1/master-data/batches/{preview.id}/")
        self.assertEqual(other_response.status_code, 404)

        committed_response = self._client().delete(f"/api/v1/master-data/batches/{committed.id}/")
        self.assertEqual(committed_response.status_code, 400)
        self.assertTrue(MasterDataImportBatch.objects.filter(pk=committed.pk).exists())

        preview_response = self._client().delete(f"/api/v1/master-data/batches/{preview.id}/")
        self.assertEqual(preview_response.status_code, 200)
        self.assertEqual(preview_response.data["status"], "deleted")
        self.assertFalse(MasterDataImportBatch.objects.filter(pk=preview.pk).exists())


def _multi_sheet_xlsx_upload(*, departments=None, programmes=None, fees=None, name="academic-master-data.xlsx"):
    workbook = Workbook()
    department_sheet = workbook.active
    department_sheet.title = "Departments and People"
    for row in (departments or [["Department/Schools/centers", "Department Code"], ["Department of Physics", "PHY"]]):
        department_sheet.append(row)
    if programmes is not None:
        programme_sheet = workbook.create_sheet("Programmes")
        for row in programmes:
            programme_sheet.append(row)
    if fees is not None:
        fee_sheet = workbook.create_sheet("Fee Structures")
        for row in fees:
            fee_sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    buffer.name = name
    return buffer


class MasterDataXlsxProgrammeFeeImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="P4 Programmes University",
            slug="p4-programmes",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-p4-programmes@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        client.defaults["HTTP_HOST"] = "p4-programmes.heiplatform.local"
        return client

    def test_xlsx_sample_and_export_include_programmes_and_fee_sheets(self):
        response = self._client().get("/api/v1/master-data/sample.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Programmes", workbook.sheetnames)
        self.assertIn("Fee Structures", workbook.sheetnames)
        programme_headers = [cell.value for cell in next(workbook["Programmes"].iter_rows(max_row=1))]
        fee_headers = [cell.value for cell in next(workbook["Fee Structures"].iter_rows(max_row=1))]
        self.assertIn("Programme Code", programme_headers)
        self.assertIn("Amount INR", fee_headers)

    def test_xlsx_import_creates_programmes_and_fee_structures(self):
        from apps.academics.models import FeeStructure, Program

        upload = _multi_sheet_xlsx_upload(
            departments=[
                ["Department/Schools/centers", "Department Code"],
                ["Department of Physics", "PHY"],
            ],
            programmes=[
                ["Department Code", "Department/Schools/centers", "Programme Name", "Programme Code", "Level", "Duration", "Mode", "Status"],
                ["PHY", "Department of Physics", "B.Sc. Physics", "BSC-PHY", "UG", "3 Years", "Regular", "Active"],
            ],
            fees=[
                ["Programme Code", "Academic Year", "Fee Head", "Amount INR", "Notes"],
                ["BSC-PHY", "2026-27", "Tuition Fee", "12000", "Annual component"],
                ["BSC-PHY", "2026-27", "Laboratory Fee", "3000", "Annual component"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["validation_errors"], [])
        self.assertEqual(response.data["programmes_created"], 1)
        self.assertEqual(response.data["fee_structures_created"], 1)
        programme = Program.objects.get(tenant=self.tenant, code="BSC-PHY")
        self.assertEqual(programme.department.code, "PHY")
        self.assertEqual(programme.level, Program.Level.UG)
        fee = FeeStructure.objects.get(tenant=self.tenant, program=programme, academic_year="2026-27")
        self.assertEqual(str(fee.total_amount_inr), "15000.00")
        self.assertEqual(len(fee.components), 2)
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertEqual(batch.report["programmes_created"], 1)
        self.assertEqual(batch.report["fee_structures_created"], 1)

    def test_xlsx_programme_invalid_department_does_not_block_valid_department_import(self):
        from apps.academics.models import Program

        upload = _multi_sheet_xlsx_upload(
            departments=[
                ["Department/Schools/centers", "Department Code"],
                ["Department of Mathematics", "MATH"],
            ],
            programmes=[
                ["Department Code", "Programme Name", "Programme Code", "Level", "Duration", "Mode"],
                ["MISSING", "B.Sc. Missing", "BSC-MISSING", "UG", "3 Years", "Regular"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["departments_created"], 1)
        self.assertEqual(response.data["programmes_created"], 0)
        self.assertTrue(Department.objects.filter(tenant=self.tenant, code="MATH").exists())
        self.assertFalse(Program.objects.filter(tenant=self.tenant, code="BSC-MISSING").exists())
        self.assertEqual(response.data["validation_errors"][0]["column"], "Department Code")

    def test_xlsx_fee_invalid_programme_reference_is_reported(self):
        from apps.academics.models import FeeStructure

        upload = _multi_sheet_xlsx_upload(
            departments=[
                ["Department/Schools/centers", "Department Code"],
                ["Department of Commerce", "COM"],
            ],
            fees=[
                ["Programme Code", "Academic Year", "Fee Head", "Amount INR"],
                ["MISSING-PROG", "2026-27", "Tuition Fee", "10000"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["fee_structures_created"], 0)
        self.assertFalse(FeeStructure.objects.filter(tenant=self.tenant).exists())
        self.assertEqual(response.data["validation_errors"][0]["column"], "Programme Code")

    def test_export_xlsx_contains_programmes_and_fee_structures(self):
        from apps.academics.models import FeeStructure, Program

        department = Department.objects.create(tenant=self.tenant, name="Department of Economics", slug="department-of-economics", code="ECO")
        programme = Program.objects.create(tenant=self.tenant, department=department, name="M.A. Economics", code="MA-ECO", level=Program.Level.PG, duration_text="2 Years")
        FeeStructure.objects.create(
            tenant=self.tenant,
            program=programme,
            academic_year="2026-27",
            components=[{"head": "Tuition Fee", "amount_inr": "18000"}],
            total_amount_inr="18000",
        )
        response = self._client().get("/api/v1/master-data/export.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        programme_values = [str(value) for row in workbook["Programmes"].iter_rows(values_only=True) for value in row if value is not None]
        fee_values = [str(value) for row in workbook["Fee Structures"].iter_rows(values_only=True) for value in row if value is not None]
        self.assertIn("MA-ECO", programme_values)
        self.assertIn("M.A. Economics", programme_values)
        self.assertIn("Tuition Fee", fee_values)
        self.assertIn("18000", fee_values)


def _governance_xlsx_upload(*, committees=None, facilities=None, name="governance-master-data.xlsx"):
    workbook = Workbook()
    department_sheet = workbook.active
    department_sheet.title = "Departments and People"
    department_sheet.append(["Department/Schools/centers", "Department Code"])
    department_sheet.append(["Administration", "ADMIN"])
    if committees is not None:
        committee_sheet = workbook.create_sheet("Committees and Cells")
        for row in committees:
            committee_sheet.append(row)
    if facilities is not None:
        facility_sheet = workbook.create_sheet("Facilities")
        for row in facilities:
            facility_sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    buffer.name = name
    return buffer


class MasterDataXlsxCommitteeFacilityImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="P4 Governance University",
            slug="p4-governance",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-p4-governance@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        client.defaults["HTTP_HOST"] = "p4-governance.heiplatform.local"
        return client

    def test_xlsx_sample_includes_committees_and_facilities_sheets(self):
        response = self._client().get("/api/v1/master-data/sample.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Committees and Cells", workbook.sheetnames)
        self.assertIn("Facilities", workbook.sheetnames)
        committee_headers = [cell.value for cell in next(workbook["Committees and Cells"].iter_rows(max_row=1))]
        facility_headers = [cell.value for cell in next(workbook["Facilities"].iter_rows(max_row=1))]
        self.assertIn("Committee/Cell Name", committee_headers)
        self.assertIn("Facility Name", facility_headers)

    def test_xlsx_import_creates_committee_members_and_facility_page(self):
        from apps.committees.models import Committee, CommitteeMember
        from apps.public_site.models import ContentStatus, PublicPage

        upload = _governance_xlsx_upload(
            committees=[
                ["Committee Code", "Committee/Cell Name", "Committee Type", "Description", "Member Name", "Member Role", "Member Email", "Member Employee Code", "Sequence", "Status"],
                ["IQAC", "Internal Quality Assurance Cell", "IQAC", "Quality assurance body", "Dr. A. Kumar", "Coordinator", "iqac@example.edu", "IQAC001", "1", "Active"],
            ],
            facilities=[
                ["Facility Code", "Facility Name", "Facility Category", "Description", "Location", "Contact Person", "Contact Email", "Contact Phone", "Status"],
                ["LIB", "Central Library", "Library", "Library and digital resources", "Academic Block", "Librarian", "library@example.edu", "07682-123456", "Published"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["validation_errors"], [])
        self.assertEqual(response.data["committees_created"], 1)
        self.assertEqual(response.data["committee_members_created"], 1)
        self.assertEqual(response.data["facilities_created"], 1)
        committee = Committee.objects.get(tenant=self.tenant, code="IQAC")
        self.assertEqual(committee.committee_type, Committee.CommitteeType.IQAC)
        member = CommitteeMember.objects.get(tenant=self.tenant, committee=committee)
        self.assertEqual(member.person.employee_code, "IQAC001")
        self.assertEqual(member.role_in_committee, "Coordinator")
        page = PublicPage.objects.get(tenant=self.tenant, slug="facility-lib")
        self.assertEqual(page.page_type_key, "central_facility_page")
        self.assertEqual(page.status, ContentStatus.PUBLISHED)
        self.assertEqual(page.structured_content["facilities"][0]["location"], "Academic Block")
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertEqual(batch.report["committees_created"], 1)
        self.assertEqual(batch.report["facilities_created"], 1)

    def test_invalid_committee_and_facility_rows_are_skipped_without_blocking_valid_department(self):
        from apps.committees.models import Committee
        from apps.public_site.models import PublicPage

        upload = _governance_xlsx_upload(
            committees=[
                ["Committee Code", "Committee/Cell Name", "Member Email"],
                ["BAD", "", "not-an-email"],
            ],
            facilities=[
                ["Facility Name", "Contact Email"],
                ["", "not-an-email"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["departments_created"], 1)
        self.assertEqual(response.data["committees_created"], 0)
        self.assertEqual(response.data["facilities_created"], 0)
        self.assertFalse(Committee.objects.filter(tenant=self.tenant, code="BAD").exists())
        self.assertFalse(PublicPage.objects.filter(tenant=self.tenant, page_type_key="central_facility_page").exists())
        columns = {item["column"] for item in response.data["validation_errors"]}
        self.assertIn("Committee/Cell Name", columns)
        self.assertIn("Member Email", columns)
        self.assertIn("Facility Name", columns)
        self.assertIn("Contact Email", columns)

    def test_export_xlsx_contains_committees_and_facilities(self):
        from apps.committees.models import Committee, CommitteeMember
        from apps.people.models import PeopleProfile
        from apps.public_site.models import ContentStatus, PublicPage

        committee = Committee.objects.create(
            tenant=self.tenant,
            code="ICC",
            name="Internal Complaints Committee",
            committee_type=Committee.CommitteeType.ICC,
            description="Statutory committee",
        )
        person = PeopleProfile.objects.create(tenant=self.tenant, full_name="Dr. B. Sharma", email="icc@example.edu", employee_code="ICC001")
        CommitteeMember.objects.create(tenant=self.tenant, committee=committee, person=person, role_in_committee="Convener", sequence=1)
        PublicPage.objects.create(
            tenant=self.tenant,
            slug="facility-sports",
            title="Sports Complex",
            page_type_key="central_facility_page",
            status=ContentStatus.PUBLISHED,
            structured_content={
                "overview": "Sports facility",
                "facilities": [{"name": "Sports Complex", "category": "Sports", "description": "Indoor and outdoor sports", "location": "Sports Ground"}],
                "contact_person": "Sports Officer",
            },
        )
        response = self._client().get("/api/v1/master-data/export.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Committees and Cells", workbook.sheetnames)
        self.assertIn("Facilities", workbook.sheetnames)
        committee_values = [str(value) for row in workbook["Committees and Cells"].iter_rows(values_only=True) for value in row if value is not None]
        facility_values = [str(value) for row in workbook["Facilities"].iter_rows(values_only=True) for value in row if value is not None]
        self.assertIn("ICC", committee_values)
        self.assertIn("Dr. B. Sharma", committee_values)
        self.assertIn("Sports Complex", facility_values)
        self.assertIn("Sports Ground", facility_values)


def _documents_disclosures_xlsx_upload(*, categories=None, documents=None, disclosure_items=None, attachments=None, name="document-disclosure-master-data.xlsx"):
    workbook = Workbook()
    # Keep the default sheet as an instruction-like sheet so document-only imports
    # do not need a department row.
    instructions = workbook.active
    instructions.title = "Instructions"
    instructions.append(["Instruction", "Details"])
    instructions.append(["Rule", "Document/disclosure import test workbook"])
    if categories is not None:
        category_sheet = workbook.create_sheet("Document Categories")
        for row in categories:
            category_sheet.append(row)
    if documents is not None:
        document_sheet = workbook.create_sheet("Documents")
        for row in documents:
            document_sheet.append(row)
    if disclosure_items is not None:
        item_sheet = workbook.create_sheet("Disclosure Items")
        for row in disclosure_items:
            item_sheet.append(row)
    if attachments is not None:
        attachment_sheet = workbook.create_sheet("Disclosure Attachments")
        for row in attachments:
            attachment_sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    buffer.name = name
    return buffer


class MasterDataXlsxDocumentDisclosureImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="P4 Documents University",
            slug="p4-docs",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="Other Documents University",
            slug="other-p4-docs",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-p4-docs@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        client.defaults["HTTP_HOST"] = "p4-docs.heiplatform.local"
        return client

    def test_xlsx_sample_includes_document_and_disclosure_sheets(self):
        response = self._client().get("/api/v1/master-data/sample.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Document Categories", workbook.sheetnames)
        self.assertIn("Documents", workbook.sheetnames)
        self.assertIn("Disclosure Items", workbook.sheetnames)
        self.assertIn("Disclosure Attachments", workbook.sheetnames)
        document_headers = [cell.value for cell in next(workbook["Documents"].iter_rows(max_row=1))]
        attachment_headers = [cell.value for cell in next(workbook["Disclosure Attachments"].iter_rows(max_row=1))]
        self.assertIn("Document Ref", document_headers)
        self.assertIn("Disclosure Code", attachment_headers)

    def test_xlsx_import_creates_document_metadata_and_disclosure_mapping(self):
        from apps.disclosures.models import TenantDisclosureDocument, TenantDisclosureItem, TenantDisclosureVersion
        from apps.documents.models import DocumentCategory, FileAsset

        upload = _documents_disclosures_xlsx_upload(
            categories=[
                ["Category Key", "Category Name", "Description", "Audience", "Public By Default", "Sequence", "Active"],
                ["ugc-disclosures", "UGC Disclosures", "Compliance documents", "compliance", "Yes", "10", "Yes"],
            ],
            documents=[
                ["Document Ref", "Document Title", "Original Filename", "Category Key", "Visibility", "MIME Type", "Size Bytes", "Description", "Tags"],
                ["ACT-STATUTES-2026", "Act and Statutes", "act-statutes.pdf", "ugc-disclosures", "tenant_private", "application/pdf", "0", "Act and statutes metadata", "ugc; statutes"],
            ],
            disclosure_items=[
                ["Disclosure Code", "Title", "Content Body", "Status", "Applicability", "Structured Data JSON", "External Links JSON", "Change Summary"],
                ["UGC-A-02", "Act and Statutes", "Attach the latest statutory document.", "draft", "applicable", "{}", "[]", "Imported draft"],
            ],
            attachments=[
                ["Disclosure Code", "Document Ref", "Document Label", "Is Primary"],
                ["UGC-A-02", "ACT-STATUTES-2026", "Act and Statutes PDF", "Yes"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["validation_errors"], [])
        self.assertEqual(response.data["document_categories_created"], 1)
        self.assertEqual(response.data["documents_created"], 1)
        self.assertEqual(response.data["disclosure_items_created"] + response.data["disclosure_items_updated"], 1)
        self.assertEqual(response.data["disclosure_documents_created"], 1)

        category = DocumentCategory.objects.get(tenant=self.tenant, key="ugc-disclosures")
        asset = FileAsset.objects.get(tenant=self.tenant, metadata__import_ref="ACT-STATUTES-2026")
        self.assertEqual(asset.category, category)
        self.assertEqual(asset.visibility, FileAsset.Visibility.TENANT_PRIVATE)
        self.assertEqual(asset.metadata["title"], "Act and Statutes")
        item = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-02")
        version = item.versions.get(status=TenantDisclosureVersion.Status.DRAFT)
        attachment = TenantDisclosureDocument.objects.get(tenant=self.tenant, version=version)
        self.assertEqual(attachment.file_asset, asset)
        self.assertTrue(attachment.is_primary)
        batch = MasterDataImportBatch.objects.get(pk=response.data["import_batch_id"])
        self.assertEqual(batch.report["documents_created"], 1)
        self.assertEqual(batch.report["disclosure_documents_created"], 1)

    def test_xlsx_export_contains_documents_and_disclosure_mappings_without_urls(self):
        from apps.disclosures.models import DisclosureItemDefinition, TenantDisclosureDocument, TenantDisclosureItem, TenantDisclosureVersion
        from apps.documents.models import DocumentCategory, FileAsset

        category = DocumentCategory.objects.create(
            tenant=self.tenant,
            key="academic-documents",
            name="Academic Documents",
            audience=DocumentCategory.Audience.PUBLIC,
        )
        asset = FileAsset.objects.create(
            tenant=self.tenant,
            category=category,
            original_filename="calendar.pdf",
            mime_type="application/pdf",
            size_bytes=123,
            visibility=FileAsset.Visibility.RESTRICTED,
            metadata={"import_ref": "ACADEMIC-CALENDAR-2026", "title": "Academic Calendar"},
        )
        definition = DisclosureItemDefinition.objects.get(code="UGC-C-02")
        item, _ = TenantDisclosureItem.objects.update_or_create(tenant=self.tenant, definition=definition, defaults={"status": TenantDisclosureItem.Status.DRAFT})
        version = TenantDisclosureVersion.objects.create(
            tenant=self.tenant,
            item=item,
            version_number=1,
            title="Academic Calendar",
            content_body="Calendar draft",
            status=TenantDisclosureVersion.Status.DRAFT,
        )
        TenantDisclosureDocument.objects.create(tenant=self.tenant, version=version, file_asset=asset, document_label="Calendar", is_primary=True)

        response = self._client().get("/api/v1/master-data/export.xlsx")
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Document Categories", workbook.sheetnames)
        self.assertIn("Documents", workbook.sheetnames)
        self.assertIn("Disclosure Items", workbook.sheetnames)
        self.assertIn("Disclosure Attachments", workbook.sheetnames)
        document_headers = [cell.value for cell in next(workbook["Documents"].iter_rows(max_row=1))]
        self.assertNotIn("Public URL", document_headers)
        values = [str(value) for sheet_name in ["Document Categories", "Documents", "Disclosure Items", "Disclosure Attachments"] for row in workbook[sheet_name].iter_rows(values_only=True) for value in row if value is not None]
        self.assertIn("academic-documents", values)
        self.assertIn("ACADEMIC-CALENDAR-2026", values)
        self.assertIn("UGC-C-02", values)
        self.assertIn("Calendar", values)

    def test_xlsx_preview_rejects_invalid_document_and_disclosure_references(self):
        from apps.documents.models import FileAsset

        upload = _documents_disclosures_xlsx_upload(
            documents=[
                ["Document Ref", "Original Filename", "Category Key", "Visibility"],
                ["BAD-CATEGORY-DOC", "bad-category.pdf", "missing-category", "public"],
                ["BAD-VISIBILITY-DOC", "bad-visibility.pdf", "", "world-readable"],
            ],
            attachments=[
                ["Disclosure Code", "Document Ref", "Document Label"],
                ["NOT-A-CODE", "BAD-CATEGORY-DOC", "Bad mapping"],
            ],
        )
        response = self._client().post("/api/v1/master-data/preview/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["documents_created"], 0)
        self.assertEqual(response.data["disclosure_documents_created"], 0)
        columns = {item["column"] for item in response.data["validation_errors"]}
        self.assertIn("Category Key", columns)
        self.assertIn("Visibility", columns)
        self.assertIn("Disclosure Code", columns)
        self.assertFalse(FileAsset.objects.filter(tenant=self.tenant, original_filename="bad-category.pdf").exists())

    def test_cross_tenant_file_asset_attachment_is_rejected(self):
        from apps.disclosures.models import TenantDisclosureDocument
        from apps.documents.models import FileAsset

        other_asset = FileAsset.objects.create(
            tenant=self.other_tenant,
            original_filename="other-tenant.pdf",
            mime_type="application/pdf",
            visibility=FileAsset.Visibility.PUBLIC,
        )
        upload = _documents_disclosures_xlsx_upload(
            attachments=[
                ["Disclosure Code", "File Asset ID", "Document Label", "Is Primary"],
                ["UGC-A-02", str(other_asset.id), "Other tenant asset", "Yes"],
            ],
        )
        response = self._client().post("/api/v1/master-data/import/", {"file": upload, "generate_pages": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["disclosure_documents_created"], 0)
        self.assertEqual(response.data["rows_imported"], 0)
        self.assertEqual(response.data["validation_errors"][0]["column"], "File Asset ID")
        self.assertIn("another institution", response.data["validation_errors"][0]["reason"])
        self.assertFalse(TenantDisclosureDocument.objects.filter(tenant=self.tenant, file_asset_id=other_asset.id).exists())


class AuditLogXlsxExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="P4 Audit Export University",
            slug="p4-audit-export",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="Other Audit University",
            slug="other-audit-export",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-p4-audit-export@example.com", "TENANT_ADMIN")
        cls.other_admin = create_member(cls.other_tenant, "other-admin-p4-audit-export@example.com", "TENANT_ADMIN")

    def _client(self, user=None, host="p4-audit-export.heiplatform.local"):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        client.defaults["HTTP_HOST"] = host
        return client

    def test_audit_log_export_xlsx_is_filterable_and_tenant_scoped(self):
        own_log = AuditLog.objects.create(
            tenant=self.tenant,
            actor_user=self.admin,
            action="master_data.import",
            object_type="academics.master_data_import_batch",
            ip_address="127.0.0.1",
        )
        AuditLog.objects.create(
            tenant=self.tenant,
            actor_user=self.admin,
            action="public_pages.publish",
            object_type="public_site.public_page",
        )
        AuditLog.objects.create(
            tenant=self.other_tenant,
            actor_user=self.other_admin,
            action="master_data.import",
            object_type="secret.other_tenant",
        )

        response = self._client().get("/api/v1/audit-logs/export.xlsx?action=master_data.import")
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml.sheet", response["Content-Type"])
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.assertIn("Audit Logs", workbook.sheetnames)
        rows = list(workbook["Audit Logs"].iter_rows(values_only=True))
        headers = list(rows[0])
        self.assertIn("Action", headers)
        flattened = [str(value) for row in rows for value in row if value is not None]
        self.assertIn(str(own_log.object_type), flattened)
        self.assertIn("master_data.import", flattened)
        self.assertNotIn("public_pages.publish", flattened)
        self.assertNotIn("secret.other_tenant", flattened)

    def test_audit_log_export_rejects_user_without_audit_permission(self):
        limited_user = create_member(self.tenant, "content-only-audit-export@example.com", "CONTENT_EDITOR")
        response = self._client(limited_user).get("/api/v1/audit-logs/export.xlsx")
        self.assertEqual(response.status_code, 403)
