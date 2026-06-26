from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.security.models import DependencyScanRun
from apps.security.services import (
    production_environment_checklist,
    production_hardening_closeout_report,
    production_runbook_source_status,
    run_dependency_scan,
    seed_privacy_purposes,
    seed_security_controls,
)
from apps.tenants.models import Tenant


class P10Part4ProductionHardeningTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(
            name="Production Gate University",
            slug="production-gate",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        self.user = User.objects.create_user(email="release@example.com", password="pass", full_name="Release Manager")

    def test_runbook_source_status_tracks_required_p10_part4_files(self):
        status = production_runbook_source_status()
        self.assertTrue(any(item["path"] == "docs/PRODUCTION_DEPLOYMENT_RUNBOOK.md" for item in status["files"]))
        self.assertTrue(any(item["command"] == "p10_production_closeout_check" for item in status["commands"]))
        self.assertEqual(status["missing"], [])
        self.assertTrue(status["ready"])

    def test_local_environment_check_warns_without_blocking_when_not_strict(self):
        checklist = production_environment_checklist(strict=False)
        self.assertIn(checklist["status"], {"warning", "ready"})
        self.assertEqual(checklist["blockers"], [])
        self.assertTrue(any(item["key"] == "deployment_environment_declared" for item in checklist["items"]))

    @override_settings(
        DEPLOYMENT_ENVIRONMENT="production",
        DEPLOYMENT_RELEASE_ID="2026.06.16-test",
        SECRET_KEY="production-secret-key-with-enough-length-123456",
        DEBUG=False,
        ALLOWED_HOSTS=["api.example.edu"],
        CORS_ALLOWED_ORIGINS=["https://app.example.edu"],
        CSRF_TRUSTED_ORIGINS=["https://app.example.edu"],
        FRONTEND_BASE_URL="https://app.example.edu",
        PLATFORM_BASE_DOMAIN="example.edu",
        SECURE_SSL_REDIRECT=True,
        SECURE_HSTS_SECONDS=31536000,
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        MEDIA_STORAGE_BACKEND="s3",
        MEDIA_S3_BUCKET="hei-prod-media",
        PUBLIC_ANALYTICS_IP_HASH_SALT="analytics-salt",
        PRIVACY_IDENTIFIER_HASH_SALT="privacy-salt",
        OBSERVABILITY_ENABLED=True,
        OBSERVABILITY_RECORD_API_REQUESTS=True,
        PUBLIC_ANALYTICS_ENABLED=True,
        SUPPORT_IMPERSONATION_ENABLED=False,
        AUDIT_LOG_RETENTION_DAYS=365,
    )
    def test_strict_environment_check_has_no_configuration_blockers_when_production_values_are_set(self):
        checklist = production_environment_checklist(strict=True)
        blocked_keys = {item["key"] for item in checklist["blockers"]}
        self.assertNotIn("secret_key_not_default", blocked_keys)
        self.assertNotIn("debug_disabled", blocked_keys)
        self.assertNotIn("allowed_hosts_explicit", blocked_keys)
        self.assertNotIn("https_cookie_hsts_ready", blocked_keys)

    def test_final_closeout_report_aggregates_source_environment_security_and_operations(self):
        seed_security_controls(actor=self.user)
        seed_security_controls(tenant=self.tenant, actor=self.user)
        seed_privacy_purposes(tenant=self.tenant, actor=self.user)
        run_dependency_scan(scan_type=DependencyScanRun.ScanType.ALL, actor=self.user, execute=False)
        report = production_hardening_closeout_report(tenant=self.tenant, strict=False, include_launch=False)
        self.assertEqual(report["part"], "P10 Part 4")
        self.assertIn(report["status"], {"blocked", "warning", "ready"})
        self.assertIn("source", report)
        self.assertIn("environment", report)
        self.assertIn("security", report)
        self.assertIn("billing", report)
        self.assertIn("observability", report)

    def test_management_command_source_only_runs(self):
        call_command("p10_production_closeout_check", source_only=True, fail_on_blockers=True)
