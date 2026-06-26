import json
from datetime import timedelta
from django.core import mail
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.documents.direct_upload_events import process_direct_upload_provider_event
from apps.documents.metadata_io import import_document_metadata_csv
from apps.documents.models import DirectUploadSession, FileAsset
from apps.documents.review_reminders import send_document_review_reminders
from apps.notifications.models import Notification
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart11HardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command

        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part11-admin@example.com", "TENANT_ADMIN")
        cls.owner = create_member(cls.tenant, "p7-part11-owner@example.com", "CONTENT_MANAGER")

    def _client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        return client

    def _asset(self, **kwargs):
        defaults = {
            "tenant": self.tenant,
            "uploaded_by": self.admin,
            "document_owner": self.owner,
            "original_filename": "audit.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 128,
            "visibility": FileAsset.Visibility.TENANT_PRIVATE,
            "storage_backend": FileAsset.StorageBackend.LOCAL,
            "storage_path": f"tenants/{self.tenant.id}/private/test/audit.pdf",
            "checksum": "abc",
            "metadata": {"title": "Audit"},
        }
        defaults.update(kwargs)
        return FileAsset.objects.create(**defaults)

    def _direct_session(self, *, size_bytes=16):
        session = DirectUploadSession.objects.create(
            tenant=self.tenant,
            requested_by=self.admin,
            provider=FileAsset.StorageBackend.LOCAL,
            status=DirectUploadSession.Status.PREPARED,
            original_filename="event.pdf",
            mime_type="application/pdf",
            size_bytes=size_bytes,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            storage_path=f"tenants/{self.tenant.id}/private/direct/event/event.pdf",
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        default_storage.save(session.storage_path, ContentFile(b"provider-event-payload"))
        return session

    @override_settings(
        MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET="event-secret",
        MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=True,
        MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=True,
        MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH=True,
    )
    def test_sns_wrapped_s3_created_event_completes_session(self):
        session = self._direct_session(size_bytes=len(b"provider-event-payload"))
        s3_event = {
            "Records": [{
                "eventName": "ObjectCreated:Put",
                "eventID": "evt-s3-1",
                "s3": {
                    "bucket": {"name": "media-test"},
                    "object": {"key": session.storage_path, "size": session.size_bytes, "eTag": "etag"},
                },
            }]
        }
        result = process_direct_upload_provider_event(payload={"Message": json.dumps(s3_event)}, secret="event-secret")
        session.refresh_from_db()

        self.assertTrue(result["completed"])
        self.assertEqual(session.status, DirectUploadSession.Status.COMPLETED)
        self.assertTrue(FileAsset.objects.filter(pk=session.asset_id, tenant=self.tenant).exists())

    @override_settings(MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET="event-secret")
    def test_delete_event_is_rejected_for_direct_upload_completion(self):
        session = self._direct_session(size_bytes=len(b"provider-event-payload"))
        payload = {"Records": [{"eventName": "ObjectRemoved:Delete", "s3": {"object": {"key": session.storage_path}}}]}

        with self.assertRaises(ValidationError):
            process_direct_upload_provider_event(payload=payload, secret="event-secret")

    @override_settings(MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET="event-secret", MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH=True)
    def test_event_size_mismatch_is_reported_as_conflict(self):
        session = self._direct_session(size_bytes=len(b"provider-event-payload"))

        with self.assertRaises(ValidationError):
            process_direct_upload_provider_event(
                payload={"session_id": str(session.id), "event_id": "evt-mismatch", "size_bytes": session.size_bytes + 99},
                secret="event-secret",
            )

    @override_settings(
        DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED=True,
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="noreply@example.com",
        FRONTEND_BASE_URL="https://portal.example.com",
    )
    def test_review_reminder_sends_email_once_for_new_notification(self):
        asset = self._asset(review_due_at=timezone.localdate() + timedelta(days=1))

        result = send_document_review_reminders(tenant=self.tenant, window_days=7).as_dict()
        second = send_document_review_reminders(tenant=self.tenant, window_days=7).as_dict()

        self.assertGreaterEqual(result["email_sent_count"], 1)
        self.assertEqual(second["email_sent_count"], 0)
        self.assertTrue(mail.outbox)
        self.assertIn(asset.original_filename, mail.outbox[0].subject)
        notification = Notification.objects.filter(tenant=self.tenant, recipient_user=self.owner).first()
        self.assertEqual(notification.metadata.get("email_delivery", {}).get("status"), "sent")

    def test_metadata_import_conflict_requires_force(self):
        asset = self._asset(metadata={"title": "Old"})
        old_updated_at = asset.updated_at.isoformat()
        asset.metadata = {"title": "Changed elsewhere"}
        asset.save(update_fields=["metadata", "updated_at"])
        csv_body = (
            "id,visibility,lifecycle_status,document_owner_email,review_due_at,expires_at,title,updated_at\n"
            f"{asset.id},tenant_private,active,{self.owner.email},,,Spreadsheet title,{old_updated_at}\n"
        )

        dry = import_document_metadata_csv(tenant=self.tenant, actor=self.admin, content=csv_body, dry_run=True).as_dict()
        forced = import_document_metadata_csv(tenant=self.tenant, actor=self.admin, content=csv_body, force=True).as_dict()
        asset.refresh_from_db()

        self.assertEqual(dry["conflict_count"], 1)
        self.assertEqual(dry["updated"], 0)
        self.assertEqual(forced["updated"], 1)
        self.assertEqual(asset.metadata["title"], "Spreadsheet title")

    def test_media_audit_report_endpoint_exports_csv(self):
        self._asset(visibility=FileAsset.Visibility.PUBLIC, public_download_count=3)

        response = self._client().get("/api/v1/documents/audit-report/?format=csv&days=30", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertIn("media-audit-report.csv", response["Content-Disposition"])
        self.assertIn("summary", response.content.decode())
