from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.closeout import p7_closeout_payload, p7_source_readiness_payload
from apps.documents.models import DirectUploadProviderEventLog, FileAsset, MediaJob
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"


class ProductionMediaPart13CloseoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p7-part13-admin@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_source_readiness_knows_required_part_13_endpoint(self):
        payload = p7_source_readiness_payload()
        endpoint_group = next(group for group in payload["groups"] if group["key"] == "endpoints")
        endpoint_keys = {item["key"]: item["status"] for item in endpoint_group["items"]}

        self.assertEqual(endpoint_keys["document-p7-closeout"], "ready")
        self.assertTrue(any(group["key"] == "migrations" for group in payload["groups"]))

    def test_closeout_payload_reports_tenant_blockers(self):
        FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.admin,
            original_filename="missing-alt.png",
            mime_type="image/png",
            size_bytes=128,
            visibility=FileAsset.Visibility.PUBLIC,
            lifecycle_status=FileAsset.LifecycleStatus.ACTIVE,
            storage_path=f"tenants/{self.tenant.id}/public/p13/missing-alt.png",
            metadata={"alt_text_required": True, "security_scan": {"status": "clean"}},
        )
        MediaJob.objects.create(
            tenant=self.tenant,
            job_type=MediaJob.JobType.DERIVATIVE_GENERATE,
            status=MediaJob.Status.FAILED,
        )
        DirectUploadProviderEventLog.objects.create(
            tenant=self.tenant,
            provider="s3",
            status=DirectUploadProviderEventLog.Status.FAILED,
            storage_path=f"tenants/{self.tenant.id}/private/direct/p13/file.pdf",
            error_message="object missing",
        )

        payload = p7_closeout_payload(tenant=self.tenant, days=30)
        blocker_keys = {row["key"] for row in payload["blockers"]}

        self.assertEqual(payload["tenant"], "abc")
        self.assertEqual(payload["status"], "blocked")
        self.assertIn("missing_public_image_alt_text", blocker_keys)
        self.assertIn("failed_media_jobs", blocker_keys)
        self.assertIn("failed_provider_events", blocker_keys)

    def test_closeout_api_returns_json_and_csv(self):
        response = self._client().get("/api/v1/documents/p7-closeout/?days=30", HTTP_HOST=HOST_A)
        csv_response = self._client().get("/api/v1/documents/p7-closeout/?format=csv&days=30", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["phase"], "P7")
        self.assertIn(response.data["status"], {"ready", "warning", "blocked"})
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("p7-media-closeout.csv", csv_response["Content-Disposition"])
        self.assertIn("X-P7-Closeout-Status", csv_response)

    def test_closeout_command_outputs_json(self):
        buffer = StringIO()
        call_command("p7_media_closeout_check", "--tenant", "abc", "--days", "30", stdout=buffer)
        output = buffer.getvalue()

        self.assertIn('"phase": "P7"', output)
        self.assertIn('"tenant": "abc"', output)
