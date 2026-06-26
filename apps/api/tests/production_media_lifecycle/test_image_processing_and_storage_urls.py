import struct

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.documents.models import FileAsset
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


def png_bytes(width: int, height: int) -> bytes:
    # A minimal PNG-like header is sufficient for the dependency-free
    # validator; storage does not need a displayable PNG during API tests.
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
        + b"IEND"
    )


class ProductionImageProcessingAndStorageUrlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-image-admin@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_public_image_upload_records_dimensions_and_responsive_scaffold(self):
        response = self._client().post(
            "/api/v1/media-manager/",
            {
                "file": SimpleUploadedFile("hero.png", png_bytes(1920, 720), content_type="image/png"),
                "asset_type": "hero_banner",
                "visibility": "public",
                "title": "Main hero",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 201)
        image = response.data["metadata"]["image"]
        self.assertEqual(image["status"], "readable")
        self.assertEqual(image["width"], 1920)
        self.assertEqual(image["height"], 720)
        self.assertEqual(image["orientation"], "landscape")
        self.assertEqual(response.data["governance"]["image_dimensions_status"], "readable")
        variants = response.data["metadata"]["responsive"]["variants"]
        self.assertTrue(variants)
        self.assertTrue(all("storage_path" in variant for variant in variants))
        self.assertTrue(any(variant["kind"] == "thumbnail" for variant in variants))
        self.assertTrue(any(variant["kind"] == "responsive" for variant in variants))
        self.assertEqual(response.data["media"]["image"]["width"], 1920)
        self.assertEqual(response.data["media"]["responsive"]["status"], "planned")

    @override_settings(MEDIA_MAX_IMAGE_WIDTH=1000)
    def test_image_upload_rejects_configured_dimension_limit(self):
        response = self._client().post(
            "/api/v1/media-manager/",
            {
                "file": SimpleUploadedFile("too-wide.png", png_bytes(1200, 600), content_type="image/png"),
                "asset_type": "gallery_image",
                "visibility": "public",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)
        self.assertFalse(FileAsset.objects.filter(original_filename="too-wide.png").exists())

    def test_image_replacement_refreshes_dimension_metadata(self):
        upload = self._client().post(
            "/api/v1/media-manager/",
            {
                "file": SimpleUploadedFile("gallery.png", png_bytes(640, 480), content_type="image/png"),
                "asset_type": "gallery_image",
                "visibility": "public",
                "title": "Gallery old",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload.status_code, 201)

        replacement = self._client().post(
            f"/api/v1/documents/{upload.data['id']}/replace/",
            {
                "file": SimpleUploadedFile("gallery.png", png_bytes(1280, 720), content_type="image/png"),
                "preserve_public_url": "true",
                "change_reason": "Higher resolution image",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(replacement.status_code, 200)
        self.assertEqual(replacement.data["version_number"], 2)
        self.assertEqual(replacement.data["metadata"]["image"]["width"], 1280)
        self.assertEqual(replacement.data["metadata"]["image"]["height"], 720)
        self.assertEqual(replacement.data["governance"]["image_dimensions_status"], "readable")

    def test_download_payload_uses_storage_url_abstraction(self):
        upload = self._client().post(
            "/api/v1/documents/",
            {"file": SimpleUploadedFile("private.pdf", b"%PDF-1.4 private", content_type="application/pdf")},
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload.status_code, 201)

        response = self._client().get(
            f"/api/v1/documents/{upload.data['id']}/download/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["signed"])
        self.assertEqual(response.data["storage_backend"], "local")
        self.assertEqual(response.data["provider_status"], "local_direct_url")
        self.assertIn("expires_in_seconds", response.data)

    def test_media_catalog_exposes_storage_and_image_dimension_policy(self):
        response = self._client().get("/api/v1/media-manager/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertIn("storage_policy", response.data["catalog"])
        self.assertTrue(response.data["catalog"]["storage_policy"]["cloud_signed_urls_ready"])
        self.assertIn("image_dimension_policy", response.data["catalog"]["upload_policy"])
