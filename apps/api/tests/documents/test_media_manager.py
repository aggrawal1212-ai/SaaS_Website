from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.documents.models import DocumentCategory, FileAsset
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class MediaManagerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant_a = Tenant.objects.create(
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
        cls.admin_a = create_member(cls.tenant_a, "media-admin-a@example.com", "TENANT_ADMIN")
        cls.admin_b = create_member(cls.tenant_b, "media-admin-b@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_media_manager_catalog_exposes_academic_asset_types(self):
        response = self._client(self.admin_a).get("/api/v1/media-manager/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertIn("catalog", response.data)
        purposes = {row["key"] for row in response.data["catalog"]["asset_purposes"]}
        self.assertIn("logo", purposes)
        self.assertIn("hero_banner", purposes)
        self.assertIn("prospectus", purposes)
        self.assertIn("syllabus", purposes)
        self.assertIn("disclosure_document", purposes)
        self.assertIn("summary", response.data)
        self.assertIn("assets", response.data)

    def test_seed_categories_creates_recommended_academic_categories(self):
        response = self._client(self.admin_a).post("/api/v1/media-manager/seed-categories/", {}, format="json", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data["result"]["created"], 8)
        keys = set(DocumentCategory.objects.filter(tenant=self.tenant_a).values_list("key", flat=True))
        self.assertIn("branding-assets", keys)
        self.assertIn("ugc-disclosures", keys)
        self.assertIn("academics", keys)
        self.assertFalse(DocumentCategory.objects.filter(tenant=self.tenant_b, key="branding-assets").exists())

    def test_upload_media_asset_classifies_metadata_and_category(self):
        file = SimpleUploadedFile("campus.jpg", b"fake-image", content_type="image/jpeg")
        response = self._client(self.admin_a).post(
            "/api/v1/media-manager/",
            {
                "file": file,
                "asset_type": "hero_banner",
                "title": "Campus banner",
                "alt_text": "Main campus building",
                "caption": "Welcome banner",
                "tags": "homepage,campus",
                "visibility": "public",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["visibility"], FileAsset.Visibility.PUBLIC)
        self.assertEqual(response.data["metadata"]["asset_type"], "hero_banner")
        self.assertEqual(response.data["metadata"]["alt_text"], "Main campus building")
        self.assertEqual(response.data["category_key"], "homepage-banners")
        self.assertEqual(response.data["media"]["asset_type_label"], "Hero banner / slider image")

        list_response = self._client(self.admin_a).get("/api/v1/media-manager/?asset_type=hero_banner", HTTP_HOST=HOST_A)
        self.assertEqual(list_response.status_code, 200)
        ids = {row["id"] for row in list_response.data["assets"]}
        self.assertIn(response.data["id"], ids)
        self.assertEqual(list_response.data["summary"]["by_purpose"]["hero_banner"], 1)

    def test_media_manager_is_tenant_scoped(self):
        file_a = SimpleUploadedFile("abc-logo.png", b"abc", content_type="image/png")
        upload_a = self._client(self.admin_a).post(
            "/api/v1/media-manager/",
            {"file": file_a, "asset_type": "logo", "title": "ABC Logo", "visibility": "public"},
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(upload_a.status_code, 201)

        file_b = SimpleUploadedFile("xyz-logo.png", b"xyz", content_type="image/png")
        upload_b = self._client(self.admin_b).post(
            "/api/v1/media-manager/",
            {"file": file_b, "asset_type": "logo", "title": "XYZ Logo", "visibility": "public"},
            format="multipart",
            HTTP_HOST=HOST_B,
        )
        self.assertEqual(upload_b.status_code, 201)

        response = self._client(self.admin_a).get("/api/v1/media-manager/", HTTP_HOST=HOST_A)
        ids = {row["id"] for row in response.data["assets"]}
        self.assertIn(upload_a.data["id"], ids)
        self.assertNotIn(upload_b.data["id"], ids)
