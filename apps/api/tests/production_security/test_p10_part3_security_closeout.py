from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.documents.direct_uploads import validate_direct_upload_request
from apps.documents.lifecycle import EICAR_TEST_STRING, validate_upload_guardrails
from apps.security.models import CspViolationReport, DependencyScanRun
from apps.security.services import (
    csp_report_summary,
    dependency_scan_summary,
    record_csp_violation_report,
    run_dependency_scan,
    security_closeout_report,
    seed_privacy_purposes,
    seed_security_controls,
)
from apps.tenants.models import Tenant


class P10Part3SecurityCloseoutTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(
            name="Closeout Test University",
            slug="closeout-test",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        self.user = User.objects.create_user(email="security@example.com", password="pass", full_name="Security Admin")
        self.factory = RequestFactory()

    def test_upload_guardrails_block_script_extension_svg_script_and_eicar(self):
        script = SimpleUploadedFile("payload.js", b"alert(1)", content_type="application/javascript")
        with self.assertRaises(ValidationError):
            validate_upload_guardrails(script)

        svg = SimpleUploadedFile("logo.svg", b"<svg><script>alert(1)</script></svg>", content_type="image/svg+xml")
        with self.assertRaises(ValidationError):
            validate_upload_guardrails(svg)

        eicar = SimpleUploadedFile("test.txt", EICAR_TEST_STRING, content_type="text/plain")
        with self.assertRaises(ValidationError):
            validate_upload_guardrails(eicar)

    def test_direct_upload_validation_blocks_dangerous_inputs_before_presign(self):
        with self.assertRaises(ValidationError):
            validate_direct_upload_request(
                original_filename="shell.sh",
                mime_type="application/x-sh",
                size_bytes=120,
                visibility="tenant_private",
            )
        with self.assertRaises(ValidationError):
            validate_direct_upload_request(
                original_filename="notes.pdf",
                mime_type="text/html",
                size_bytes=120,
                visibility="tenant_private",
            )

    @override_settings(PRIVACY_IDENTIFIER_HASH_SALT="privacy-test-salt")
    def test_csp_report_collector_hashes_request_identifiers(self):
        request = self.factory.post(
            "/api/v1/security/csp-reports/",
            data={},
            REMOTE_ADDR="203.0.113.55",
            HTTP_USER_AGENT="Test Browser/1.0",
        )
        report = record_csp_violation_report(
            request=request,
            tenant=self.tenant,
            payload={
                "csp-report": {
                    "document-uri": "https://college.example.edu/",
                    "violated-directive": "script-src 'self'",
                    "effective-directive": "script-src",
                    "blocked-uri": "https://evil.example/script.js",
                    "line-number": 10,
                    "sample": "inline script sample",
                }
            },
        )
        self.assertEqual(report.tenant, self.tenant)
        self.assertEqual(report.effective_directive, "script-src")
        self.assertEqual(report.status, CspViolationReport.Status.NEW)
        self.assertNotIn("203.0.113.55", report.ip_hash)
        self.assertNotIn("Test Browser", report.user_agent_hash)
        summary = csp_report_summary(tenant=self.tenant)
        self.assertEqual(summary["new"], 1)
        self.assertEqual(summary["top_directives"][0]["effective_directive"], "script-src")

    @override_settings(SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED=False)
    def test_dependency_scan_wrapper_records_skipped_scan_without_external_tools(self):
        scan = run_dependency_scan(scan_type=DependencyScanRun.ScanType.ALL, actor=self.user, execute=True)
        self.assertEqual(scan.status, DependencyScanRun.Status.SKIPPED)
        self.assertEqual(scan.findings["skipped_reason"], "execution_not_requested_or_not_enabled")
        summary = dependency_scan_summary()
        self.assertEqual(summary["latest"]["id"], str(scan.id))
        self.assertTrue(any(item["path"].endswith("package.json") for item in summary["manifest_status"]["manifests"]))

    def test_security_closeout_reports_csp_and_dependency_state(self):
        seed_security_controls(actor=self.user)
        seed_security_controls(tenant=self.tenant, actor=self.user)
        seed_privacy_purposes(tenant=self.tenant, actor=self.user)
        record_csp_violation_report(
            request=self.factory.post("/api/v1/security/csp-reports/", data={}, REMOTE_ADDR="127.0.0.1"),
            tenant=self.tenant,
            payload={"csp-report": {"effective-directive": "img-src", "blocked-uri": "data:"}},
        )
        run_dependency_scan(scan_type=DependencyScanRun.ScanType.ALL, actor=self.user, execute=False)
        report = security_closeout_report(tenant=self.tenant)
        self.assertIn(report["status"], {"blocked", "warning", "ready"})
        self.assertEqual(report["csp_reports"]["new"], 1)
        self.assertIsNotNone(report["dependency_scans"]["latest"])
        self.assertIn("tenant_security", report)
