from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.rbac.models import MembershipRole
from apps.tenants.models import Tenant, TenantDomain, TenantOnboardingProfile, TenantSettings, TenantTheme
from apps.tenants.onboarding import build_tenant_onboarding_handoff, platform_onboarding_overview


@override_settings(FRONTEND_BASE_URL="http://localhost:3000")
class P11OnboardingActivationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.platform_user = User.objects.create_superuser(
            email="platform-onboarding@example.com",
            password="test-pass-12345",
            full_name="Platform Onboarding Owner",
        )

    def test_platform_onboarding_creates_profile_and_handoff_payload(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.post(
            "/api/v1/platform/tenants/onboard/",
            {
                "name": "P11 University",
                "short_name": "P11U",
                "slug": "p11-university",
                "institution_type": "university",
                "primary_email": "info@p11.example.edu",
                "admin_full_name": "P11 Admin",
                "admin_email": "admin@p11.example.edu",
                "admin_password": "test-pass-12345",
                "preset_key": "university_classic",
                "wizard_preset_key": "state_university_complete",
                "onboarding_mode": "platform_assisted",
                "run_setup_wizard": True,
                "activate_now": True,
                "admin_access_code": "P11-CODE-123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        tenant = Tenant.objects.get(slug="p11-university")
        profile = TenantOnboardingProfile.objects.get(tenant=tenant)
        self.assertEqual(profile.primary_admin_email, "admin@p11.example.edu")
        self.assertEqual(profile.onboarding_mode, TenantOnboardingProfile.OnboardingMode.PLATFORM_ASSISTED)
        membership = TenantUserMembership.objects.get(tenant=tenant, user__email="admin@p11.example.edu")
        self.assertEqual(membership.designation, "Master Admin")
        self.assertTrue(MembershipRole.objects.filter(membership=membership, role__code="TENANT_ADMIN").exists())
        self.assertTrue(TenantSettings.objects.filter(tenant=tenant).exists())
        self.assertTrue(TenantTheme.objects.filter(tenant=tenant).exists())
        self.assertTrue(TenantDomain.objects.filter(tenant=tenant, domain="p11-university.heiplatform.local").exists())
        self.assertIn("handoff", response.data)
        self.assertEqual(response.data["handoff"]["tenant"]["slug"], tenant.slug)
        self.assertEqual(response.data["handoff"]["admin_login_url"], "http://localhost:3000/auth/login")
        self.assertEqual(response.data["handoff"]["admin_dashboard_url"], "http://localhost:3000/dashboard")
        self.assertEqual(response.data["handoff"]["master_admin"]["email"], "admin@p11.example.edu")
        self.assertIn("password", response.data["handoff"]["master_admin"]["password_note"].lower())
        self.assertEqual(
            response.data["handoff"]["handoff_links"]["summary_markdown_url"],
            "http://localhost:8000/api/v1/platform/tenants/p11-university/onboarding/export/",
        )
        self.assertTrue(response.data["handoff"]["handoff_steps"])
        self.assertNotIn("admin_password", response.data)

    def test_platform_onboarding_rejects_platform_email_for_master_admin(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.post(
            "/api/v1/platform/tenants/onboard/",
            {
                "name": "Bad Admin College",
                "slug": "bad-admin-college",
                "institution_type": "college",
                "admin_full_name": "Platform Owner",
                "admin_email": self.platform_user.email,
                "admin_password": "test-pass-12345",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("admin_email", response.data)
        self.assertFalse(Tenant.objects.filter(slug="bad-admin-college").exists())

    def test_platform_onboarding_normalizes_and_validates_slug_uniqueness(self):
        Tenant.objects.create(
            name="Existing College",
            slug="existing-college",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.post(
            "/api/v1/platform/tenants/onboard/",
            {
                "name": "Duplicate Slug College",
                "slug": "EXISTING-COLLEGE",
                "institution_type": "college",
                "admin_full_name": "Tenant Admin",
                "admin_email": "duplicate-admin@example.edu",
                "admin_password": "test-pass-12345",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("slug", response.data)

    def test_handoff_endpoint_and_lifecycle_actions_are_platform_only(self):
        tenant = Tenant.objects.create(
            name="Lifecycle College",
            short_name="LC",
            slug="lifecycle-college",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ONBOARDING,
        )
        TenantOnboardingProfile.objects.create(
            tenant=tenant,
            primary_admin_email="admin@lc.example.edu",
            lifecycle_status=TenantOnboardingProfile.LifecycleStatus.SETUP_IN_PROGRESS,
        )
        client = APIClient()
        client.force_authenticate(self.platform_user)

        detail = client.get(f"/api/v1/platform/tenants/{tenant.slug}/onboarding/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["tenant"]["slug"], tenant.slug)

        ready = client.post(
            f"/api/v1/platform/tenants/{tenant.slug}/onboarding/action/",
            {"action": "mark_ready", "notes": "Validated by support."},
            format="json",
        )
        self.assertEqual(ready.status_code, 200)
        tenant.refresh_from_db()
        tenant.onboarding_profile.refresh_from_db()
        self.assertEqual(tenant.onboarding_profile.lifecycle_status, TenantOnboardingProfile.LifecycleStatus.READY_FOR_HANDOFF)

        activated = client.post(
            f"/api/v1/platform/tenants/{tenant.slug}/onboarding/action/",
            {"action": "activate"},
            format="json",
        )
        self.assertEqual(activated.status_code, 200)
        tenant.refresh_from_db()
        tenant.onboarding_profile.refresh_from_db()
        self.assertEqual(tenant.status, Tenant.Status.ACTIVE)
        self.assertEqual(tenant.onboarding_profile.lifecycle_status, TenantOnboardingProfile.LifecycleStatus.ACTIVATED)

    def test_onboarding_reports_are_readable_without_writing_unrelated_data(self):
        tenant = Tenant.objects.create(
            name="Report Institute",
            short_name="RI",
            slug="report-institute",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        payload = build_tenant_onboarding_handoff(tenant)
        self.assertEqual(payload["tenant"]["slug"], "report-institute")
        self.assertIn(payload["handoff_status"], {"activated", "ready_for_handoff", "needs_setup", "setup_in_progress", "blocked"})
        self.assertEqual(payload["admin_login_url"], "http://localhost:3000/auth/login")
        self.assertFalse(TenantOnboardingProfile.objects.filter(tenant=tenant).exists())
        self.assertFalse(TenantSettings.objects.filter(tenant=tenant).exists())
        self.assertFalse(TenantTheme.objects.filter(tenant=tenant).exists())

        client = APIClient()
        client.force_authenticate(self.platform_user)
        detail = client.get(f"/api/v1/platform/tenants/{tenant.slug}/onboarding/")
        self.assertEqual(detail.status_code, 200)
        export = client.get(f"/api/v1/platform/tenants/{tenant.slug}/onboarding/export/")
        self.assertEqual(export.status_code, 200)
        self.assertIn("Master-admin first login", export.content.decode("utf-8"))
        self.assertFalse(TenantOnboardingProfile.objects.filter(tenant=tenant).exists())
        self.assertFalse(TenantSettings.objects.filter(tenant=tenant).exists())
        self.assertFalse(TenantTheme.objects.filter(tenant=tenant).exists())

        overview = platform_onboarding_overview(limit=10)
        self.assertGreaterEqual(overview["summary"]["tenant_count"], 1)
