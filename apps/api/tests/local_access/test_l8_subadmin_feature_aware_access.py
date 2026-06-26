from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.public_site.models import ContentStatus, PublicPage
from apps.rbac.models import MembershipRole, Role
from apps.rbac.permissions import user_permission_codes
from apps.tenants.models import Tenant, TenantOnboardingProfile


class L8SubAdminFeatureAwareAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def _tenant_with_admin(self, *, slug="l8-subadmin", selected_features=None, institution_type="government_college"):
        tenant = Tenant.objects.create(
            name=f"{slug} Institution",
            short_name="L8S",
            slug=slug,
            institution_type=institution_type,
            status=Tenant.Status.ACTIVE,
            primary_email=f"info@{slug}.example.edu",
        )
        TenantOnboardingProfile.objects.create(
            tenant=tenant,
            primary_admin_email=f"admin@{slug}.example.edu",
            selected_feature_codes=selected_features if selected_features is not None else ["ADMISSIONS"],
        )
        admin = User.objects.create_user(
            email=f"admin@{slug}.example.edu",
            password="test-pass-12345",
            full_name="Institution Admin",
        )
        membership = TenantUserMembership.objects.create(
            tenant=tenant,
            user=admin,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.ADMIN,
        )
        MembershipRole.objects.create(membership=membership, role=Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True))
        pages = {
            "about": PublicPage.objects.create(tenant=tenant, slug="about", title="About", page_type_key="about_institution", status=ContentStatus.PUBLISHED),
            "admissions": PublicPage.objects.create(tenant=tenant, slug="admissions", title="Admissions", page_type_key="admission_page", status=ContentStatus.PUBLISHED),
            "iqac": PublicPage.objects.create(tenant=tenant, slug="iqac", title="IQAC", page_type_key="iqac_page", status=ContentStatus.PUBLISHED),
        }
        client = APIClient()
        client.force_authenticate(admin)
        return tenant, admin, pages, client

    def test_subadmin_catalog_hides_areas_not_enabled_by_platform_features(self):
        tenant, _admin, _pages, client = self._tenant_with_admin(selected_features=["ADMISSIONS"])
        response = client.get("/api/v1/users/sub-admin-access/catalog/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["tenant"]["institution_type"], tenant.institution_type)
        area_keys = {area["key"] for area in response.data["areas"]}
        disabled_keys = {area["key"] for area in response.data["disabled_areas"]}
        self.assertIn("admissions_information", area_keys)
        self.assertNotIn("compliance", area_keys)
        self.assertNotIn("communication_gateway", area_keys)
        self.assertIn("compliance", disabled_keys)
        self.assertIn("communication_gateway", disabled_keys)
        self.assertEqual(response.data["selected_feature_codes"], ["ADMISSIONS"])
        template_keys = {template["key"] for template in response.data["templates"]}
        self.assertNotIn("compliance_assistant", template_keys)

    def test_subadmin_create_rejects_area_not_selected_by_platform_superuser(self):
        _tenant, _admin, _pages, client = self._tenant_with_admin(slug="l8-subadmin-area", selected_features=["ADMISSIONS"])
        response = client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "subarea@example.edu",
                "full_name": "Sub Area",
                "password": "test-pass-12345",
                "designation": "Coordinator",
                "access_template_key": "custom",
                "area_keys": ["compliance"],
                "page_scope": "none",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Area not enabled", str(response.data))

    def test_subadmin_page_assignment_rejects_hidden_feature_page(self):
        _tenant, _admin, pages, client = self._tenant_with_admin(slug="l8-subadmin-pages", selected_features=["ADMISSIONS"])
        response = client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "subpage@example.edu",
                "full_name": "Sub Page",
                "password": "test-pass-12345",
                "designation": "Page Coordinator",
                "access_template_key": "page_editor",
                "area_keys": ["pages"],
                "page_scope": "selected_pages",
                "page_ids": [str(pages["iqac"].id)],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("selected pages", str(response.data).lower())

    def test_subadmin_page_assignment_allows_selected_feature_page_without_workflow_permissions(self):
        tenant, _admin, pages, client = self._tenant_with_admin(slug="l8-subadmin-admissions", selected_features=["ADMISSIONS"])
        response = client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "subadmissions@example.edu",
                "full_name": "Sub Admissions",
                "password": "test-pass-12345",
                "designation": "Admissions Information Coordinator",
                "access_template_key": "custom",
                "area_keys": ["admissions_information", "pages"],
                "page_scope": "selected_pages",
                "page_ids": [str(pages["admissions"].id)],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        sub_user = User.objects.get(email="subadmissions@example.edu")
        codes = user_permission_codes(sub_user, tenant)
        self.assertIn("website.pages.edit", codes)
        self.assertIn("website.documents.manage", codes)
        self.assertNotIn("admissions.manage_applications", codes)
        self.assertNotIn("payments.manage_settings", codes)
        self.assertNotIn("exams.manage", codes)

    def test_admissions_page_assignment_rejected_when_admissions_feature_not_selected(self):
        _tenant, _admin, pages, client = self._tenant_with_admin(slug="l8-subadmin-no-adm", selected_features=["ACCREDITATION"])
        response = client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "subnoadm@example.edu",
                "full_name": "Sub No Admissions",
                "password": "test-pass-12345",
                "designation": "Page Coordinator",
                "access_template_key": "page_editor",
                "area_keys": ["pages"],
                "page_scope": "selected_pages",
                "page_ids": [str(pages["admissions"].id)],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("selected pages", str(response.data).lower())

    def test_auth_me_exposes_feature_access_for_dashboard_filtering(self):
        tenant, admin, _pages, _client = self._tenant_with_admin(slug="l8-me-feature", selected_features=["ADMISSIONS"])
        client = APIClient()
        client.force_authenticate(admin)
        response = client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("feature_access", response.data)
        self.assertIn("subadmin_scope", response.data)
        self.assertEqual(response.data["feature_access"]["tenant"]["slug"], tenant.slug)
        self.assertIn("ADMISSIONS", response.data["feature_access"]["selected_feature_codes"])
        surfaces = {item["key"]: item for item in response.data["feature_access"]["surfaces"]}
        self.assertTrue(surfaces["admissions_information"]["enabled"])
        self.assertFalse(surfaces["accreditation_disclosures"]["enabled"])
        self.assertFalse(response.data["subadmin_scope"]["is_object_scoped"])

    def test_auth_me_exposes_subadmin_assigned_scope_for_navigation(self):
        tenant, _admin, pages, client = self._tenant_with_admin(slug="l8-me-subnav", selected_features=["ADMISSIONS"])
        create_response = client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "subnav@example.edu",
                "full_name": "Sub Nav",
                "password": "test-pass-12345",
                "designation": "Admissions Information Coordinator",
                "access_template_key": "custom",
                "area_keys": ["admissions_information", "pages"],
                "page_scope": "selected_pages",
                "page_ids": [str(pages["admissions"].id)],
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, 201, create_response.data)
        sub_user = User.objects.get(email="subnav@example.edu")

        sub_client = APIClient()
        sub_client.force_authenticate(sub_user)
        response = sub_client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["current_tenant"]["slug"], tenant.slug)
        self.assertTrue(response.data["subadmin_scope"]["is_object_scoped"])
        self.assertEqual(set(response.data["subadmin_scope"]["allowed_area_keys"]), {"admissions_information", "pages"})
        self.assertEqual(response.data["subadmin_scope"]["assigned_page_ids"], [str(pages["admissions"].id)])
        self.assertIn("ADMISSIONS", response.data["feature_access"]["selected_feature_codes"])
