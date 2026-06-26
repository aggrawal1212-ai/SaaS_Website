from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.billing import create_storage_snapshot_events
from apps.documents.cdn import process_cdn_invalidation_requests, queue_cdn_invalidation_for_asset
from apps.documents.models import CDNInvalidationRequest, DirectUploadSession, DocumentLifecycleEvent, FileAsset, MediaBillingEvent, RestrictedDocumentAccessGrant
from apps.documents.storage_lifecycle import storage_lifecycle_policy_payload
from apps.notifications.models import Notification
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart09ProviderOpsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part09-admin@example.com", "TENANT_ADMIN")
        cls.staff = create_member(cls.tenant, "p7-part09-staff@example.com", "CONTENT_MANAGER")

    def _client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        return client

    def _asset(self, *, filename="policy.pdf", visibility="tenant_private", size=128, owner=None):
        return FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            document_owner=owner,
            original_filename=filename,
            mime_type="application/pdf",
            size_bytes=size,
            visibility=visibility,
            storage_backend=FileAsset.StorageBackend.LOCAL,
            storage_path=f"tenants/{self.tenant.id}/public/test/{filename}",
            checksum="abc",
            metadata={"title": "Policy"},
        )

    @override_settings(MEDIA_CDN_INVALIDATION_ENABLED=True, MEDIA_CDN_INVALIDATION_PROVIDER="cloudflare", MEDIA_CDN_INVALIDATION_DRY_RUN=True)
    def test_cdn_invalidation_dry_run_marks_sent_without_provider_call(self):
        asset = self._asset(filename="public.pdf", visibility=FileAsset.Visibility.PUBLIC)
        queued = queue_cdn_invalidation_for_asset(asset, actor=self.admin, reason="test dry run")

        result = process_cdn_invalidation_requests(tenant=self.tenant, limit=10)
        queued.refresh_from_db()

        self.assertEqual(result["dry_run"], 1)
        self.assertEqual(queued.status, CDNInvalidationRequest.Status.SENT)
        self.assertEqual(queued.execution_mode, "dry_run")
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type=DocumentLifecycleEvent.EventType.CDN_INVALIDATION_EXECUTED).exists())

    def test_storage_lifecycle_policy_endpoint_reports_local_command_mode(self):
        payload = storage_lifecycle_policy_payload()
        response = self._client().get("/api/v1/documents/storage/lifecycle-policy/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("archive_retention_days", payload)
        self.assertEqual(response.data["backend"], payload["backend"])

    def test_billing_snapshot_and_csv_export(self):
        self._asset(size=512)
        result = create_storage_snapshot_events(tenant=self.tenant)
        response = self._client().get("/api/v1/documents/billing-events/?format=csv", HTTP_HOST=HOST_A)

        self.assertEqual(result["created_or_updated"], 1)
        self.assertEqual(response.status_code, 200)
        self.assertIn("media-billing-events.csv", response["Content-Disposition"])
        self.assertTrue(MediaBillingEvent.objects.filter(tenant=self.tenant, event_type=MediaBillingEvent.EventType.STORAGE_SNAPSHOT).exists())

    @override_settings(MEDIA_SCAN_CALLBACK_SHARED_SECRET="scan-secret")
    def test_public_scan_webhook_updates_completed_asset_metadata(self):
        asset = self._asset(filename="scan.pdf")
        session = DirectUploadSession.objects.create(
            tenant=self.tenant,
            asset=asset,
            requested_by=self.admin,
            provider=FileAsset.StorageBackend.LOCAL,
            status=DirectUploadSession.Status.COMPLETED,
            original_filename="scan.pdf",
            mime_type="application/pdf",
            size_bytes=16,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            storage_path=asset.storage_path,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        response = APIClient().post(
            f"/api/v1/documents/direct-uploads/{session.id}/public-scan-webhook/",
            {"scan_status": "clean", "engine": "clamav", "reference": "scan-1"},
            format="json",
            HTTP_X_MEDIA_SCAN_TOKEN="scan-secret",
            HTTP_HOST=HOST_A,
        )
        asset.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((asset.metadata.get("security_scan") or {}).get("status"), "clean")

    @override_settings(RESTRICTED_DOCUMENT_NOTIFY_ON_REVIEW=True)
    def test_restricted_access_review_creates_notification(self):
        asset = self._asset(filename="restricted.pdf", visibility=FileAsset.Visibility.RESTRICTED, owner=self.admin)
        grant = RestrictedDocumentAccessGrant.objects.create(
            tenant=self.tenant,
            asset=asset,
            requested_by=self.staff,
            reason="committee work",
        )
        response = self._client(self.admin).post(
            f"/api/v1/documents/restricted-access/{grant.id}/review/",
            {"decision": "approve", "review_note": "approved"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["notification_status"], "sent")
        self.assertTrue(Notification.objects.filter(tenant=self.tenant, recipient_user=self.staff, category=Notification.Category.DOCUMENT).exists())
