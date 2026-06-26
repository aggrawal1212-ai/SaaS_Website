from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.rbac.models import MembershipRole, Role
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"
OTHER_HOST = "xyz.heiplatform.local"


class UserRoleManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.viewer = create_member(cls.tenant, "viewer@example.com", "DISCLOSURE_OFFICER")
        cls.other_admin = create_member(cls.other_tenant, "other-admin@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_tenant_admin_can_create_membership_with_roles(self):
        response = self._client(self.admin).post(
            "/api/v1/users/",
            {
                "email": "new-user@example.com",
                "full_name": "New User",
                "phone": "+91-7000000002",
                "password": "StrongPass@12345",
                "status": "active",
                "designation": "Content Coordinator",
                "membership_type": "staff",
                "role_codes": ["CONTENT_EDITOR"],
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["user"]["email"], "new-user@example.com")
        self.assertEqual(response.data["roles"], ["CONTENT_EDITOR"])
        self.assertTrue(User.objects.filter(email="new-user@example.com").exists())

    def test_tenant_admin_can_update_membership_roles_and_status(self):
        user = User.objects.create_user(
            email="edit-user@example.com", password="StrongPass@12345", full_name="Edit User"
        )
        membership = TenantUserMembership.objects.create(
            tenant=self.tenant,
            user=user,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )
        response = self._client(self.admin).patch(
            f"/api/v1/users/{membership.id}/",
            {"status": "suspended", "designation": "Suspended User", "role_codes": ["DISCLOSURE_APPROVER"]},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        membership.refresh_from_db()
        self.assertEqual(membership.status, TenantUserMembership.Status.SUSPENDED)
        self.assertEqual(
            set(MembershipRole.objects.filter(membership=membership).values_list("role__code", flat=True)),
            {"DISCLOSURE_APPROVER"},
        )

    def test_user_management_is_tenant_scoped(self):
        other_membership = self.other_admin.memberships.get(tenant=self.other_tenant)
        response = self._client(self.admin).patch(
            f"/api/v1/users/{other_membership.id}/",
            {"status": "suspended"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 404)

    def test_user_without_users_permission_cannot_create_user(self):
        response = self._client(self.viewer).post(
            "/api/v1/users/",
            {"email": "blocked@example.com", "full_name": "Blocked User", "role_codes": []},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 403)

    def test_tenant_admin_can_create_custom_role(self):
        response = self._client(self.admin).post(
            "/api/v1/roles/",
            {
                "code": "content reviewer",
                "name": "Content Reviewer",
                "scope": "tenant",
                "permission_codes": ["disclosures.view", "public_pages.edit"],
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["code"], "CONTENT_REVIEWER")
        role = Role.objects.get(code="CONTENT_REVIEWER", tenant=self.tenant)
        self.assertEqual(
            set(role.role_permissions.values_list("permission__code", flat=True)),
            {"disclosures.view", "public_pages.edit"},
        )

    def test_system_role_cannot_be_edited_or_deleted_by_tenant_admin(self):
        system_role = Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True)
        patch_response = self._client(self.admin).patch(
            f"/api/v1/roles/{system_role.id}/",
            {"name": "Changed", "permission_codes": []},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(patch_response.status_code, 400)
        delete_response = self._client(self.admin).delete(
            f"/api/v1/roles/{system_role.id}/",
            HTTP_HOST=HOST,
        )
        self.assertEqual(delete_response.status_code, 403)

from apps.accounts.models import SubAdminAccessProfile
from apps.public_site.models import ContentStatus, PublicPage
from apps.rbac.models import Permission, RolePermission


class SubAdminAccessWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "master-admin@example.com", "TENANT_ADMIN")
        cls.viewer = create_member(cls.tenant, "viewer2@example.com", "DISCLOSURE_OFFICER")
        cls.page_a = PublicPage.objects.create(
            tenant=cls.tenant,
            slug="iqac",
            title="IQAC",
            page_type_key="iqac",
            status=ContentStatus.DRAFT,
            structured_content={"overview": "IQAC details"},
        )
        cls.page_b = PublicPage.objects.create(
            tenant=cls.tenant,
            slug="admissions",
            title="Admissions",
            page_type_key="admission_page",
            status=ContentStatus.DRAFT,
            structured_content={"overview": "Admission details"},
        )

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_subadmin_catalog_exposes_plain_language_templates(self):
        response = self._client(self.admin).get(
            "/api/v1/users/sub-admin-access/catalog/",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        template_keys = {item["key"] for item in response.data["templates"]}
        area_keys = {item["key"] for item in response.data["areas"]}
        self.assertIn("page_editor", template_keys)
        self.assertIn("homepage_manager", template_keys)
        self.assertIn("pages", area_keys)
        self.assertIn("media", area_keys)

    def test_master_admin_can_create_selected_page_subadmin(self):
        response = self._client(self.admin).post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "iqac-editor@example.com",
                "full_name": "IQAC Editor",
                "password": "StrongPass@12345",
                "designation": "IQAC Website Coordinator",
                "access_template_key": "page_editor",
                "page_scope": "selected_pages",
                "page_ids": [str(self.page_a.id)],
                "area_keys": ["pages", "media"],
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201, response.data)
        profile = SubAdminAccessProfile.objects.get(membership__user__email="iqac-editor@example.com")
        self.assertEqual(profile.page_scope, SubAdminAccessProfile.PageScope.SELECTED)
        self.assertEqual(list(profile.page_assignments.values_list("id", flat=True)), [self.page_a.id])
        self.assertTrue(profile.managed_role_id)
        permission_codes = set(
            Permission.objects.filter(role_permissions__role=profile.managed_role).values_list("code", flat=True)
        )
        self.assertIn("website.pages.edit", permission_codes)
        self.assertIn("documents.upload", permission_codes)
        self.assertNotIn("users.invite", permission_codes)

    def test_selected_page_subadmin_sees_only_assigned_pages(self):
        create_response = self._client(self.admin).post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "selected-editor@example.com",
                "full_name": "Selected Editor",
                "password": "StrongPass@12345",
                "designation": "Page Editor",
                "access_template_key": "page_editor",
                "page_scope": "selected_pages",
                "page_ids": [str(self.page_a.id)],
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(create_response.status_code, 201, create_response.data)
        subadmin = User.objects.get(email="selected-editor@example.com")
        list_response = self._client(subadmin).get("/api/v1/website/pages/", HTTP_HOST=HOST)
        self.assertEqual(list_response.status_code, 200, list_response.data)
        rows = list_response.data.get("results", list_response.data) if isinstance(list_response.data, dict) else list_response.data
        returned_ids = {row["id"] for row in rows}
        self.assertEqual(returned_ids, {str(self.page_a.id)})

        denied_response = self._client(subadmin).patch(
            f"/api/v1/website/pages/{self.page_b.id}/",
            {"summary": "Should not be editable"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(denied_response.status_code, 404)

    def test_user_without_user_permission_cannot_create_subadmin_access(self):
        response = self._client(self.viewer).post(
            "/api/v1/users/sub-admin-access/",
            {"email": "blocked-subadmin@example.com", "full_name": "Blocked"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 403)
