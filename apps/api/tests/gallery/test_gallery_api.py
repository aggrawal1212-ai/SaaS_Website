from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus, GalleryAlbum, GalleryImage
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"
OTHER_HOST = "xyz.heiplatform.local"


class GalleryApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.other_admin = create_member(cls.other_tenant, "other@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _upload_file(self, client, filename="campus.svg", host=HOST):
        upload = SimpleUploadedFile(
            filename,
            b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>',
            content_type="image/svg+xml",
        )
        response = client.post(
            "/api/v1/documents/",
            {"file": upload, "visibility": FileAsset.Visibility.TENANT_PRIVATE},
            format="multipart",
            HTTP_HOST=host,
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def test_admin_can_create_album_and_image(self):
        client = self._client(self.admin)
        album_response = client.post(
            "/api/v1/gallery/albums/",
            {"title": "Campus", "slug": "campus", "description": "Campus photos", "status": "draft"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(album_response.status_code, 201, album_response.data)

        asset = self._upload_file(client)
        image_response = client.post(
            "/api/v1/gallery/images/",
            {"album": album_response.data["id"], "file_asset": asset["id"], "caption": "Main building", "sequence": 1},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(image_response.status_code, 201, image_response.data)
        self.assertEqual(image_response.data["file_name"], "campus.svg")

    def test_cross_tenant_album_and_file_are_rejected(self):
        client = self._client(self.admin)
        other_client = self._client(self.other_admin)
        other_album = GalleryAlbum.objects.create(
            tenant=self.other_tenant,
            title="Other",
            slug="other",
            status=ContentStatus.DRAFT,
        )
        other_asset = self._upload_file(other_client, filename="other.svg", host=OTHER_HOST)

        response = client.post(
            "/api/v1/gallery/images/",
            {"album": str(other_album.id), "file_asset": other_asset["id"], "caption": "Invalid"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("album", response.data)

    def test_publishing_album_makes_attached_files_public_and_public_endpoint_exposes_them(self):
        client = self._client(self.admin)
        album = GalleryAlbum.objects.create(
            tenant=self.tenant,
            title="Campus",
            slug="campus",
            status=ContentStatus.DRAFT,
        )
        asset_data = self._upload_file(client)
        asset = FileAsset.objects.get(id=asset_data["id"])
        GalleryImage.objects.create(tenant=self.tenant, album=album, file_asset=asset, caption="Main gate", sequence=1)
        self.assertEqual(asset.visibility, FileAsset.Visibility.TENANT_PRIVATE)

        publish_response = client.patch(
            f"/api/v1/gallery/albums/{album.id}/",
            {"status": "published"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(publish_response.status_code, 200, publish_response.data)
        asset.refresh_from_db()
        self.assertEqual(asset.visibility, FileAsset.Visibility.PUBLIC)

        public_response = APIClient().get("/api/v1/public/abc/gallery/")
        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(public_response.data["results"][0]["image_count"], 1)
        self.assertTrue(public_response.data["results"][0]["images"][0]["url"].startswith("/media/"))
