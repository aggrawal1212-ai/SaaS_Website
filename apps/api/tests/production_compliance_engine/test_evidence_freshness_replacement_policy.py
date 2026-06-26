from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.disclosures.models import TenantDisclosureDocument, TenantDisclosureItem
from apps.documents.models import FileAsset
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class EvidenceFreshnessReplacementPolicyTests(TestCase):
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
        cls.officer = create_member(cls.tenant, "officer-p6-evidence@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver-p6-evidence@example.com", "DISCLOSURE_APPROVER")
        cls.viewer = create_member(cls.tenant, "viewer-p6-evidence@example.com", "CONTENT_EDITOR")
        cls.officer_b = create_member(cls.tenant_b, "officer-p6-evidence-b@example.com", "DISCLOSURE_OFFICER")
        cls.no_role_user = User.objects.create_user(
            email="no-role-p6-evidence@example.com",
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

    def _publish_version(self, item, *, title="Evidence item", asset=None):
        base = f"/api/v1/disclosures/items/{item.id}"
        officer = self._client(self.officer)
        approver = self._client(self.approver)
        draft = officer.patch(
            f"{base}/draft/",
            {"title": title, "content_body": "Published disclosure body.", "change_summary": title},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(draft.status_code, 200)
        attached_document_id = None
        if asset is not None:
            attach = officer.post(
                f"{base}/draft/documents/",
                {"file_asset_id": str(asset.id), "document_label": title, "is_primary": True},
                HTTP_HOST=HOST_A,
            )
            self.assertEqual(attach.status_code, 201)
            attached_document_id = attach.data["id"]
        self.assertEqual(officer.post(f"{base}/submit/", HTTP_HOST=HOST_A).status_code, 200)
        self.assertEqual(approver.post(f"{base}/approve/", HTTP_HOST=HOST_A).status_code, 200)
        self.assertEqual(approver.post(f"{base}/publish/", HTTP_HOST=HOST_A).status_code, 200)
        item.refresh_from_db()
        return item.current_version, attached_document_id

    def test_timeline_classifies_expired_evidence_and_dashboard_counts_it(self):
        item = self._item("UGC-A-01")
        _version, document_id = self._publish_version(
            item,
            title="Expired evidence",
            asset=self._asset(filename="expired-evidence.pdf"),
        )
        document = TenantDisclosureDocument.objects.get(id=document_id)
        document.evidence_expires_at = timezone.now() - timedelta(days=1)
        document.save(update_fields=["evidence_expires_at", "updated_at"])

        timeline = self._client(self.viewer).get(
            f"/api/v1/disclosures/items/{item.id}/timeline/",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(timeline.status_code, 200)
        row = timeline.data["evidence_timeline"][0]
        self.assertEqual(row["lifecycle"]["status"], "expired")
        self.assertEqual(row["lifecycle"]["severity"], "critical")
        self.assertTrue(row["lifecycle"]["replacement_recommended"])
        self.assertEqual(timeline.data["summary"]["evidence_lifecycle_counts"]["expired"], 1)
        self.assertEqual(timeline.data["summary"]["replacement_recommended_documents_count"], 1)

        dashboard = self._client(self.viewer).get("/api/v1/disclosures/dashboard/", HTTP_HOST=HOST_A)
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.data["evidence"]["summary"]["critical_documents"], 1)
        self.assertEqual(dashboard.data["evidence"]["action_required"][0]["status"], "expired")

    def test_lifecycle_endpoint_updates_review_dates_and_replacement_target(self):
        item = self._item("UGC-A-09")
        _version, old_document_id = self._publish_version(
            item,
            title="Old evidence",
            asset=self._asset(filename="old-evidence.pdf"),
        )
        # Create a new draft document as the replacement candidate for the same disclosure item.
        self._client(self.officer).patch(
            f"/api/v1/disclosures/items/{item.id}/draft/",
            {"title": "Replacement draft", "content_body": "Replacement content."},
            HTTP_HOST=HOST_A,
        )
        replacement_attach = self._client(self.officer).post(
            f"/api/v1/disclosures/items/{item.id}/draft/documents/",
            {"file_asset_id": str(self._asset(filename="replacement-evidence.pdf").id), "document_label": "Replacement"},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(replacement_attach.status_code, 201)

        response = self._client(self.officer).patch(
            f"/api/v1/disclosures/items/{item.id}/evidence/{old_document_id}/lifecycle/",
            {
                "replacement_status": "superseded",
                "replaced_by_document_id": replacement_attach.data["id"],
                "evidence_review_due_at": None,
                "evidence_expires_at": None,
                "lifecycle_notes": "Replaced by newer evidence.",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["lifecycle"]["status"], "superseded")
        self.assertEqual(response.data["lifecycle"]["replaced_by_document_id"], replacement_attach.data["id"])
        self.assertEqual(response.data["lifecycle"]["lifecycle_updated_by"]["email"], self.officer.email)
        document = TenantDisclosureDocument.objects.get(id=old_document_id)
        self.assertEqual(str(document.replaced_by_id), replacement_attach.data["id"])
        self.assertEqual(document.lifecycle_notes, "Replaced by newer evidence.")

    def test_cross_tenant_replacement_document_is_rejected(self):
        item = self._item("UGC-B-01")
        _version, document_id = self._publish_version(
            item,
            title="Tenant A evidence",
            asset=self._asset(filename="tenant-a-evidence.pdf"),
        )
        other_item = self._item("UGC-B-01", tenant=self.tenant_b)
        other_version = other_item.versions.create(
            tenant=self.tenant_b,
            version_number=1,
            title="Tenant B version",
            content_body="Tenant B content",
            status="draft",
        )
        other_doc = TenantDisclosureDocument.objects.create(
            tenant=self.tenant_b,
            version=other_version,
            file_asset=self._asset(tenant=self.tenant_b, filename="tenant-b-evidence.pdf"),
        )

        response = self._client(self.officer).patch(
            f"/api/v1/disclosures/items/{item.id}/evidence/{document_id}/lifecycle/",
            {"replaced_by_document_id": str(other_doc.id)},
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        document = TenantDisclosureDocument.objects.get(id=document_id)
        self.assertIsNone(document.replaced_by_id)

    def test_private_evidence_lifecycle_never_exposes_private_url_publicly(self):
        item = self._item("UGC-C-01")
        _version, document_id = self._publish_version(
            item,
            title="Private lifecycle evidence",
            asset=self._asset(filename="private-lifecycle-evidence.pdf"),
        )
        # Publishing makes normal attached evidence public. Force private here to simulate restricted internal evidence.
        document = TenantDisclosureDocument.objects.get(id=document_id)
        document.file_asset.visibility = FileAsset.Visibility.RESTRICTED
        document.file_asset.save(update_fields=["visibility", "updated_at"])
        document.evidence_review_due_at = timezone.now() - timedelta(days=2)
        document.save(update_fields=["evidence_review_due_at", "updated_at"])

        timeline = self._client(self.viewer).get(
            f"/api/v1/disclosures/items/{item.id}/timeline/",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(timeline.status_code, 200)
        evidence = timeline.data["evidence_timeline"][0]
        self.assertEqual(evidence["file_asset"]["visibility"], "restricted")
        self.assertIsNone(evidence["file_asset"]["public_url"])
        self.assertNotIn("storage_path", evidence["file_asset"])
        self.assertEqual(evidence["lifecycle"]["status"], "review_overdue")

        public_response = APIClient().get("/api/v1/public/abc/disclosures/ugc-c-01/", HTTP_HOST=HOST_A)
        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(public_response.data["item"]["documents"], [])

    def test_user_without_edit_permission_cannot_update_lifecycle(self):
        item = self._item("UGC-D-01")
        _version, document_id = self._publish_version(
            item,
            title="Permission evidence",
            asset=self._asset(filename="permission-evidence.pdf"),
        )

        response = self._client(self.no_role_user).patch(
            f"/api/v1/disclosures/items/{item.id}/evidence/{document_id}/lifecycle/",
            {"replacement_status": "replacement_recommended"},
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)

    def test_cross_tenant_item_rejects_lifecycle_access(self):
        item = self._item("UGC-D-02")
        _version, document_id = self._publish_version(
            item,
            title="Tenant scoped evidence",
            asset=self._asset(filename="tenant-scoped-evidence.pdf"),
        )

        response = self._client(self.officer_b).get(
            f"/api/v1/disclosures/items/{item.id}/evidence/{document_id}/lifecycle/",
            HTTP_HOST=HOST_B,
        )

        self.assertEqual(response.status_code, 404)
