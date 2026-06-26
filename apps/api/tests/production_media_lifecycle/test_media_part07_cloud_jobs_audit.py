from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.documents.direct_uploads import prepare_direct_upload_session
from apps.documents.models import DirectUploadSession, DocumentLifecycleEvent, FileAsset, MediaJob
from apps.documents.storage_health import media_storage_health_payload
from apps.documents.tasks import flag_due_documents_scheduled, process_media_jobs_scheduled, purge_archived_media_scheduled
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart07CloudJobsAuditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part07-admin@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _asset(self, *, filename="policy.pdf", visibility="tenant_private"):
        return FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            original_filename=filename,
            mime_type="application/pdf",
            size_bytes=128,
            visibility=visibility,
            storage_backend=FileAsset.StorageBackend.LOCAL,
            storage_path=f"tenants/{self.tenant.id}/private/test/{filename}",
            checksum="abc",
            metadata={"title": "Policy"},
        )

    def test_storage_health_endpoint_reports_direct_upload_policy(self):
        response = self._client().get("/api/v1/documents/storage/health/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["configured_backend"], "local")
        self.assertIn("direct_uploads", response.data)
        self.assertEqual(response.data["direct_uploads"]["status"], "disabled")

    @override_settings(MEDIA_DIRECT_UPLOADS_ENABLED=True, MEDIA_STORAGE_BACKEND="local")
    def test_direct_upload_prepare_local_returns_unsupported_session(self):
        response = self._client().post(
            "/api/v1/documents/direct-uploads/",
            {
                "original_filename": "large-prospectus.pdf",
                "mime_type": "application/pdf",
                "size_bytes": 1024,
                "visibility": "tenant_private",
                "metadata": {"title": "Large Prospectus"},
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 202, response.data)
        self.assertEqual(response.data["status"], DirectUploadSession.Status.UNSUPPORTED)
        self.assertEqual(response.data["provider"], "local")
        self.assertTrue(DirectUploadSession.objects.filter(tenant=self.tenant, original_filename="large-prospectus.pdf").exists())

    @override_settings(MEDIA_DIRECT_UPLOADS_ENABLED=True, MEDIA_STORAGE_BACKEND="s3", MEDIA_S3_BUCKET="bucket")
    def test_direct_upload_service_blocks_when_provider_sdk_or_runtime_missing(self):
        session = prepare_direct_upload_session(
            tenant=self.tenant,
            actor=self.admin,
            original_filename="cloud.pdf",
            mime_type="application/pdf",
            size_bytes=256,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            metadata={"title": "Cloud"},
        )

        self.assertIn(session.status, {DirectUploadSession.Status.PREPARED, DirectUploadSession.Status.UNSUPPORTED, DirectUploadSession.Status.FAILED})
        self.assertEqual(session.provider, FileAsset.StorageBackend.S3)
        self.assertTrue(session.storage_path.startswith(f"tenants/{self.tenant.id}/private/direct/"))

    def test_lifecycle_audit_endpoint_and_csv_export_are_tenant_scoped(self):
        asset = self._asset()
        DocumentLifecycleEvent.objects.create(
            tenant=self.tenant,
            asset=asset,
            actor=self.admin,
            event_type=DocumentLifecycleEvent.EventType.UPDATED,
            note="Audit endpoint test",
        )

        json_response = self._client().get("/api/v1/documents/lifecycle-events/", HTTP_HOST=HOST_A)
        csv_response = self._client().get("/api/v1/documents/lifecycle-events/?format=csv", HTTP_HOST=HOST_A)

        self.assertEqual(json_response.status_code, 200, json_response.data)
        self.assertEqual(json_response.data["results"][0]["event_type"], "updated")
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("text/csv", csv_response["Content-Type"])
        self.assertIn("Audit endpoint test", csv_response.content.decode())

    def test_scheduled_task_wrappers_return_aggregate_payloads(self):
        asset = self._asset(filename="queued.pdf")
        MediaJob.objects.create(
            tenant=self.tenant,
            asset=asset,
            job_type=MediaJob.JobType.METADATA_REPAIR,
            status=MediaJob.Status.QUEUED,
            created_by=self.admin,
        )

        jobs = process_media_jobs_scheduled(tenant_slug=self.tenant.slug, limit=5)
        lifecycle = flag_due_documents_scheduled(tenant_slug=self.tenant.slug)
        purged = purge_archived_media_scheduled(tenant_slug=self.tenant.slug, limit=5)
        health = media_storage_health_payload()

        self.assertEqual(jobs["processed"], 1)
        self.assertIn("changed", lifecycle)
        self.assertIn("purged", purged)
        self.assertIn("providers", health)
