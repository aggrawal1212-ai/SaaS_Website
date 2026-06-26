from datetime import timedelta

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.direct_uploads import prepare_direct_upload_session, record_direct_upload_scan_callback, verify_direct_upload_object
from apps.documents.models import (
    CDNInvalidationRequest,
    DirectUploadSession,
    DocumentLifecycleEvent,
    FileAsset,
    RestrictedDocumentAccessGrant,
    TenantMediaQuota,
)
from apps.documents.quotas import check_upload_quota, tenant_media_quota_payload
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart08GovernanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part08-admin@example.com", "TENANT_ADMIN")
        cls.staff = create_member(cls.tenant, "p7-part08-staff@example.com", "CONTENT_MANAGER")

    def _client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        return client

    def _asset(self, *, filename="policy.pdf", visibility="tenant_private", size=128):
        return FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            original_filename=filename,
            mime_type="application/pdf",
            size_bytes=size,
            visibility=visibility,
            storage_backend=FileAsset.StorageBackend.LOCAL,
            storage_path=f"tenants/{self.tenant.id}/private/test/{filename}",
            checksum="abc",
            metadata={"title": "Policy"},
        )

    def test_quota_payload_and_enforcement_blocks_oversized_upload(self):
        TenantMediaQuota.objects.create(tenant=self.tenant, max_storage_bytes=100, is_enforced=True)
        self._asset(size=90)
        payload = tenant_media_quota_payload(tenant=self.tenant)

        self.assertEqual(payload["usage"]["total_size_bytes"], 90)
        with self.assertRaises(Exception):
            check_upload_quota(
                tenant=self.tenant,
                size_bytes=50,
                visibility=FileAsset.Visibility.TENANT_PRIVATE,
                actor=self.admin,
            )

    @override_settings(MEDIA_DIRECT_UPLOADS_ENABLED=True, MEDIA_STORAGE_BACKEND="local", MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=True)
    def test_direct_upload_object_verification_and_scan_callback(self):
        session = DirectUploadSession.objects.create(
            tenant=self.tenant,
            requested_by=self.admin,
            provider=FileAsset.StorageBackend.LOCAL,
            status=DirectUploadSession.Status.PREPARED,
            original_filename="scan.pdf",
            mime_type="application/pdf",
            size_bytes=16,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            storage_path=f"tenants/{self.tenant.id}/private/direct/test/scan.pdf",
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        saved = default_storage.save(session.storage_path, ContentFile(b"scan-payload"))
        self.assertEqual(saved, session.storage_path)

        verification = verify_direct_upload_object(session)
        session = record_direct_upload_scan_callback(session, status="clean", engine="clamav-test", reference="abc")

        self.assertTrue(verification["exists"])
        self.assertEqual(session.scan_status, "clean")

    def test_bulk_archive_and_cdn_invalidation_endpoints(self):
        public_asset = self._asset(filename="public.pdf", visibility=FileAsset.Visibility.PUBLIC)
        archive_asset = self._asset(filename="archive.pdf")

        cdn_response = self._client().post(
            "/api/v1/documents/cdn-invalidations/",
            {"asset_id": str(public_asset.id), "reason": "test"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        bulk_response = self._client().post(
            "/api/v1/documents/bulk-actions/",
            {"action": "archive", "asset_ids": [str(archive_asset.id)]},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(cdn_response.status_code, 201, cdn_response.data)
        self.assertEqual(bulk_response.status_code, 200, bulk_response.data)
        self.assertTrue(CDNInvalidationRequest.objects.filter(asset=public_asset).exists())
        archive_asset.refresh_from_db()
        self.assertEqual(archive_asset.lifecycle_status, FileAsset.LifecycleStatus.ARCHIVED)

    def test_restricted_access_request_and_review_workflow(self):
        asset = self._asset(filename="restricted.pdf", visibility=FileAsset.Visibility.RESTRICTED)

        request_response = self._client(self.staff).post(
            f"/api/v1/documents/{asset.id}/restricted-access/",
            {"reason": "Review committee work"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(request_response.status_code, 201, request_response.data)
        grant_id = request_response.data["id"]

        review_response = self._client(self.admin).post(
            f"/api/v1/documents/restricted-access/{grant_id}/review/",
            {"decision": "approve", "review_note": "approved for committee"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(review_response.status_code, 200, review_response.data)
        self.assertEqual(review_response.data["status"], RestrictedDocumentAccessGrant.Status.APPROVED)
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type=DocumentLifecycleEvent.EventType.RESTRICTED_ACCESS_APPROVED).exists())

    def test_media_analytics_endpoint_reports_public_downloads_and_quota(self):
        asset = self._asset(filename="download.pdf", visibility=FileAsset.Visibility.PUBLIC)
        DocumentLifecycleEvent.objects.create(
            tenant=self.tenant,
            asset=asset,
            event_type=DocumentLifecycleEvent.EventType.PUBLIC_DOWNLOADED,
            note="download test",
        )

        response = self._client().get("/api/v1/documents/analytics/?days=30", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["downloads"]["period_total"], 1)
        self.assertIn("quota", response.data)
