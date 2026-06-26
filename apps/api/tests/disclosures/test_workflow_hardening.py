from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures.models import TenantDisclosureItem
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class DisclosureWorkflowHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.officer = create_member(cls.tenant, "officer-hardening@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver-hardening@example.com", "DISCLOSURE_APPROVER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _item(self, code):
        return TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code=code)

    def _publish_about(self):
        item = self._item("UGC-A-01")
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"
        officer.patch(
            f"{base}/draft/",
            {"title": "About ABC University", "content_body": "Original public content."},
            HTTP_HOST=HOST,
        )
        officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        approver.post(f"{base}/approve/", HTTP_HOST=HOST)
        response = approver.post(f"{base}/publish/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        return item

    def test_submit_empty_rich_text_draft_is_rejected(self):
        item = self._item("UGC-A-01")
        officer = self._client(self.officer)
        base = f"/api/v1/disclosures/items/{item.id}"

        officer.patch(f"{base}/draft/", {"title": "About ABC"}, HTTP_HOST=HOST)
        response = officer.post(f"{base}/submit/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 400)
        self.assertIn("content", response.data)

    def test_request_changes_requires_remarks(self):
        item = self._item("UGC-D-02")
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"

        officer.patch(f"{base}/draft/", {"content_body": "Admission process."}, HTTP_HOST=HOST)
        officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        response = approver.post(f"{base}/request-changes/", {"remarks": ""}, HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 400)

    def test_publish_sets_next_review_due_date(self):
        item = self._publish_about()

        self.assertIsNotNone(item.last_reviewed_at)
        self.assertIsNotNone(item.next_review_due_at)
        self.assertGreater(item.next_review_due_at, timezone.now() + timezone.timedelta(days=360))

    def test_public_version_stays_visible_while_revision_is_under_review(self):
        item = self._publish_about()
        officer = self._client(self.officer)
        base = f"/api/v1/disclosures/items/{item.id}"

        officer.patch(
            f"{base}/draft/",
            {"title": "About ABC University", "content_body": "New unpublished revision."},
            HTTP_HOST=HOST,
        )
        response = officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "under_review")

        public_response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST)

        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(public_response.data["summary"]["published_items"], 1)
        self.assertEqual(public_response.data["results"][0]["content_body"], "Original public content.")

    def test_reopen_not_applicable_item(self):
        item = self._item("UGC-A-04")
        approver = self._client(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"

        approver.post(
            f"{base}/mark-not-applicable/",
            {"reason": "Standalone institution."},
            HTTP_HOST=HOST,
        )
        response = approver.post(f"{base}/reopen-applicable/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["applicability_status"], "applicable")
        self.assertEqual(response.data["status"], "not_started")

    def test_workflow_queue_endpoint_groups_pending_actions(self):
        item = self._item("UGC-D-02")
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"

        officer.patch(f"{base}/draft/", {"content_body": "Admission process."}, HTTP_HOST=HOST)
        officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        response = approver.get("/api/v1/disclosures/workflow-queue/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["submitted_for_review"], 1)
        self.assertEqual(response.data["queues"]["submitted_for_review"][0]["code"], "UGC-D-02")
