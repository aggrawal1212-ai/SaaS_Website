import io

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.documents.models import DocumentLifecycleEvent, FileAsset
from apps.documents.storage_urls import asset_access_url_payload
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


def real_png_bytes(width=640, height=360):
    from PIL import Image

    image = Image.new("RGB", (width, height), (240, 240, 240))
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class ProductionDerivativeGenerationMaintenanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part05-admin@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _upload_image(self):
        response = self._client().post(
            "/api/v1/media-manager/",
            {
                "file": SimpleUploadedFile("hero.png", real_png_bytes(), content_type="image/png"),
                "asset_type": "hero_banner",
                "visibility": "public",
                "title": "Hero",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201)
        return response

    def test_generate_derivatives_endpoint_writes_variant_files_and_events(self):
        upload = self._upload_image()
        queue = self._client().post(
            f"/api/v1/documents/{upload.data['id']}/derivatives/queue/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(queue.status_code, 200)

        response = self._client().post(
            f"/api/v1/documents/{upload.data['id']}/derivatives/generate/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["result"]["generated"])
        self.assertGreater(response.data["result"]["generated_count"], 0)
        variants = response.data["asset"]["metadata"]["responsive"]["variants"]
        generated = [variant for variant in variants if variant["status"] == "generated"]
        self.assertTrue(generated)
        self.assertTrue(default_storage.exists(generated[0]["storage_path"]))
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset_id=upload.data["id"], event_type="derivatives_generated").exists())

    def test_archive_cleans_generated_derivative_files(self):
        upload = self._upload_image()
        self._client().post(f"/api/v1/documents/{upload.data['id']}/derivatives/queue/", {}, format="json", HTTP_HOST=HOST_A)
        generated = self._client().post(f"/api/v1/documents/{upload.data['id']}/derivatives/generate/", {}, format="json", HTTP_HOST=HOST_A)
        self.assertEqual(generated.status_code, 200)
        variant_paths = [variant["storage_path"] for variant in generated.data["asset"]["metadata"]["responsive"]["variants"] if variant["status"] == "generated"]
        self.assertTrue(any(default_storage.exists(path) for path in variant_paths))

        archive = self._client().post(f"/api/v1/documents/{upload.data['id']}/archive/", {}, format="json", HTTP_HOST=HOST_A)

        self.assertEqual(archive.status_code, 200)
        for path in variant_paths:
            self.assertFalse(default_storage.exists(path))
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset_id=upload.data["id"], event_type="derivatives_cleaned").exists())

    def test_maintenance_endpoint_reports_derivative_and_storage_health(self):
        self._upload_image()

        response = self._client().get("/api/v1/documents/maintenance/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        self.assertGreater(response.data["assets"]["images"], 0)
        self.assertIn("derivatives", response.data)
        self.assertIn("storage", response.data)

    @override_settings(MEDIA_CDN_BASE_URL="https://cdn.example.edu/media")
    def test_public_download_uses_cdn_and_cache_control_when_configured(self):
        upload = self._upload_image()
        asset = FileAsset.objects.get(pk=upload.data["id"])

        payload = asset_access_url_payload(asset)

        self.assertEqual(payload["provider_status"], "cdn_public_url")
        self.assertTrue(payload["cdn_enabled"])
        self.assertTrue(payload["url"].startswith("https://cdn.example.edu/media/"))
        self.assertIn("max-age", payload["cache_control"])
