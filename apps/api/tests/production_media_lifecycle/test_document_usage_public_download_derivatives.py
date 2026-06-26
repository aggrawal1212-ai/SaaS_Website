import struct

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.documents.models import DocumentCategory, DocumentLifecycleEvent, FileAsset
from apps.public_site.models import Notice
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


def png_bytes(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
        + b"IEND"
    )


class ProductionDocumentUsagePublicDownloadDerivativeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part04-admin@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "p7-part04-officer@example.com", "DISCLOSURE_OFFICER")
        cls.category = DocumentCategory.objects.create(
            tenant=cls.tenant,
            key="student-downloads",
            name="Student downloads",
            public_by_default=True,
            sequence=5,
        )

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _upload_public_pdf(self, filename="handbook.pdf"):
        response = self._client().post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile(filename, b"%PDF-1.4 handbook", content_type="application/pdf"),
                "visibility": "public",
                "category": str(self.category.id),
                "metadata": '{"title":"Student Handbook"}',
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201)
        return response

    def test_document_manager_options_return_category_picker_and_owner_choices(self):
        response = self._client().get("/api/v1/documents/options/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        self.assertTrue(any(row["key"] == "student-downloads" for row in response.data["categories"]))
        owner_emails = {row["email"] for row in response.data["owner_options"]}
        self.assertIn(self.admin.email, owner_emails)
        self.assertIn(self.officer.email, owner_emails)

    def test_public_download_endpoint_increments_counter_and_records_event(self):
        upload = self._upload_public_pdf()

        response = APIClient().get(
            f"/api/v1/public/abc/documents/{upload.data['id']}/download/?response=json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["url"])
        self.assertEqual(response.data["public_download_count"], 1)
        asset = FileAsset.objects.get(pk=upload.data["id"])
        self.assertEqual(asset.public_download_count, 1)
        self.assertIsNotNone(asset.last_public_downloaded_at)
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="public_downloaded").exists())

    def test_usage_endpoint_warns_and_blocks_delete_archive_for_referenced_asset(self):
        upload = self._upload_public_pdf("notice.pdf")
        asset = FileAsset.objects.get(pk=upload.data["id"])
        Notice.objects.create(
            tenant=self.tenant,
            title="Exam notice",
            body="Read attachment",
            status="published",
            file_asset=asset,
        )

        usage = self._client().get(f"/api/v1/documents/{asset.id}/usage/", HTTP_HOST=HOST_A)
        self.assertEqual(usage.status_code, 200)
        self.assertFalse(usage.data["can_delete"])
        self.assertFalse(usage.data["can_archive"])
        self.assertTrue(any(row["type"] == "notice" for row in usage.data["usage"]))

        delete_response = self._client().delete(f"/api/v1/documents/{asset.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(delete_response.status_code, 400)
        self.assertIn("usage", delete_response.data)

        archive_response = self._client().post(f"/api/v1/documents/{asset.id}/archive/", {}, format="json", HTTP_HOST=HOST_A)
        self.assertEqual(archive_response.status_code, 400)
        self.assertIn("usage", archive_response.data)

    def test_unreferenced_document_can_be_archived_without_deleting_file(self):
        upload = self._upload_public_pdf("policy.pdf")

        response = self._client().post(
            f"/api/v1/documents/{upload.data['id']}/archive/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["lifecycle_status"], "archived")
        asset = FileAsset.objects.get(pk=upload.data["id"])
        self.assertEqual(asset.lifecycle_status, FileAsset.LifecycleStatus.ARCHIVED)
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="archived").exists())

    def test_derivative_queue_endpoint_marks_planned_variants_as_queued(self):
        upload = self._client().post(
            "/api/v1/media-manager/",
            {
                "file": SimpleUploadedFile("gallery.png", png_bytes(960, 540), content_type="image/png"),
                "asset_type": "gallery_image",
                "visibility": "public",
                "title": "Gallery",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload.status_code, 201)

        response = self._client().post(
            f"/api/v1/documents/{upload.data['id']}/derivatives/queue/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["result"]["queued"])
        self.assertGreater(response.data["result"]["variant_count"], 0)
        statuses = {variant["status"] for variant in response.data["asset"]["metadata"]["responsive"]["variants"]}
        self.assertEqual(statuses, {"queued"})
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset_id=upload.data["id"], event_type="derivatives_queued").exists())
