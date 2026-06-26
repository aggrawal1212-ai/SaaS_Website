import hashlib
import hmac
import json
from datetime import timedelta
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.models import DirectUploadProviderEventLog, DirectUploadSession, FileAsset, MediaAuditReportDelivery, MediaJob
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart12OperationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part12-admin@example.com", "TENANT_ADMIN")
        cls.owner = create_member(cls.tenant, "p7-part12-owner@example.com", "CONTENT_MANAGER")

    def _client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        return client

    def _direct_session(self, *, save_object=True, size_bytes=19):
        body = b"part12-provider-obj"
        session = DirectUploadSession.objects.create(
            tenant=self.tenant,
            requested_by=self.admin,
            provider=FileAsset.StorageBackend.LOCAL,
            status=DirectUploadSession.Status.PREPARED,
            original_filename="event.pdf",
            mime_type="application/pdf",
            size_bytes=size_bytes if size_bytes is not None else len(body),
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            storage_path=f"tenants/{self.tenant.id}/private/direct/p12/{uuid4()}/event.pdf",
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        if save_object:
            default_storage.save(session.storage_path, ContentFile(body))
        return session, body

    @override_settings(
        MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=True,
        MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET="event-secret",
        MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED=True,
        MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED=True,
        MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET="hmac-secret",
        MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=True,
        MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=True,
        MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH=True,
    )
    def test_provider_event_webhook_accepts_hmac_signature_and_logs_event(self):
        session, body = self._direct_session(save_object=True, size_bytes=len(body := b"part12-provider-obj"))
        payload = {"session_id": str(session.id), "event_id": "evt-hmac", "size_bytes": len(body), "scan_status": "clean"}
        raw = json.dumps(payload).encode("utf-8")
        signature = hmac.new(b"hmac-secret", raw, hashlib.sha256).hexdigest()

        response = APIClient().post(
            "/api/v1/documents/direct-uploads/provider-event-webhook/",
            raw,
            content_type="application/json",
            HTTP_X_MEDIA_DIRECT_UPLOAD_EVENT_TOKEN="event-secret",
            HTTP_X_MEDIA_SIGNATURE=f"sha256={signature}",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertTrue(response.data["completed"])
        log = DirectUploadProviderEventLog.objects.get(event_reference="evt-hmac")
        self.assertEqual(log.status, DirectUploadProviderEventLog.Status.PROCESSED)
        self.assertEqual(log.signature_status, "passed")
        self.assertEqual(log.tenant, self.tenant)

    @override_settings(
        MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=True,
        MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET="event-secret",
        MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=True,
        MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=True,
        MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED=True,
    )
    def test_failed_provider_event_can_be_replayed_after_object_arrives(self):
        session, body = self._direct_session(save_object=False, size_bytes=len(b"part12-provider-obj"))
        response = APIClient().post(
            "/api/v1/documents/direct-uploads/provider-event-webhook/",
            {"session_id": str(session.id), "event_id": "evt-replay", "size_bytes": session.size_bytes},
            format="json",
            HTTP_X_MEDIA_DIRECT_UPLOAD_EVENT_TOKEN="event-secret",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)
        log = DirectUploadProviderEventLog.objects.get(event_reference="evt-replay")
        self.assertEqual(log.status, DirectUploadProviderEventLog.Status.FAILED)

        default_storage.save(session.storage_path, ContentFile(b"part12-provider-obj"))
        replay = self._client().post(
            "/api/v1/documents/direct-uploads/provider-event-logs/",
            {"event_log_id": str(log.id)},
            format="json",
            HTTP_HOST=HOST_A,
        )
        log.refresh_from_db()
        session.refresh_from_db()

        self.assertEqual(replay.status_code, 200, replay.data)
        self.assertEqual(log.status, DirectUploadProviderEventLog.Status.REPLAYED)
        self.assertEqual(log.replay_count, 1)
        self.assertEqual(session.status, DirectUploadSession.Status.COMPLETED)

    def test_governance_sla_reports_blockers_and_exports_csv(self):
        FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            original_filename="expired.pdf",
            mime_type="application/pdf",
            size_bytes=128,
            visibility=FileAsset.Visibility.PUBLIC,
            lifecycle_status=FileAsset.LifecycleStatus.EXPIRED,
            expires_at=timezone.localdate() - timedelta(days=1),
            storage_path=f"tenants/{self.tenant.id}/public/p12/expired.pdf",
            metadata={"security_scan": {"status": "pending"}},
        )
        MediaJob.objects.create(tenant=self.tenant, job_type=MediaJob.JobType.DERIVATIVE_GENERATE, status=MediaJob.Status.FAILED)

        response = self._client().get("/api/v1/documents/governance-sla/?days=30", HTTP_HOST=HOST_A)
        csv_response = self._client().get("/api/v1/documents/governance-sla/?format=csv&days=30", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "blocked")
        self.assertGreaterEqual(response.data["summary"]["blocker_count"], 1)
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("media-governance-sla.csv", csv_response["Content-Disposition"])

    def test_audit_report_delivery_dry_run_is_recorded(self):
        response = self._client().post(
            "/api/v1/documents/audit-report/deliveries/",
            {"days": 30, "dry_run": True},
            format="json",
            HTTP_HOST=HOST_A,
        )
        list_response = self._client().get("/api/v1/documents/audit-report/deliveries/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], MediaAuditReportDelivery.Status.SKIPPED)
        self.assertEqual(MediaAuditReportDelivery.objects.filter(tenant=self.tenant).count(), 1)
        self.assertEqual(list_response.status_code, 200, list_response.data)
        self.assertEqual(len(list_response.data["results"]), 1)
