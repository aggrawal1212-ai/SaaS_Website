from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.models import DocumentLifecycleEvent, FileAsset, FileAssetVersion
from apps.documents.tasks import flag_due_document_lifecycle
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class ProductionDocumentGovernanceReplacementTests(TestCase):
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
        cls.admin = create_member(cls.tenant, "p7-owner-admin@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "p7-owner-officer@example.com", "DISCLOSURE_OFFICER")
        cls.admin_b = create_member(cls.tenant_b, "p7-owner-admin-b@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _upload_public_pdf(self):
        response = self._client(self.admin).post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile("prospectus-2026.pdf", b"%PDF-1.4 old", content_type="application/pdf"),
                "visibility": "public",
                "metadata": '{"title":"Prospectus 2026"}',
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201)
        return response

    def test_document_governance_fields_can_be_assigned_and_are_serialized(self):
        upload = self._upload_public_pdf()
        review_due = timezone.localdate() + timezone.timedelta(days=30)
        expires = timezone.localdate() + timezone.timedelta(days=90)

        response = self._client(self.admin).patch(
            f"/api/v1/documents/{upload.data['id']}/",
            {
                "document_owner": str(self.officer.id),
                "review_due_at": review_due.isoformat(),
                "expires_at": expires.isoformat(),
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["document_owner_email"], self.officer.email)
        self.assertEqual(response.data["review_due_at"], review_due.isoformat())
        self.assertEqual(response.data["expires_at"], expires.isoformat())
        self.assertEqual(response.data["governance"]["document_owner"]["email"], self.officer.email)
        self.assertEqual(response.data["lifecycle_events"][0]["event_type"], "updated")

    def test_document_owner_must_belong_to_current_tenant(self):
        upload = self._upload_public_pdf()

        response = self._client(self.admin).patch(
            f"/api/v1/documents/{upload.data['id']}/",
            {"document_owner": str(self.admin_b.id)},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("document_owner", response.data)

    def test_replace_public_document_preserves_url_and_records_previous_version(self):
        upload = self._upload_public_pdf()
        old_url = upload.data["url"]
        old_path = upload.data["storage_path"]

        response = self._client(self.admin).post(
            f"/api/v1/documents/{upload.data['id']}/replace/",
            {
                "file": SimpleUploadedFile("prospectus-2026.pdf", b"%PDF-1.4 new", content_type="application/pdf"),
                "change_reason": "Corrected fee table",
                "preserve_public_url": "true",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version_number"], 2)
        self.assertEqual(response.data["storage_path"], old_path)
        self.assertEqual(response.data["url"], old_url)
        self.assertEqual(len(response.data["version_history"]), 1)
        self.assertEqual(response.data["version_history"][0]["version_number"], 1)
        self.assertTrue(response.data["version_history"][0]["preserved_public_url"])
        self.assertEqual(response.data["lifecycle_events"][0]["event_type"], "file_replaced")
        self.assertTrue(FileAssetVersion.objects.filter(asset_id=upload.data["id"], version_number=1).exists())
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset_id=upload.data["id"], event_type="file_replaced").exists())

    def test_replacement_rejects_extension_change_when_preserving_url(self):
        upload = self._upload_public_pdf()

        response = self._client(self.admin).post(
            f"/api/v1/documents/{upload.data['id']}/replace/",
            {
                "file": SimpleUploadedFile("prospectus-2026.docx", b"docx", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                "preserve_public_url": "true",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)
        asset = FileAsset.objects.get(pk=upload.data["id"])
        self.assertEqual(asset.version_number, 1)

    def test_lifecycle_task_flags_review_due_and_expired_documents(self):
        upload = self._upload_public_pdf()
        asset = FileAsset.objects.get(pk=upload.data["id"])
        asset.review_due_at = timezone.localdate() - timezone.timedelta(days=1)
        asset.save(update_fields=["review_due_at", "updated_at"])

        expired = FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            original_filename="old-policy.pdf",
            mime_type="application/pdf",
            size_bytes=10,
            visibility=FileAsset.Visibility.PUBLIC,
            checksum="abc",
            expires_at=timezone.localdate() - timezone.timedelta(days=1),
            metadata={"title": "Old policy"},
        )

        count = flag_due_document_lifecycle(tenant=self.tenant)

        self.assertEqual(count, 2)
        asset.refresh_from_db()
        expired.refresh_from_db()
        self.assertEqual(asset.lifecycle_status, FileAsset.LifecycleStatus.REVIEW_DUE)
        self.assertEqual(expired.lifecycle_status, FileAsset.LifecycleStatus.EXPIRED)
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="review_due").exists())
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=expired, event_type="expired").exists())

    def test_download_endpoint_is_tenant_scoped_and_audited(self):
        upload = self._client(self.admin).post(
            "/api/v1/documents/",
            {"file": SimpleUploadedFile("private-note.pdf", b"%PDF-1.4 private", content_type="application/pdf")},
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload.status_code, 201)

        other_tenant_response = self._client(self.admin_b).get(
            f"/api/v1/documents/{upload.data['id']}/download/",
            HTTP_HOST=HOST_B,
        )
        self.assertEqual(other_tenant_response.status_code, 404)

        response = self._client(self.admin).get(
            f"/api/v1/documents/{upload.data['id']}/download/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["signed"])
        self.assertTrue(response.data["url"])
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset_id=upload.data["id"], event_type="downloaded").exists())
