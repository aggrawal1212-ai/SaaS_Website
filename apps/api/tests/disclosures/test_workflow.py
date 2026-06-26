from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.disclosures.catalog import DISCLOSURE_ITEMS
from apps.disclosures.models import TenantDisclosureItem
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class DisclosureWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College", slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE, status=Tenant.Status.ACTIVE,
        )
        cls.officer = create_member(cls.tenant, "officer@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver@example.com", "DISCLOSURE_APPROVER")
        cls.officer_b = create_member(cls.tenant_b, "officer-b@example.com", "DISCLOSURE_OFFICER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _item(self, code, tenant=None):
        return TenantDisclosureItem.objects.get(
            tenant=tenant or self.tenant, definition__code=code
        )

    def test_checklist_auto_created_for_new_tenant(self):
        count = TenantDisclosureItem.objects.for_tenant(self.tenant).count()
        self.assertEqual(count, len(DISCLOSURE_ITEMS))

    def test_full_draft_submit_approve_publish_workflow(self):
        item = self._item("UGC-A-01")
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"

        response = officer.patch(
            f"{base}/draft/",
            {"title": "About ABC University", "content_body": "Founded in 1950."},
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version_number"], 1)

        # Publishing before approval must fail.
        response = approver.post(f"{base}/publish/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 400)

        # Officer cannot publish at all.
        response = officer.post(f"{base}/publish/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 403)

        response = officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "under_review")

        response = approver.post(f"{base}/approve/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)

        response = approver.post(f"{base}/publish/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "published")

        # Published content is publicly visible without login.
        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        codes = [row["code"] for row in response.data["results"]]
        self.assertEqual(codes, ["UGC-A-01"])
        self.assertEqual(response.data["results"][0]["content_body"], "Founded in 1950.")

    def test_request_changes_flow(self):
        item = self._item("UGC-D-02")
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"

        officer.patch(f"{base}/draft/", {"content_body": "Admissions open in June."}, HTTP_HOST=HOST)
        officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        response = approver.post(
            f"{base}/request-changes/", {"remarks": "Add fee details."}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "changes_requested")

    def test_mark_not_applicable_requires_allowance_and_reason(self):
        approver = self._client(self.approver)

        allowed = self._item("UGC-A-04")  # allow_not_applicable = True
        response = approver.post(
            f"/api/v1/disclosures/items/{allowed.id}/mark-not-applicable/",
            {"reason": "Standalone college; no affiliated units."},
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "not_applicable")

        # Missing reason rejected.
        allowed_2 = self._item("UGC-A-05")
        response = approver.post(
            f"/api/v1/disclosures/items/{allowed_2.id}/mark-not-applicable/", {}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 400)

        # Items that do not allow N/A are rejected.
        not_allowed = self._item("UGC-A-01")
        response = approver.post(
            f"/api/v1/disclosures/items/{not_allowed.id}/mark-not-applicable/",
            {"reason": "Some reason"},
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 400)

    def test_not_applicable_item_is_publicly_visible_with_reason(self):
        approver = self._client(self.approver)
        item = self._item("UGC-A-04")
        reason = "Standalone college; no affiliated units."

        approver.post(
            f"/api/v1/disclosures/items/{item.id}/mark-not-applicable/",
            {"reason": reason},
            HTTP_HOST=HOST,
        )

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["not_applicable_items"], 1)
        self.assertEqual(response.data["results"][0]["code"], "UGC-A-04")
        self.assertEqual(response.data["results"][0]["status"], "not_applicable")
        self.assertEqual(response.data["results"][0]["not_applicable_reason"], reason)

    def test_compliance_report(self):
        approver = self._client(self.approver)
        item = self._item("UGC-A-04")
        approver.post(
            f"/api/v1/disclosures/items/{item.id}/mark-not-applicable/",
            {"reason": "Not applicable to this HEI type."},
            HTTP_HOST=HOST,
        )
        response = approver.get("/api/v1/disclosures/compliance-report/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_items"], len(DISCLOSURE_ITEMS))
        self.assertGreater(response.data["compliance_percentage"], 0)

    def test_items_are_tenant_isolated(self):
        item_a = self._item("UGC-A-01")
        client_b = self._client(self.officer_b)
        response = client_b.get(
            f"/api/v1/disclosures/items/{item_a.id}/", HTTP_HOST="xyz.heiplatform.local"
        )
        self.assertEqual(response.status_code, 404)
