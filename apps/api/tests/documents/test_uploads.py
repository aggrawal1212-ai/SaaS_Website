from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures.models import TenantDisclosureItem
from apps.disclosures.tasks import flag_expired_disclosures
from apps.documents.models import FileAsset
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class DocumentUploadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College", slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE, status=Tenant.Status.ACTIVE,
        )
        cls.officer = create_member(cls.tenant, "officer@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver@example.com", "DISCLOSURE_APPROVER")
        cls.officer_b = create_member(cls.tenant_b, "officer-b@example.com", "DISCLOSURE_OFFICER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _upload(self, user, host=HOST):
        file = SimpleUploadedFile(
            "annual-report-2024.pdf", b"%PDF-1.4 test", content_type="application/pdf"
        )
        return self._client(user).post(
            "/api/v1/documents/", {"file": file}, format="multipart", HTTP_HOST=host
        )

    def test_officer_can_upload_file(self):
        response = self._upload(self.officer)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["original_filename"], "annual-report-2024.pdf")
        self.assertEqual(response.data["visibility"], "tenant_private")
        self.assertIsNone(response.data["url"])
        asset = FileAsset.objects.get(pk=response.data["id"])
        self.assertEqual(asset.tenant_id, self.tenant.id)
        self.assertIn(f"tenants/{self.tenant.id}/private/", asset.storage_path)

    def test_unauthenticated_upload_rejected(self):
        file = SimpleUploadedFile("x.pdf", b"data", content_type="application/pdf")
        response = APIClient().post(
            "/api/v1/documents/", {"file": file}, format="multipart", HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 401)

    def test_attach_publish_exposes_document_publicly(self):
        upload = self._upload(self.officer)
        item = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-07")
        base = f"/api/v1/disclosures/items/{item.id}"
        officer = self._client(self.officer)
        approver = self._client(self.approver)

        officer.patch(f"{base}/draft/", {"title": "Annual Reports"}, HTTP_HOST=HOST)
        response = officer.post(
            f"{base}/draft/documents/",
            {"file_asset_id": upload.data["id"], "document_label": "Annual Report 2024", "is_primary": True},
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)

        officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        approver.post(f"{base}/approve/", HTTP_HOST=HOST)
        approver.post(f"{base}/publish/", HTTP_HOST=HOST)

        asset = FileAsset.objects.get(pk=upload.data["id"])
        self.assertEqual(asset.visibility, FileAsset.Visibility.PUBLIC)

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST)
        documents = response.data["results"][0]["documents"]
        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0]["label"], "Annual Report 2024")
        self.assertTrue(documents[0]["url"])

    def test_cannot_attach_other_tenants_file(self):
        upload = self._upload(self.officer)  # belongs to tenant A
        item_b = TenantDisclosureItem.objects.get(
            tenant=self.tenant_b, definition__code="UGC-A-07"
        )
        response = self._client(self.officer_b).post(
            f"/api/v1/disclosures/items/{item_b.id}/draft/documents/",
            {"file_asset_id": upload.data["id"]},
            HTTP_HOST="xyz.heiplatform.local",
        )
        self.assertEqual(response.status_code, 400)

    def test_expiry_task_flags_overdue_items(self):
        item = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-01")
        item.status = TenantDisclosureItem.Status.PUBLISHED
        item.next_review_due_at = timezone.now() - timezone.timedelta(days=1)
        item.save(update_fields=["status", "next_review_due_at", "updated_at"])

        count = flag_expired_disclosures()
        self.assertEqual(count, 1)
        item.refresh_from_db()
        self.assertEqual(item.status, TenantDisclosureItem.Status.EXPIRED)

    def test_tenant_admin_can_make_document_public_and_path_moves_to_public_scope(self):
        admin = create_member(self.tenant, "admin-docs@example.com", "TENANT_ADMIN")
        upload = self._upload(admin)
        asset_id = upload.data["id"]
        old_path = FileAsset.objects.get(pk=asset_id).storage_path

        response = self._client(admin).patch(
            f"/api/v1/documents/{asset_id}/",
            {"visibility": "public", "metadata": {"title": "Annual Report", "tags": ["ugc"]}},
            format="json",
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["visibility"], "public")
        self.assertTrue(response.data["url"])
        self.assertIn(f"tenants/{self.tenant.id}/public/", response.data["storage_path"])
        self.assertNotEqual(old_path, response.data["storage_path"])
        self.assertEqual(response.data["metadata"]["title"], "Annual Report")

    def test_officer_cannot_make_document_public_directly(self):
        upload = self._upload(self.officer)
        response = self._client(self.officer).patch(
            f"/api/v1/documents/{upload.data['id']}/",
            {"visibility": "public"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 403)

    def test_document_list_is_tenant_scoped_and_searchable(self):
        admin = create_member(self.tenant, "admin-doc-list@example.com", "TENANT_ADMIN")
        other_upload = self._upload(self.officer_b, host="xyz.heiplatform.local")
        upload = self._client(admin).post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile("iqac-report.txt", b"quality", content_type="text/plain"),
                "metadata": '{"title":"IQAC Report"}',
            },
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(upload.status_code, 201)

        response = self._client(admin).get("/api/v1/documents/", {"q": "iqac"}, HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data}
        self.assertIn(upload.data["id"], ids)
        self.assertNotIn(other_upload.data["id"], ids)

    def test_unattached_document_can_be_deleted_by_admin(self):
        admin = create_member(self.tenant, "admin-doc-delete@example.com", "TENANT_ADMIN")
        upload = self._upload(admin)
        response = self._client(admin).delete(
            f"/api/v1/documents/{upload.data['id']}/",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(FileAsset.objects.filter(pk=upload.data["id"]).exists())

    def test_attached_disclosure_document_cannot_be_deleted(self):
        admin = create_member(self.tenant, "admin-doc-attached@example.com", "TENANT_ADMIN")
        upload = self._upload(admin)
        item = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-07")
        base = f"/api/v1/disclosures/items/{item.id}"
        client = self._client(admin)
        client.patch(f"{base}/draft/", {"title": "Annual Reports"}, HTTP_HOST=HOST)
        client.post(
            f"{base}/draft/documents/",
            {"file_asset_id": upload.data["id"], "document_label": "Annual Report"},
            HTTP_HOST=HOST,
        )

        response = client.delete(f"/api/v1/documents/{upload.data['id']}/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 400)
        self.assertTrue(FileAsset.objects.filter(pk=upload.data["id"]).exists())
