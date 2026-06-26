from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.modules.hierarchy import hierarchy_feature_access_payload
from apps.modules.models import Module, TenantModule
from apps.rbac.models import MembershipRole, Role
from apps.rbac.permissions import user_permission_codes
from apps.tenants.models import Tenant, TenantOnboardingProfile


class L8HierarchyFeatureAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.platform_user = User.objects.create_superuser(
            email="platform-l8@example.com",
            password="test-pass-12345",
            full_name="Platform L8",
        )

    def _onboard(self, **overrides):
        payload = {
            "name": "L8 Hierarchy University",
            "short_name": "L8U",
            "slug": "l8-hierarchy-university",
            "institution_type": "state_university",
            "primary_email": "info@l8.example.edu",
            "admin_full_name": "L8 Master Admin",
            "admin_email": "admin@l8.example.edu",
            "admin_password": "test-pass-12345",
            "admin_access_code": "L8-CODE-123",
            "selected_feature_codes": ["ADMISSIONS", "ACCREDITATION"],
            "preset_key": "university_classic",
            "wizard_preset_key": "state_university_complete_demo",
            "activate_now": True,
        }
        payload.update(overrides)
        client = APIClient()
        client.force_authenticate(self.platform_user)
        return client.post("/api/v1/platform/tenants/onboard/", payload, format="json")

    def test_admissions_selection_does_not_enable_full_admissions_workflow(self):
        response = self._onboard()
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-hierarchy-university")
        profile = TenantOnboardingProfile.objects.get(tenant=tenant)
        self.assertEqual(profile.selected_feature_codes, ["ADMISSIONS", "ACCREDITATION"])

        module_states = {
            row.module.code: row.is_enabled
            for row in TenantModule.objects.filter(tenant=tenant).select_related("module")
        }
        self.assertFalse(module_states["ADMISSIONS"])
        self.assertTrue(module_states["ACCREDITATION"])
        self.assertFalse(module_states["PAYMENTS"])
        self.assertFalse(module_states["EXAM_MANAGEMENT"])

        membership = TenantUserMembership.objects.get(tenant=tenant, user__email="admin@l8.example.edu")
        codes = user_permission_codes(membership.user, tenant)
        self.assertNotIn("admissions.manage_applications", codes)
        self.assertNotIn("payments.manage_settings", codes)
        self.assertNotIn("exams.manage", codes)

        payload = hierarchy_feature_access_payload(tenant)
        self.assertEqual(payload["status"], "ready")
        admissions_surface = next(item for item in payload["surfaces"] if item["key"] == "admissions_information")
        self.assertTrue(admissions_surface["enabled"])
        self.assertIsNone(admissions_surface["backend_module_code"])

    def test_institution_admin_cannot_toggle_feature_modules(self):
        response = self._onboard(slug="l8-toggle-university", admin_email="toggle-admin@l8.example.edu")
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-toggle-university")
        admin = User.objects.get(email="toggle-admin@l8.example.edu")

        client = APIClient()
        client.force_authenticate(admin)
        client.defaults["HTTP_X_TENANT_SLUG"] = tenant.slug
        response = client.patch("/api/v1/tenant-modules/ACCREDITATION/", {"is_enabled": False}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_platform_cannot_enable_blocked_workflow_module_in_local_phase(self):
        response = self._onboard(slug="l8-platform-toggle", admin_email="platform-toggle-admin@l8.example.edu")
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-platform-toggle")
        client = APIClient()
        client.force_authenticate(self.platform_user)
        client.defaults["HTTP_X_TENANT_SLUG"] = tenant.slug
        response = client.patch("/api/v1/tenant-modules/EXAM_MANAGEMENT/", {"is_enabled": True}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("not enableable", str(response.data))


    def test_platform_can_edit_created_institution_type_features_and_access_code_policy(self):
        response = self._onboard(slug="l8-editable-hierarchy", admin_email="editable-admin@l8.example.edu")
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-editable-hierarchy")

        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.patch(
            f"/api/v1/platform/tenants/{tenant.slug}/feature-access/",
            {
                "institution_type": "government_college",
                "selected_feature_codes": ["ADMISSIONS", "ACCREDITATION"],
                "admin_access_code_required": True,
                "admin_access_code": "GOVT-COLLEGE-2026",
                "notes": "Corrected hierarchy from platform dashboard.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        tenant.refresh_from_db()
        self.assertEqual(tenant.institution_type, "government_college")
        profile = TenantOnboardingProfile.objects.get(tenant=tenant)
        self.assertEqual(profile.selected_feature_codes, ["ADMISSIONS", "ACCREDITATION"])
        self.assertTrue(profile.login_access_code_required)
        self.assertTrue(profile.check_login_access_code("GOVT-COLLEGE-2026"))
        payload = hierarchy_feature_access_payload(tenant)
        self.assertEqual(payload["institution_profile"]["category"], "college")
        self.assertEqual(payload["institution_profile"]["subtype"], "government_college")

    def test_subtype_rejects_features_not_associated_with_that_institution_type(self):
        response = self._onboard(slug="l8-reject-feature", admin_email="reject-feature-admin@l8.example.edu")
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-reject-feature")
        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.patch(
            f"/api/v1/platform/tenants/{tenant.slug}/feature-access/",
            {
                "institution_type": "government_college",
                "selected_feature_codes": ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("not associated", str(response.data))

    def test_feature_access_endpoint_is_read_only(self):
        response = self._onboard(slug="l8-feature-api", admin_email="feature-api-admin@l8.example.edu")
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-feature-api")
        admin = User.objects.get(email="feature-api-admin@l8.example.edu")
        before = TenantModule.objects.filter(tenant=tenant, is_enabled=True).count()

        client = APIClient()
        client.force_authenticate(admin)
        client.defaults["HTTP_X_TENANT_SLUG"] = tenant.slug
        response = client.get("/api/v1/tenant-modules/feature-access/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ready")
        self.assertEqual(TenantModule.objects.filter(tenant=tenant, is_enabled=True).count(), before)

    def test_hierarchy_command_fails_on_blocked_modules(self):
        response = self._onboard(slug="l8-command-blocked", admin_email="command-blocked-admin@l8.example.edu")
        self.assertEqual(response.status_code, 201, response.data)
        tenant = Tenant.objects.get(slug="l8-command-blocked")
        blocked_module = Module.objects.get(code="EXAM_MANAGEMENT")
        TenantModule.objects.filter(tenant=tenant, module=blocked_module).update(is_enabled=True)

        with self.assertRaises(CommandError):
            call_command("check_hierarchy_feature_access", "--tenant", tenant.slug, "--fail-on-blockers", verbosity=0)
