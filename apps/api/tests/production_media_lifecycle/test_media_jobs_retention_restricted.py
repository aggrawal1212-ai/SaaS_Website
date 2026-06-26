from datetime import timedelta
import struct

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.jobs import enqueue_media_job, process_queued_media_jobs
from apps.documents.models import DocumentLifecycleEvent, FileAsset, MediaJob
from apps.documents.services import purge_archived_asset_files
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


def png_bytes(width: int = 640, height: int = 360) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
        + b"IEND"
    )


class ProductionMediaJobsRetentionRestrictedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part06-admin@example.com", "TENANT_ADMIN")
        cls.editor = create_member(cls.tenant, "p7-part06-editor@example.com", "CONTENT_EDITOR")

    def _client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        return client

    def _upload_pdf(self, visibility="tenant_private", filename="policy.pdf"):
        response = self._client().post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile(filename, b"%PDF-1.4 policy", content_type="application/pdf"),
                "visibility": visibility,
                "metadata": '{"title":"Policy"}',
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201, response.data)
        return FileAsset.objects.get(pk=response.data["id"])

    def _upload_image(self):
        response = self._client().post(
            "/api/v1/media-manager/",
            {
                "file": SimpleUploadedFile("hero.png", png_bytes(), content_type="image/png"),
                "asset_type": "hero_banner",
                "visibility": "public",
                "title": "Hero",
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201, response.data)
        return FileAsset.objects.get(pk=response.data["id"])

    def test_async_derivative_job_endpoint_creates_retryable_job_row(self):
        asset = self._upload_image()

        response = self._client().post(
            f"/api/v1/documents/{asset.id}/derivatives/jobs/",
            {"queue_first": True},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["job"]["status"], "queued")
        self.assertEqual(response.data["job"]["job_type"], "derivative_generate")
        self.assertTrue(MediaJob.objects.filter(asset=asset, job_type="derivative_generate").exists())
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="media_job_queued").exists())

    def test_local_media_job_runner_processes_queued_derivative_queue_job(self):
        asset = self._upload_image()
        job = enqueue_media_job(
            job_type=MediaJob.JobType.DERIVATIVE_QUEUE,
            asset=asset,
            actor=self.admin,
            payload={"force": True},
            dispatch=False,
        )

        result = process_queued_media_jobs(tenant=self.tenant, limit=5, actor=self.admin)

        self.assertEqual(result["processed"], 1)
        job.refresh_from_db()
        self.assertEqual(job.status, MediaJob.Status.SUCCEEDED)
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="media_job_completed").exists())

    def test_failed_media_job_can_be_retried_from_api(self):
        asset = self._upload_image()
        job = MediaJob.objects.create(
            tenant=self.tenant,
            asset=asset,
            job_type=MediaJob.JobType.DERIVATIVE_GENERATE,
            status=MediaJob.Status.FAILED,
            attempts=1,
            max_attempts=3,
            last_error="temporary worker failure",
            created_by=self.admin,
        )

        response = self._client().post(
            f"/api/v1/documents/jobs/{job.id}/retry/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "queued")
        self.assertTrue(response.data["can_retry"] is False)
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="media_job_retried").exists())

    def test_restricted_document_download_requires_restricted_permission_or_ownership(self):
        asset = self._upload_pdf(visibility="restricted", filename="confidential.pdf")

        denied = self._client(self.editor).get(f"/api/v1/documents/{asset.id}/download/", HTTP_HOST=HOST_A)
        allowed = self._client(self.admin).get(f"/api/v1/documents/{asset.id}/download/", HTTP_HOST=HOST_A)

        self.assertEqual(denied.status_code, 403)
        self.assertEqual(allowed.status_code, 200, allowed.data)
        self.assertEqual(allowed.data["visibility"], "restricted")

    @override_settings(MEDIA_ARCHIVE_RETENTION_DAYS=30)
    def test_archived_file_retention_and_expired_purge(self):
        asset = self._upload_pdf(filename="old-policy.pdf")
        self.assertTrue(default_storage.exists(asset.storage_path))

        archived = self._client().post(f"/api/v1/documents/{asset.id}/archive/", {}, format="json", HTTP_HOST=HOST_A)
        self.assertEqual(archived.status_code, 200, archived.data)
        asset.refresh_from_db()
        self.assertIsNotNone(asset.archived_at)
        self.assertIsNotNone(asset.archive_retention_until)
        self.assertIsNone(asset.physical_deleted_at)
        self.assertTrue(default_storage.exists(asset.storage_path))

        asset.archive_retention_until = timezone.now() - timedelta(days=1)
        asset.save(update_fields=["archive_retention_until", "updated_at"])
        result = purge_archived_asset_files(tenant=self.tenant, actor=self.admin)

        self.assertEqual(result["purged"], 1)
        asset.refresh_from_db()
        self.assertIsNotNone(asset.physical_deleted_at)
        self.assertFalse(default_storage.exists(asset.storage_path))
        self.assertTrue(DocumentLifecycleEvent.objects.filter(asset=asset, event_type="archive_purged").exists())
