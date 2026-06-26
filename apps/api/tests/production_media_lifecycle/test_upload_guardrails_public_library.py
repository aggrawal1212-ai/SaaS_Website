from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.documents.models import FileAsset
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"

EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


class ProductionMediaLifecycleGuardrailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-admin@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "p7-officer@example.com", "DISCLOSURE_OFFICER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_media_manager_catalog_exposes_upload_policy(self):
        response = self._client(self.admin).get("/api/v1/media-manager/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        policy = response.data["catalog"]["upload_policy"]
        self.assertEqual(policy["scanner_mode"], "local_heuristic")
        self.assertTrue(policy["public_image_alt_text_required"])
        self.assertIn(".exe", policy["dangerous_extensions"])
        self.assertIn("application/pdf", policy["generic_allowed_mime_types"])

    def test_generic_upload_rejects_dangerous_extension_even_with_safe_mime(self):
        file = SimpleUploadedFile("installer.exe", b"MZ executable", content_type="application/pdf")

        response = self._client(self.officer).post(
            "/api/v1/documents/",
            {"file": file},
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)
        self.assertFalse(FileAsset.objects.filter(original_filename="installer.exe").exists())

    def test_generic_upload_rejects_eicar_malware_test_signature(self):
        file = SimpleUploadedFile("audit-report.pdf", b"%PDF-1.4\n" + EICAR, content_type="application/pdf")

        response = self._client(self.officer).post(
            "/api/v1/documents/",
            {"file": file},
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)
        self.assertFalse(FileAsset.objects.filter(original_filename="audit-report.pdf").exists())

    @override_settings(MEDIA_MAX_UPLOAD_BYTES=10)
    def test_generic_upload_rejects_files_over_configured_limit(self):
        file = SimpleUploadedFile("large-report.pdf", b"%PDF-1.4 large file", content_type="application/pdf")

        response = self._client(self.officer).post(
            "/api/v1/documents/",
            {"file": file},
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)

    def test_public_image_upload_backfills_alt_text_and_governance(self):
        file = SimpleUploadedFile("campus-banner.jpg", b"fake-image", content_type="image/jpeg")

        response = self._client(self.admin).post(
            "/api/v1/media-manager/",
            {
                "file": file,
                "asset_type": "hero_banner",
                "title": "Main campus banner",
                "visibility": "public",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["metadata"]["alt_text"], "Main campus banner")
        self.assertEqual(response.data["metadata"]["security_scan"]["status"], "clean")
        self.assertTrue(response.data["governance"]["alt_text_required"])
        self.assertTrue(response.data["governance"]["has_required_alt_text"])

    def test_patch_to_public_image_backfills_alt_text_and_preserves_scan_metadata(self):
        upload = self._client(self.admin).post(
            "/api/v1/documents/",
            {"file": SimpleUploadedFile("principal-photo.jpg", b"fake-image", content_type="image/jpeg")},
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload.status_code, 201)
        asset_id = upload.data["id"]
        self.assertEqual(upload.data["metadata"]["security_scan"]["status"], "clean")

        response = self._client(self.admin).patch(
            f"/api/v1/documents/{asset_id}/",
            {"visibility": "public", "metadata": {"title": "Principal photo"}},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["visibility"], "public")
        self.assertEqual(response.data["metadata"]["alt_text"], "Principal photo")
        self.assertEqual(response.data["metadata"]["security_scan"]["status"], "clean")
        self.assertTrue(response.data["governance"]["is_publicly_accessible"])

    def test_public_document_library_returns_safe_public_asset_payload(self):
        file = SimpleUploadedFile("prospectus-2026.pdf", b"%PDF-1.4 prospectus", content_type="application/pdf")
        upload = self._client(self.admin).post(
            "/api/v1/media-manager/",
            {
                "file": file,
                "asset_type": "prospectus",
                "title": "Admission Prospectus 2026",
                "visibility": "public",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload.status_code, 201)

        response = APIClient().get("/api/v1/public/abc/documents/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        row = response.data["results"][0]
        self.assertEqual(row["title"], "Admission Prospectus 2026")
        self.assertEqual(row["file_type"], "pdf")
        self.assertTrue(row["url"])
        self.assertEqual(row["governance"]["public_url_status"], "available")
        self.assertNotIn("storage_path", row)
        self.assertNotIn("checksum", row)
        self.assertNotIn("local_admin_url", row)
        self.assertNotIn("security_scan", row["metadata"])
