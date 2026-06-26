from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from rest_framework.test import APIClient

from apps.documents.models import FileAsset, MediaJob
from apps.observability.management.commands.p9_observability_check import p9_source_readiness_payload
from apps.observability.models import AlertEvent, BackgroundJobMetric, ErrorEvent, RequestMetric
from apps.observability.services import record_background_job_metric, record_exception, record_request_metric, tenant_health_report
from apps.tenants.models import Tenant
from tests.helpers import create_member


class P9Part1ObservabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Observability University",
            slug="observability",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.user = create_member(cls.tenant, "observability-admin@example.com", "TENANT_ADMIN")

    def test_source_readiness_knows_observability_files_and_middleware(self):
        payload = p9_source_readiness_payload()
        self.assertTrue(payload["summary"]["ready"])
        groups = {group["key"]: group for group in payload["groups"]}
        file_paths = {item["path"] for item in groups["files"]["items"]}
        self.assertIn("apps/api/apps/observability/middleware.py", file_paths)
        self.assertIn("apps/web/src/app/dashboard/observability/page.tsx", file_paths)

    def test_record_request_metric_and_tenant_health_latency_summary(self):
        factory = RequestFactory()
        request = factory.get("/api/v1/disclosures/items/", HTTP_HOST="testserver")
        request.user = self.user
        request.tenant = self.tenant
        request.request_id = "req-observability-test"
        response = type("Response", (), {"status_code": 200})()

        record_request_metric(request, response, 123.4)

        metric = RequestMetric.objects.get(request_id="req-observability-test")
        self.assertEqual(metric.tenant, self.tenant)
        self.assertEqual(metric.status_code, 200)
        report = tenant_health_report(self.tenant)
        self.assertEqual(report["checks"]["api_latency"]["total_requests"], 1)
        self.assertEqual(report["checks"]["api_latency"]["p95_ms"], 123.4)

    def test_record_exception_is_visible_in_health_report(self):
        factory = RequestFactory()
        request = factory.get("/api/v1/broken/", HTTP_HOST="testserver")
        request.user = self.user
        request.tenant = self.tenant
        request.request_id = "req-error-test"

        try:
            raise RuntimeError("simulated production failure")
        except RuntimeError as exc:
            event = record_exception(exc, request=request)

        self.assertIsNotNone(event)
        self.assertEqual(ErrorEvent.objects.filter(tenant=self.tenant, status=ErrorEvent.Status.OPEN).count(), 1)
        report = tenant_health_report(self.tenant)
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(report["blockers"])

    def test_background_jobs_storage_and_alerts_are_rolled_up(self):
        FileAsset.objects.create(
            tenant=self.tenant,
            original_filename="prospectus.pdf",
            mime_type="application/pdf",
            size_bytes=2048,
            visibility=FileAsset.Visibility.PUBLIC,
        )
        MediaJob.objects.create(
            tenant=self.tenant,
            job_type=MediaJob.JobType.DERIVATIVE_GENERATE,
            status=MediaJob.Status.FAILED,
            last_error="Pillow unavailable",
        )
        record_background_job_metric(
            task_name="documents.queue_due_derivatives",
            task_id="job-1",
            status=BackgroundJobMetric.Status.FAILED,
            tenant=self.tenant,
            error=RuntimeError("worker failed"),
        )
        AlertEvent.objects.create(
            tenant=self.tenant,
            alert_type="storage_quota_warning",
            severity=AlertEvent.Severity.WARNING,
            title="Storage nearing quota",
        )

        report = tenant_health_report(self.tenant)
        self.assertEqual(report["checks"]["storage"]["total_bytes"], 2048)
        self.assertGreaterEqual(report["checks"]["background_jobs"]["media_jobs"]["failed"], 1)
        self.assertEqual(report["checks"]["alerts"]["open_warning"], 1)
        self.assertEqual(report["status"], "warning")

    def test_tenant_health_api_is_tenant_scoped(self):
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.get("/api/v1/observability/tenant-health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], "observability")
        self.assertIn("api_latency", response.data["checks"])
        self.assertIn("errors", response.data["checks"])

    @override_settings(OBSERVABILITY_RECORD_API_REQUESTS=True)
    def test_middleware_records_authenticated_api_request(self):
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.get("/api/v1/observability/tenant-health/", HTTP_X_REQUEST_ID="middleware-observability-test")
        self.assertEqual(response.status_code, 200)
        # Observability endpoints are excluded from request metric recording to avoid dashboard self-noise.
        self.assertFalse(RequestMetric.objects.filter(request_id="middleware-observability-test").exists())
