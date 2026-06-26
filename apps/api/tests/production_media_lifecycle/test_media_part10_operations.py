from datetime import timedelta
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.direct_upload_events import process_direct_upload_provider_event
from apps.documents.metadata_io import import_document_metadata_csv
from apps.documents.models import DirectUploadSession, DocumentLifecycleEvent, FileAsset
from apps.documents.provider_setup import media_provider_setup_checklist
from apps.documents.review_reminders import send_document_review_reminders
from apps.notifications.models import Notification
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart10OperationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part10-admin@example.com", "TENANT_ADMIN")
        cls.owner = create_member(cls.tenant, "p7-part10-owner@example.com", "CONTENT_MANAGER")

    def _client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        return client

    def _asset(self, *, filename="review.pdf", owner=None, review_due_at=None, expires_at=None, visibility="tenant_private"):
        return FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            document_owner=owner,
            original_filename=filename,
            mime_type="application/pdf",
            size_bytes=128,
            visibility=visibility,
            storage_backend=FileAsset.StorageBackend.LOCAL,
            storage_path=f"tenants/{self.tenant.id}/private/test/{filename}",
            checksum="abc",
            review_due_at=review_due_at,
            expires_at=expires_at,
            metadata={"title": "Old title", "tags": ["old"]},
        )

    def test_document_review_reminder_creates_idempotent_notifications(self):
        asset = self._asset(owner=self.owner, review_due_at=timezone.localdate() + timedelta(days=2))

        result = send_document_review_reminders(tenant=self.tenant, window_days=7).as_dict()
        second = send_document_review_reminders(tenant=self.tenant, window_days=7).as_dict()

        self.assertEqual(result["scanned_assets"], 1)
        self.assertGreaterEqual(result["created_count"], 1)
        self.assertEqual(second["created_count"], 0)
        self.assertTrue(Notification.objects.filter(tenant=self.tenant, recipient_user=self.owner, category=Notification.Category.DOCUMENT).exists())
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type=DocumentLifecycleEvent.EventType.REVIEW_REMINDER_SENT).exists())

    def test_review_reminder_endpoint_dry_run_does_not_create_notifications(self):
        self._asset(owner=self.owner, review_due_at=timezone.localdate())

        response = self._client().get("/api/v1/documents/review-reminders/?window_days=7", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["dry_run"])
        self.assertEqual(Notification.objects.filter(tenant=self.tenant, category=Notification.Category.DOCUMENT).count(), 0)

    def test_metadata_csv_export_and_import_updates_governance_metadata(self):
        asset = self._asset(owner=self.owner)
        export_response = self._client().get("/api/v1/documents/metadata-csv/", HTTP_HOST=HOST_A)
        self.assertEqual(export_response.status_code, 200)
        self.assertIn("document-metadata-export.csv", export_response["Content-Disposition"])

        csv_body = (
            "id,original_filename,category_key,visibility,lifecycle_status,document_owner_email,review_due_at,expires_at,title,alt_text,caption,tags,notes,asset_type\n"
            f"{asset.id},{asset.original_filename},,public,active,{self.owner.email},2026-07-01,2026-08-01,Updated title,Alt text,Caption,tag1; tag2,Imported notes,prospectus\n"
        )
        result = import_document_metadata_csv(tenant=self.tenant, actor=self.admin, content=csv_body).as_dict()
        asset.refresh_from_db()

        self.assertEqual(result["updated"], 1)
        self.assertEqual(asset.visibility, FileAsset.Visibility.PUBLIC)
        self.assertEqual(asset.metadata["title"], "Updated title")
        self.assertEqual(asset.review_due_at.isoformat(), "2026-07-01")
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type=DocumentLifecycleEvent.EventType.METADATA_IMPORTED).exists())

    def test_provider_checklist_endpoint_reports_groups(self):
        payload = media_provider_setup_checklist(tenant=self.tenant)
        response = self._client().get("/api/v1/documents/provider-checklist/", HTTP_HOST=HOST_A)

        self.assertIn("summary", payload)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("groups", response.data)
        self.assertIn("production_ready", response.data["summary"])

    @override_settings(
        MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=True,
        MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET="event-secret",
        MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=True,
        MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=True,
        MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN=False,
    )
    def test_provider_event_webhook_completes_verified_direct_upload(self):
        session = DirectUploadSession.objects.create(
            tenant=self.tenant,
            requested_by=self.admin,
            provider=FileAsset.StorageBackend.LOCAL,
            status=DirectUploadSession.Status.PREPARED,
            original_filename="event.pdf",
            mime_type="application/pdf",
            size_bytes=16,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            storage_path=f"tenants/{self.tenant.id}/private/direct/event/event.pdf",
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        default_storage.save(session.storage_path, ContentFile(b"provider-event-payload"))

        response = APIClient().post(
            "/api/v1/documents/direct-uploads/provider-event-webhook/",
            {"session_id": str(session.id), "event_id": "evt-1", "scan_status": "clean"},
            format="json",
            HTTP_X_MEDIA_DIRECT_UPLOAD_EVENT_TOKEN="event-secret",
            HTTP_HOST=HOST_A,
        )
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["completed"])
        self.assertEqual(session.status, DirectUploadSession.Status.COMPLETED)
        self.assertTrue(FileAsset.objects.filter(id=session.asset_id, tenant=self.tenant).exists())
