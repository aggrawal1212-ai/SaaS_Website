from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.disclosures.catalog import DISCLOSURE_ITEMS, DISCLOSURE_SECTIONS
from apps.disclosures.models import TenantDisclosureItem
from apps.disclosures.services import approve, publish, submit, upsert_draft
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class ComplianceReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "officer-review@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver-review@example.com", "DISCLOSURE_APPROVER")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _item(self, code):
        return TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code=code)

    def test_compliance_review_reports_catalog_and_tenant_checklist_coverage(self):
        response = self._client().get(
            "/api/v1/disclosures/compliance-review/",
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["catalog_coverage"]["expected_sections_count"], len(DISCLOSURE_SECTIONS))
        self.assertEqual(response.data["catalog_coverage"]["expected_items_count"], len(DISCLOSURE_ITEMS))
        self.assertTrue(response.data["catalog_coverage"]["is_catalog_complete"])
        self.assertTrue(response.data["catalog_coverage"]["is_tenant_checklist_complete"])
        self.assertEqual(response.data["summary"]["total_items"], len(DISCLOSURE_ITEMS))
        self.assertEqual(response.data["summary"]["critical_missing_items"], len(DISCLOSURE_ITEMS))
        self.assertEqual(len(response.data["sections"]), len(DISCLOSURE_SECTIONS))

    def test_compliance_review_separates_workflow_queues_and_public_compliance(self):
        published = self._item("UGC-A-01")
        upsert_draft(
            published,
            self.officer,
            {"title": "About ABC", "content_body": "Published local test content."},
        )
        submit(published, self.officer)
        approve(published, self.approver)
        publish(published, self.approver)

        submitted = self._item("UGC-D-02")
        upsert_draft(submitted, self.officer, {"content_body": "Admissions process."})
        submit(submitted, self.officer)

        approved = self._item("UGC-D-03")
        upsert_draft(approved, self.officer, {"content_body": "Refund policy."})
        submit(approved, self.officer)
        approve(approved, self.approver)

        response = self._client().get(
            "/api/v1/disclosures/compliance-review/",
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["compliant_items"], 1)
        self.assertEqual(response.data["summary"]["under_review_items"], 1)
        self.assertEqual(response.data["summary"]["approved_not_published_items"], 1)
        self.assertEqual(response.data["workflow_queues"]["under_review"]["count"], 1)
        self.assertEqual(response.data["workflow_queues"]["approved"]["count"], 1)
        self.assertLess(response.data["summary"]["compliance_percentage"], 100)
        self.assertTrue(response.data["recommended_actions"])

    def test_compliance_review_detects_missing_tenant_checklist_rows(self):
        self._item("UGC-A-01").delete()

        response = self._client().get(
            "/api/v1/disclosures/compliance-review/",
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["catalog_coverage"]["is_tenant_checklist_complete"])
        self.assertIn("UGC-A-01", response.data["catalog_coverage"]["tenant_missing_item_codes"])
