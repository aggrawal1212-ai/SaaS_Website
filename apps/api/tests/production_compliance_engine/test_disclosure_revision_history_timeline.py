from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.disclosures.models import TenantDisclosureDocument, TenantDisclosureItem
from apps.documents.models import FileAsset
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class DisclosureRevisionHistoryTimelineTests(TestCase):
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
        cls.officer = create_member(cls.tenant, "officer-p6-history@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver-p6-history@example.com", "DISCLOSURE_APPROVER")
        cls.viewer = create_member(cls.tenant, "viewer-p6-history@example.com", "CONTENT_EDITOR")
        cls.officer_b = create_member(cls.tenant_b, "officer-p6-history-b@example.com", "DISCLOSURE_OFFICER")
        cls.no_role_user = User.objects.create_user(
            email="no-role-p6-history@example.com",
            password="test-pass-12345",
            full_name="No Role User",
        )
        TenantUserMembership.objects.create(
            tenant=cls.tenant,
            user=cls.no_role_user,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def _item(self, code="UGC-A-01", tenant=None):
        return TenantDisclosureItem.objects.get(tenant=tenant or self.tenant, definition__code=code)

    def _asset(self, *, tenant=None, filename="evidence.pdf", visibility=FileAsset.Visibility.TENANT_PRIVATE):
        return FileAsset.objects.create(
            tenant=tenant or self.tenant,
            uploaded_by=self.officer,
            original_filename=filename,
            mime_type="application/pdf",
            size_bytes=2048,
            visibility=visibility,
        )

    def _publish_version(self, item, *, title, body, asset=None):
        base = f"/api/v1/disclosures/items/{item.id}"
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        draft = officer.patch(
            f"{base}/draft/",
            {"title": title, "content_body": body, "change_summary": f"Change for {title}"},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(draft.status_code, 200)
        if asset is not None:
            attach = officer.post(
                f"{base}/draft/documents/",
                {"file_asset_id": str(asset.id), "document_label": f"Evidence for {title}", "is_primary": True},
                HTTP_HOST=HOST_A,
            )
            self.assertEqual(attach.status_code, 201)
        submitted = officer.post(f"{base}/submit/", HTTP_HOST=HOST_A)
        self.assertEqual(submitted.status_code, 200)
        approved = approver.post(f"{base}/approve/", HTTP_HOST=HOST_A)
        self.assertEqual(approved.status_code, 200)
        published = approver.post(f"{base}/publish/", HTTP_HOST=HOST_A)
        self.assertEqual(published.status_code, 200)
        item.refresh_from_db()
        return item.current_version

    def test_revision_timeline_returns_versions_in_descending_order_with_actor_labels(self):
        item = self._item("UGC-A-01")
        first_asset = self._asset(filename="first-evidence.pdf")
        second_asset = self._asset(filename="second-evidence.pdf")
        self._publish_version(item, title="First version", body="First public body.", asset=first_asset)
        self._publish_version(item, title="Second version", body="Second public body.", asset=second_asset)

        response = self._client(self.viewer).get(
            f"/api/v1/disclosures/items/{item.id}/timeline/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], "abc")
        self.assertEqual(response.data["item"]["code"], "UGC-A-01")
        self.assertEqual(response.data["summary"]["versions_count"], 2)
        version_numbers = [row["version_number"] for row in response.data["versions"]]
        self.assertEqual(version_numbers, [2, 1])
        self.assertTrue(response.data["versions"][0]["is_current"])
        self.assertEqual(response.data["versions"][0]["status"], "published")
        self.assertEqual(response.data["versions"][1]["status"], "archived")
        self.assertEqual(response.data["versions"][0]["submitted_by"]["email"], self.officer.email)
        self.assertEqual(response.data["versions"][0]["approved_by"]["email"], self.approver.email)
        self.assertEqual(response.data["versions"][0]["published_by"]["email"], self.approver.email)

    def test_evidence_timeline_includes_private_metadata_without_private_url(self):
        item = self._item("UGC-A-09")
        public_version = self._publish_version(item, title="Published", body="Published body.")
        private_asset = self._asset(filename="private-added-after-publish.pdf")
        restricted_asset = self._asset(
            filename="restricted-added-after-publish.pdf",
            visibility=FileAsset.Visibility.RESTRICTED,
        )
        TenantDisclosureDocument.objects.create(
            tenant=self.tenant,
            version=public_version,
            file_asset=private_asset,
            document_label="Private supporting evidence",
        )
        TenantDisclosureDocument.objects.create(
            tenant=self.tenant,
            version=public_version,
            file_asset=restricted_asset,
            document_label="Restricted supporting evidence",
        )

        response = self._client(self.viewer).get(
            f"/api/v1/disclosures/items/{item.id}/timeline/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["tenant_private_documents_count"], 1)
        self.assertEqual(response.data["summary"]["restricted_documents_count"], 1)
        evidence_by_filename = {
            row["file_asset"]["filename"]: row for row in response.data["evidence_timeline"]
        }
        private_row = evidence_by_filename["private-added-after-publish.pdf"]
        self.assertEqual(private_row["file_asset"]["visibility"], "tenant_private")
        self.assertFalse(private_row["file_asset"]["is_public"])
        self.assertIsNone(private_row["file_asset"]["public_url"])
        self.assertNotIn("storage_path", private_row["file_asset"])

    def test_public_disclosure_payload_does_not_expose_private_evidence(self):
        item = self._item("UGC-B-01")
        public_version = self._publish_version(item, title="Public item", body="Published body.")
        private_asset = self._asset(filename="hidden-private-evidence.pdf")
        TenantDisclosureDocument.objects.create(
            tenant=self.tenant,
            version=public_version,
            file_asset=private_asset,
            document_label="Private hidden evidence",
        )

        response = APIClient().get("/api/v1/public/abc/disclosures/ugc-b-01/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        filenames = {row["filename"] for row in response.data["item"]["documents"]}
        self.assertNotIn("hidden-private-evidence.pdf", filenames)

    def test_cross_tenant_direct_id_timeline_access_is_rejected(self):
        item_a = self._item("UGC-A-04")

        response = self._client(self.officer_b).get(
            f"/api/v1/disclosures/items/{item_a.id}/timeline/",
            HTTP_HOST=HOST_B,
        )

        self.assertEqual(response.status_code, 404)

    def test_user_without_disclosure_view_permission_cannot_access_timeline(self):
        item = self._item("UGC-A-05")

        response = self._client(self.no_role_user).get(
            f"/api/v1/disclosures/items/{item.id}/timeline/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)
