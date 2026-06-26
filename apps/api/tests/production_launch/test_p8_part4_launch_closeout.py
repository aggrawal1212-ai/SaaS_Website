from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.public_site.models import ContentStatus, PublicPage
from apps.tenants.models import Tenant, TenantDomain
from apps.website_config.launch_closeout import p8_launch_closeout_payload, p8_source_readiness_payload, p8_tenant_launch_report
from tests.helpers import create_member


class P8Part4LaunchCloseoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Closeout University",
            slug="closeout",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="info@closeout.test",
            primary_phone="9999999999",
        )
        PublicPage.objects.create(
            tenant=cls.tenant,
            slug="about",
            title="About Closeout University",
            summary="About Closeout University.",
            status=ContentStatus.PUBLISHED,
        )
        TenantDomain.objects.create(
            tenant=cls.tenant,
            domain="www.closeout.edu.in",
            domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
            is_primary=True,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
            verified_at=timezone.now(),
            ssl_status=TenantDomain.SSLStatus.ACTIVE,
            redirect_mode=TenantDomain.RedirectMode.WWW_TO_APEX,
        )
        create_member(cls.tenant, "closeout-admin@example.com", "TENANT_ADMIN")

    def test_source_readiness_includes_part4_command_and_script(self):
        payload = p8_source_readiness_payload()
        groups = {group["key"]: group for group in payload["groups"]}
        self.assertIn("commands", groups)
        self.assertIn("scripts", groups)
        command_items = {item["path"]: item for item in groups["commands"]["items"]}
        self.assertEqual(command_items["apps/api/apps/website_config/management/commands/p8_launch_closeout_check.py"]["status"], "ready")
        self.assertTrue(payload["summary"]["ready"])

    @override_settings(FRONTEND_BASE_URL="https://www.closeout.edu.in")
    def test_tenant_closeout_report_contains_domain_seo_operations_and_launch_center(self):
        report = p8_tenant_launch_report(self.tenant)
        self.assertEqual(report["tenant"]["slug"], "closeout")
        self.assertIn(report["status"], {"ready", "warning", "blocked"})
        self.assertIn("domains", report)
        self.assertIn("seo", report)
        self.assertIn("public_operations", report)
        self.assertIn("launch_center", report)
        self.assertTrue(any(row["domain"] == "www.closeout.edu.in" for row in report["domains"]))

    def test_closeout_payload_aggregates_active_tenants(self):
        payload = p8_launch_closeout_payload()
        self.assertEqual(payload["phase"], "P8")
        self.assertEqual(payload["part"], "P8 Part 4")
        self.assertGreaterEqual(payload["summary"]["tenant_count"], 1)
        self.assertTrue(any(row["tenant"]["slug"] == "closeout" for row in payload["tenant_reports"]))
        self.assertIn(payload["status"], {"ready", "warning", "blocked"})
