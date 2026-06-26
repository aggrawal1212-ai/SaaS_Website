from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.website_config.pilot_readiness import local_pilot_readiness_report, render_pilot_readiness_markdown
from apps.website_config.sample_sites import prepare_institution_type_sample_sites, sample_site_slugs


class L7LocalPilotReadinessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def test_report_is_read_only_and_blocks_when_sample_sites_are_missing(self):
        report = local_pilot_readiness_report()

        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["summary"]["sample_site_count"], len(sample_site_slugs()))
        self.assertEqual(report["summary"]["sample_sites_ready"], 0)
        self.assertFalse(Tenant.objects.filter(slug__startswith="sample-").exists())
        self.assertGreater(report["summary"]["critical_failed"], 0)
        with self.assertRaises(CommandError):
            call_command("check_local_pilot_readiness", "--fail-on-blockers", verbosity=0)

    def test_report_passes_after_institution_type_sample_sites_are_prepared(self):
        prepare_institution_type_sample_sites(apply=True)

        report = local_pilot_readiness_report()

        self.assertEqual(report["summary"]["sample_sites_ready"], len(sample_site_slugs()))
        self.assertEqual(report["summary"]["critical_failed"], 0)
        self.assertEqual(report["status"], "ready")
        self.assertTrue(all(item["exists"] for item in report["sample_sites"]))
        self.assertIn("Local Pilot Readiness Report", render_pilot_readiness_markdown(report))
        call_command("check_local_pilot_readiness", "--fail-on-blockers", verbosity=0)


class L7LocalPilotReadinessApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.platform_user = User.objects.create_user(
            email="platform-pilot@example.com",
            password="test-pass-12345",
            full_name="Platform Pilot",
            is_platform_staff=True,
        )
        cls.tenant_user = User.objects.create_user(
            email="tenant-pilot@example.com",
            password="test-pass-12345",
            full_name="Tenant Pilot",
        )

    def test_platform_pilot_readiness_endpoint_is_platform_only_and_read_only(self):
        before_tenants = Tenant.objects.count()
        client = APIClient()
        client.force_authenticate(self.platform_user)

        response = client.get("/api/v1/platform/local-pilot-readiness/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["summary"]["sample_site_count"], len(sample_site_slugs()))
        self.assertEqual(Tenant.objects.count(), before_tenants)
        self.assertFalse(Tenant.objects.filter(slug__startswith="sample-").exists())

    def test_non_platform_user_cannot_open_platform_pilot_readiness_endpoint(self):
        client = APIClient()
        client.force_authenticate(self.tenant_user)

        response = client.get("/api/v1/platform/local-pilot-readiness/")

        self.assertEqual(response.status_code, 403)
