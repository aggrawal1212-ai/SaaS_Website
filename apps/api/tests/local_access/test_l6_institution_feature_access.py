from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.modules.models import TenantModule
from apps.tenants.models import Tenant, TenantOnboardingProfile


class L6InstitutionFeatureAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.platform_user = User.objects.create_superuser(
            email="platform-l6@example.com",
            password="test-pass-12345",
            full_name="Platform L6",
        )

    def _onboard(self, **overrides):
        payload = {
            "name": "L6 Test University",
            "short_name": "L6U",
            "slug": "l6-test-university",
            "institution_type": "university",
            "primary_email": "info@l6.example.edu",
            "admin_full_name": "L6 Master Admin",
            "admin_email": "admin@l6.example.edu",
            "admin_password": "test-pass-12345",
            "admin_access_code": "L6-CODE-123",
            "selected_feature_codes": ["ADMISSIONS", "ACCREDITATION"],
            "preset_key": "university_classic",
            "wizard_preset_key": "state_university_complete",
            "activate_now": True,
        }
        payload.update(overrides)
        client = APIClient()
        client.force_authenticate(self.platform_user)
        return client.post("/api/v1/platform/tenants/onboard/", payload, format="json")

    def test_platform_onboarding_stores_feature_access_and_requires_login_code(self):
        response = self._onboard()
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l6-test-university")
        profile = TenantOnboardingProfile.objects.get(tenant=tenant)

        self.assertEqual(profile.selected_feature_codes, ["ADMISSIONS", "ACCREDITATION"])
        self.assertTrue(profile.login_access_code_required)
        self.assertTrue(profile.login_access_code_hash)
        self.assertNotEqual(profile.login_access_code_hash, "L6-CODE-123")
        self.assertEqual(response.data["applied_feature_codes"], ["ACCREDITATION"])
        self.assertNotIn("admin_access_code", response.data)

        module_states = {
            row.module.code: row.is_enabled
            for row in TenantModule.objects.filter(tenant=tenant).select_related("module")
        }
        self.assertTrue(module_states["PUBLIC_WEBSITE"])
        self.assertTrue(module_states["WEBSITE_BUILDER"])
        # ADMISSIONS remains an informational website feature only. It must not
        # enable the full admissions application workflow module.
        self.assertFalse(module_states["ADMISSIONS"])
        self.assertTrue(module_states["ACCREDITATION"])
        self.assertFalse(module_states["EXAM_MANAGEMENT"])
        self.assertFalse(module_states["STUDENT_ERP"])
        self.assertFalse(module_states["LMS"])

    def test_tenant_login_requires_access_code_when_profile_requires_it(self):
        response = self._onboard(slug="l6-login-university", admin_email="login-admin@l6.example.edu")
        self.assertEqual(response.status_code, 201, response.data)

        client = APIClient()
        missing = client.post(
            "/api/v1/auth/login/",
            {"email": "login-admin@l6.example.edu", "password": "test-pass-12345"},
            format="json",
        )
        self.assertEqual(missing.status_code, 401)
        self.assertIn("access code", str(missing.data).lower())

        wrong = client.post(
            "/api/v1/auth/login/",
            {"email": "login-admin@l6.example.edu", "password": "test-pass-12345", "access_code": "WRONG"},
            format="json",
        )
        self.assertEqual(wrong.status_code, 401)

        ok = client.post(
            "/api/v1/auth/login/",
            {"email": "login-admin@l6.example.edu", "password": "test-pass-12345", "access_code": "L6-CODE-123"},
            format="json",
        )
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertIn("access", ok.data)
        self.assertIn("refresh", ok.data)

    def test_out_of_scope_feature_codes_are_rejected_during_onboarding(self):
        response = self._onboard(slug="l6-bad-feature", selected_feature_codes=["ADMISSIONS", "STUDENT_ERP"])
        self.assertEqual(response.status_code, 400)
        self.assertIn("future/not-enabled", str(response.data))
        self.assertFalse(Tenant.objects.filter(slug="l6-bad-feature").exists())
