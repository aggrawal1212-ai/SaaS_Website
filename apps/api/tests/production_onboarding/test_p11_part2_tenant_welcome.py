import zipfile
from io import BytesIO

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.models import TenantUserMembership
from apps.rbac.models import MembershipRole, Role
from apps.tenants.models import Tenant, TenantOnboardingProfile
from apps.tenants.onboarding import (
    build_starter_data_package_zip,
    build_tenant_welcome_package,
    render_handoff_summary_markdown,
)


class P11TenantWelcomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.tenant = Tenant.objects.create(
            name="Welcome University",
            short_name="WU",
            slug="welcome-university",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="info@welcome.example.edu",
        )
        cls.user = User.objects.create_user(
            email="admin@welcome.example.edu",
            password="test-pass-12345",
            full_name="Welcome Admin",
        )
        cls.membership = TenantUserMembership.objects.create(
            tenant=cls.tenant,
            user=cls.user,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.ADMIN,
        )
        role = Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True)
        MembershipRole.objects.create(membership=cls.membership, role=role)
        cls.platform_user = User.objects.create_superuser(
            email="platform-p11p2@example.com",
            password="test-pass-12345",
            full_name="Platform P11P2",
        )

    def test_welcome_package_is_read_only_and_reports_help_cards(self):
        self.assertFalse(TenantOnboardingProfile.objects.filter(tenant=self.tenant).exists())
        payload = build_tenant_welcome_package(self.tenant)
        self.assertEqual(payload["tenant"]["slug"], self.tenant.slug)
        self.assertTrue(payload["checklist"])
        self.assertTrue(payload["help_cards"])
        self.assertEqual(payload["starter_data_package"]["package_key"], "hei-starter-data-v1")
        self.assertFalse(TenantOnboardingProfile.objects.filter(tenant=self.tenant).exists())

    def test_tenant_welcome_endpoint_and_snapshot_action(self):
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.get("/api/v1/onboarding/welcome/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("checklist", response.data)
        self.assertFalse(TenantOnboardingProfile.objects.filter(tenant=self.tenant).exists())

        snapshot = client.post("/api/v1/onboarding/welcome/snapshot/", {}, format="json")
        self.assertEqual(snapshot.status_code, 200)
        profile = TenantOnboardingProfile.objects.get(tenant=self.tenant)
        self.assertIsNotNone(profile.last_checklist_at)
        self.assertIn("summary", profile.checklist_snapshot)


    def test_welcome_checklist_keeps_tenant_links_inside_tenant_dashboard(self):
        payload = build_tenant_welcome_package(self.tenant)
        action_urls = [item["action_url"] for item in payload["checklist"]]
        self.assertIn("/dashboard/website/setup", action_urls)
        self.assertNotIn("/dashboard/platform/billing", action_urls)
        self.assertTrue(all(not url.startswith("/dashboard/platform") for url in action_urls))

    def test_platform_user_without_tenant_cannot_open_tenant_welcome_endpoint(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.get("/api/v1/onboarding/welcome/")
        self.assertEqual(response.status_code, 403)

    def test_handoff_export_and_starter_zip_downloads(self):
        markdown = render_handoff_summary_markdown(self.tenant)
        self.assertIn("Institution Activation Handoff", markdown)
        self.assertIn(self.tenant.slug, markdown)

        zip_bytes = build_starter_data_package_zip(self.tenant)
        with zipfile.ZipFile(BytesIO(zip_bytes), "r") as zf:
            names = set(zf.namelist())
        self.assertIn("README.md", names)
        self.assertIn("departments.csv", names)
        self.assertIn("starter_pages.json", names)

        client = APIClient()
        client.force_authenticate(self.user)
        export_response = client.get("/api/v1/onboarding/handoff-summary/export/")
        self.assertEqual(export_response.status_code, 200)
        self.assertIn("text/markdown", export_response["Content-Type"])

        package_response = client.get("/api/v1/onboarding/starter-data-package/")
        self.assertEqual(package_response.status_code, 200)
        self.assertEqual(package_response["Content-Type"], "application/zip")

    def test_platform_can_export_tenant_handoff_and_starter_package(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)
        export_response = client.get(f"/api/v1/platform/tenants/{self.tenant.slug}/onboarding/export/")
        self.assertEqual(export_response.status_code, 200)
        self.assertIn("text/markdown", export_response["Content-Type"])
        package_response = client.get(f"/api/v1/platform/tenants/{self.tenant.slug}/starter-data-package/")
        self.assertEqual(package_response.status_code, 200)
        self.assertEqual(package_response["Content-Type"], "application/zip")
