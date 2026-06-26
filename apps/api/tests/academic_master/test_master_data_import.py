from io import BytesIO

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Department
from apps.people.models import PeopleProfile
from apps.public_site.models import PublicPage
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class MasterDataImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-master-data@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_template_exposes_sample_rows_and_custom_columns(self):
        response = self._client().get(
            "/api/v1/master-data/template/?extra_columns=Research Area,Office Room",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Department/Schools/centers", response.data["columns"])
        self.assertIn("Research Area", response.data["columns"])
        self.assertGreaterEqual(len(response.data["sample_rows"]), 1)

    def test_csv_import_creates_department_people_and_page(self):
        csv_text = (
            "S.No.,Department/Schools/centers,Employee,Designation,Email,Mobile,Teaching Years,Employee code,Research Area\n"
            "1,Department of Physics,Dr. A. Kumar,Professor,physics@example.edu,9876543210,12,PHY001,Condensed Matter\n"
        )
        upload = BytesIO(csv_text.encode("utf-8"))
        upload.name = "master-data.csv"
        response = self._client().post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "true", "publish_pages": "false"},
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rows_imported"], 1)
        department = Department.objects.get(tenant=self.tenant, slug="department-of-physics")
        self.assertEqual(department.extra_data["Research Area"], "Condensed Matter")
        person = PeopleProfile.objects.get(tenant=self.tenant, employee_code="PHY001")
        self.assertEqual(person.department, department)
        self.assertEqual(person.teaching_years, 12)
        self.assertTrue(PublicPage.objects.filter(tenant=self.tenant, slug="department-department-of-physics").exists())

    def test_schema_can_add_custom_column_and_preview_without_importing(self):
        client = self._client()
        schema_response = client.get("/api/v1/master-data/schema/", HTTP_HOST=HOST)
        self.assertEqual(schema_response.status_code, 200)
        self.assertIn("optional_column_suggestions", schema_response.data)
        self.assertTrue(any(column["label"] == "Department/Schools/centers" for column in schema_response.data["columns"]))

        add_response = client.post(
            "/api/v1/master-data/columns/",
            {
                "label": "Qualification",
                "canonical_field": "qualification",
                "target_entity": "person",
                "data_type": "text",
                "sequence": 95,
                "sample_value": "Ph.D.",
                "aliases": ["Highest Qualification"],
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(add_response.status_code, 201)
        schema_response = client.get("/api/v1/master-data/schema/", HTTP_HOST=HOST)
        self.assertIn("Qualification", schema_response.data["active_column_labels"])

        csv_text = (
            "S.No.,Department/Schools/centers,Employee,Designation,Email,Mobile,Teaching Years,Employee code,Qualification\n"
            "1,Department of Zoology,Dr. C. Sen,Assistant Professor,zoology@example.edu,9876543212,7,ZOO001,Ph.D.\n"
        )
        upload = BytesIO(csv_text.encode("utf-8"))
        upload.name = "master-data.csv"
        response = client.post(
            "/api/v1/master-data/preview/",
            {"file": upload, "generate_pages": "true", "publish_pages": "false"},
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_preview"])
        self.assertEqual(response.data["rows_ready"], 1)
        self.assertEqual(response.data["people_created"], 1)
        self.assertFalse(PeopleProfile.objects.filter(tenant=self.tenant, employee_code="ZOO001").exists())

    def test_custom_column_import_preserves_person_extra_data(self):
        client = self._client()
        client.post(
            "/api/v1/master-data/columns/",
            {
                "label": "Specialization",
                "canonical_field": "specialization",
                "target_entity": "person",
                "data_type": "long_text",
                "sequence": 96,
                "sample_value": "Algebra",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        csv_text = (
            "S.No.,Department/Schools/centers,Employee,Designation,Email,Mobile,Teaching Years,Employee code,Specialization\n"
            "1,Department of Mathematics,Dr. D. Jain,Professor,math@example.edu,9876543213,15,MATH001,Number theory\n"
        )
        upload = BytesIO(csv_text.encode("utf-8"))
        upload.name = "master-data.csv"
        response = client.post(
            "/api/v1/master-data/import/",
            {"file": upload, "generate_pages": "true", "publish_pages": "false"},
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        person = PeopleProfile.objects.get(tenant=self.tenant, employee_code="MATH001")
        self.assertEqual(person.extra_data["Specialization"], "Number theory")
        self.assertEqual(person.extra_data["specialization"], "Number theory")
