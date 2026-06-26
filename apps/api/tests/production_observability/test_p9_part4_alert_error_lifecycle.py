from django.core.management import call_command
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.audit.services import audit_category_for_action, audit_risk_for_action
from apps.observability.management.commands.p9_observability_check import p9_observability_check_payload, p9_source_readiness_payload
from apps.observability.models import AlertEvent, ErrorEvent
from apps.observability.services import evaluate_health_alerts_for_tenant, record_exception
from apps.tenants.models import Tenant
from tests.helpers import create_member


class P9Part4AlertErrorLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Lifecycle University",
            slug="lifecycle",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.user = create_member(cls.tenant, "lifecycle-admin@example.com", "TENANT_ADMIN")

    def test_source_readiness_knows_p9_part4_closeout_files(self):
        payload = p9_source_readiness_payload()
        self.assertTrue(payload["summary"]["ready"])
        file_paths = {item["path"] for group in payload["groups"] if group["key"] == "files" for item in group["items"]}
        self.assertIn("P9_PART4_ALERT_ERROR_CLOSEOUT_CONTEXT.md", file_paths)
        self.assertIn("apps/api/tests/production_observability/test_p9_part4_alert_error_lifecycle.py", file_paths)
        closeout = p9_observability_check_payload(source_only=True)
        self.assertEqual(closeout["part"], "P9 Part 4")

    def test_record_exception_coalesces_repeated_open_error_events(self):
        factory = RequestFactory()
        request = factory.get("/api/v1/repeated-failure/", HTTP_HOST="testserver", HTTP_X_REQUEST_ID="error-merge-1")
        request.user = self.user
        request.tenant = self.tenant
        request.request_id = "error-merge-1"

        def emit_error():
            try:
                raise RuntimeError("repeatable failure")
            except RuntimeError as exc:
                return record_exception(exc, request=request)

        first = emit_error()
        second = emit_error()

        self.assertEqual(first.id, second.id)
        first.refresh_from_db()
        self.assertEqual(first.occurrence_count, 2)
        self.assertEqual(ErrorEvent.objects.filter(tenant=self.tenant).count(), 1)

    def test_error_lifecycle_endpoint_resolves_and_audits(self):
        event = ErrorEvent.objects.create(
            tenant=self.tenant,
            source=ErrorEvent.Source.API,
            severity=ErrorEvent.Severity.CRITICAL,
            status=ErrorEvent.Status.OPEN,
            exception_class="RuntimeError",
            message="Launch blocker",
            fingerprint="lifecycle-error-1",
        )
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.patch(
            f"/api/v1/observability/errors/{event.id}/",
            {"status": "resolved", "note": "Fixed in release candidate."},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        event.refresh_from_db()
        self.assertEqual(event.status, ErrorEvent.Status.RESOLVED)
        self.assertIsNotNone(event.resolved_at)
        self.assertEqual(event.resolved_by, self.user)
        self.assertEqual(audit_category_for_action("observability.error.resolved")["key"], "observability")
        self.assertEqual(audit_risk_for_action("observability.error.resolved"), "critical")
        self.assertTrue(AuditLog.objects.filter(tenant=self.tenant, action="observability.error.resolved").exists())

    def test_health_alert_evaluator_creates_acknowledges_and_auto_resolves_alerts(self):
        error = ErrorEvent.objects.create(
            tenant=self.tenant,
            source=ErrorEvent.Source.API,
            severity=ErrorEvent.Severity.CRITICAL,
            status=ErrorEvent.Status.OPEN,
            exception_class="RuntimeError",
            message="Critical production error",
            fingerprint="alert-evaluator-1",
        )

        payload = evaluate_health_alerts_for_tenant(tenant=self.tenant, actor=self.user)
        self.assertEqual(payload["summary"]["created"], 1)
        alert = AlertEvent.objects.get(tenant=self.tenant, source="p9_health_rule")
        self.assertEqual(alert.status, AlertEvent.Status.OPEN)
        self.assertEqual(alert.severity, AlertEvent.Severity.CRITICAL)

        client = APIClient()
        client.force_authenticate(self.user)
        ack_response = client.patch(
            f"/api/v1/observability/alerts/{alert.id}/",
            {"status": "acknowledged", "note": "Support is reviewing."},
            format="json",
        )
        self.assertEqual(ack_response.status_code, 200)
        alert.refresh_from_db()
        self.assertEqual(alert.status, AlertEvent.Status.ACKNOWLEDGED)
        self.assertEqual(alert.acknowledged_by, self.user)

        error.status = ErrorEvent.Status.RESOLVED
        error.resolved_by = self.user
        error.save(update_fields=["status", "resolved_by", "updated_at"])
        resolved_payload = evaluate_health_alerts_for_tenant(tenant=self.tenant, actor=self.user)
        self.assertEqual(resolved_payload["summary"]["auto_resolved"], 1)
        alert.refresh_from_db()
        self.assertEqual(alert.status, AlertEvent.Status.RESOLVED)
        self.assertEqual(alert.resolved_by, self.user)
        self.assertTrue(AuditLog.objects.filter(tenant=self.tenant, action="observability.alert.auto_resolved").exists())

    def test_evaluate_alerts_endpoint_is_tenant_scoped(self):
        ErrorEvent.objects.create(
            tenant=self.tenant,
            source=ErrorEvent.Source.API,
            severity=ErrorEvent.Severity.CRITICAL,
            status=ErrorEvent.Status.OPEN,
            exception_class="RuntimeError",
            message="Endpoint-created alert",
            fingerprint="alert-evaluator-api",
        )
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.post("/api/v1/observability/alerts/evaluate/", {}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], self.tenant.slug)
        self.assertEqual(response.data["summary"]["created"], 1)
        self.assertEqual(AlertEvent.objects.filter(tenant=self.tenant, source="p9_health_rule").count(), 1)
