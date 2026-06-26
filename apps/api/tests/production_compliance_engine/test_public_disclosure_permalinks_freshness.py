from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures.models import TenantDisclosureItem
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class PublicDisclosurePermalinkFreshnessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.officer = create_member(cls.tenant, "officer-p6-public@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver-p6-public@example.com", "DISCLOSURE_APPROVER")
        cls.officer_b = create_member(cls.tenant_b, "officer-p6-public-b@example.com", "DISCLOSURE_OFFICER")
        cls.approver_b = create_member(cls.tenant_b, "approver-p6-public-b@example.com", "DISCLOSURE_APPROVER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def _item(self, code, tenant=None):
        return TenantDisclosureItem.objects.get(tenant=tenant or self.tenant, definition__code=code)

    def _publish(self, code="UGC-A-01", *, tenant=None, officer=None, approver=None, host=HOST_A, body="Published public content."):
        tenant = tenant or self.tenant
        officer = officer or self.officer
        approver = approver or self.approver
        item = self._item(code, tenant=tenant)
        base = f"/api/v1/disclosures/items/{item.id}"
        self._client(officer).patch(
            f"{base}/draft/",
            {"title": f"Public {code}", "content_body": body},
            HTTP_HOST=host,
        )
        self._client(officer).post(f"{base}/submit/", HTTP_HOST=host)
        self._client(approver).post(f"{base}/approve/", HTTP_HOST=host)
        response = self._client(approver).post(f"{base}/publish/", HTTP_HOST=host)
        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        return item

    def test_public_disclosure_list_includes_permalinks_and_freshness_summary(self):
        item = self._publish("UGC-A-01")
        due_at = timezone.now() + timedelta(days=10)
        item.next_review_due_at = due_at
        item.save(update_fields=["next_review_due_at", "updated_at"])

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["published_items"], 1)
        self.assertEqual(response.data["summary"]["review_due_soon_items"], 1)
        row = response.data["results"][0]
        self.assertEqual(row["code"], "UGC-A-01")
        self.assertEqual(row["public_code"], "ugc-a-01")
        self.assertEqual(row["anchor_id"], "ugc-a-01")
        self.assertEqual(row["public_url"], "/abc/disclosures/ugc-a-01")
        self.assertEqual(row["section_url"], "/abc/disclosures#ABOUT_HEI")
        self.assertEqual(row["freshness"]["status"], "due_soon")
        self.assertEqual(row["freshness"]["severity"], "warning")
        self.assertIn("ETag", response)
        self.assertIn("public", response["Cache-Control"])

    def test_public_disclosure_permalink_returns_only_published_item(self):
        item = self._publish("UGC-D-02", body="Stable permalink content.")

        response = APIClient().get("/api/v1/public/abc/disclosures/ugc-d-02/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], "abc")
        self.assertEqual(response.data["item"]["code"], "UGC-D-02")
        self.assertEqual(response.data["item"]["content_body"], "Stable permalink content.")
        self.assertEqual(response.data["item"]["public_url"], "/abc/disclosures/ugc-d-02")
        self.assertEqual(response.data["item"]["freshness"]["status"], "fresh")

        # Case-insensitive code lookup keeps old printed UGC codes usable.
        uppercase_response = APIClient().get("/api/v1/public/abc/disclosures/UGC-D-02/", HTTP_HOST=HOST_A)
        self.assertEqual(uppercase_response.status_code, 200)
        self.assertEqual(uppercase_response.data["item"]["code"], item.definition.code)

    def test_unpublished_disclosure_permalink_is_not_public(self):
        item = self._item("UGC-A-03")
        officer = self._client(self.officer)
        officer.patch(
            f"/api/v1/disclosures/items/{item.id}/draft/",
            {"title": "Draft only", "content_body": "Private draft content."},
            HTTP_HOST=HOST_A,
        )

        response = APIClient().get("/api/v1/public/abc/disclosures/ugc-a-03/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 404)

    def test_public_disclosure_permalink_is_tenant_scoped(self):
        item_b = self._item("UGC-A-04", tenant=self.tenant_b)
        response_b = self._client(self.approver_b).post(
            f"/api/v1/disclosures/items/{item_b.id}/mark-not-applicable/",
            {"reason": "Tenant B only."},
            HTTP_HOST=HOST_B,
        )
        self.assertEqual(response_b.status_code, 200)

        response = APIClient().get("/api/v1/public/abc/disclosures/ugc-a-04/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 404)

    def test_overdue_and_not_applicable_freshness_are_publicly_labelled(self):
        overdue = self._publish("UGC-D-03")
        overdue.next_review_due_at = timezone.now() - timedelta(days=2)
        overdue.save(update_fields=["next_review_due_at", "updated_at"])

        not_applicable = self._item("UGC-A-04")
        response = self._client(self.approver).post(
            f"/api/v1/disclosures/items/{not_applicable.id}/mark-not-applicable/",
            {"reason": "Standalone institution."},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 200)

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        rows = {row["code"]: row for row in response.data["results"]}
        self.assertEqual(rows["UGC-D-03"]["freshness"]["status"], "overdue")
        self.assertEqual(rows["UGC-D-03"]["freshness"]["severity"], "critical")
        self.assertEqual(rows["UGC-A-04"]["freshness"]["status"], "not_applicable")
        self.assertEqual(response.data["summary"]["review_overdue_items"], 1)
