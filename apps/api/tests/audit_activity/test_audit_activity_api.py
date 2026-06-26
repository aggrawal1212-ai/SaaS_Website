from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.rbac.models import Role
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_ABC = "abc.heiplatform.local"
HOST_XYZ = "xyz.heiplatform.local"


class TenantAuditActivityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant_a = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin_a = create_member(cls.tenant_a, "admin-a@example.com", "TENANT_ADMIN")
        cls.officer_a = create_member(cls.tenant_a, "officer-a@example.com", "DISCLOSURE_OFFICER")
        cls.admin_b = create_member(cls.tenant_b, "admin-b@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_tenant_admin_sees_only_current_tenant_audit_logs(self):
        AuditLog.objects.create(tenant=self.tenant_a, actor_user=self.admin_a, action="tenant.theme_updated")
        AuditLog.objects.create(tenant=self.tenant_b, actor_user=self.admin_b, action="document.uploaded")

        response = self._client(self.admin_a).get("/api/v1/audit-logs/", HTTP_HOST=HOST_ABC)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["action"], "tenant.theme_updated")
        self.assertEqual(response.data["results"][0]["tenant_summary"]["slug"], "abc")

    def test_disclosure_officer_without_audit_permission_cannot_view_logs(self):
        response = self._client(self.officer_a).get("/api/v1/audit-logs/", HTTP_HOST=HOST_ABC)
        self.assertEqual(response.status_code, 403)

    def test_audit_filters_and_summary_are_tenant_scoped(self):
        AuditLog.objects.create(tenant=self.tenant_a, actor_user=self.admin_a, action="document.uploaded", object_type="FileAsset")
        AuditLog.objects.create(tenant=self.tenant_a, actor_user=self.admin_a, action="document.updated", object_type="FileAsset")
        AuditLog.objects.create(tenant=self.tenant_b, actor_user=self.admin_b, action="document.uploaded", object_type="FileAsset")

        list_response = self._client(self.admin_a).get(
            "/api/v1/audit-logs/", {"q": "uploaded"}, HTTP_HOST=HOST_ABC
        )
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.data["count"], 1)
        self.assertEqual(list_response.data["results"][0]["action"], "document.uploaded")

        summary_response = self._client(self.admin_a).get(
            "/api/v1/audit-logs/summary/", HTTP_HOST=HOST_ABC
        )
        self.assertEqual(summary_response.status_code, 200)
        self.assertEqual(summary_response.data["total_logs"], 2)
        action_counts = {row["label"]: row["count"] for row in summary_response.data["action_counts"]}
        self.assertEqual(action_counts["document.uploaded"], 1)
        self.assertEqual(action_counts["document.updated"], 1)

    def test_user_membership_mutations_are_audited(self):
        response = self._client(self.admin_a).post(
            "/api/v1/users/",
            {
                "email": "new-user@example.com",
                "full_name": "New User",
                "password": "StrongPass123!",
                "status": "active",
                "membership_type": "staff",
                "role_codes": ["CONTENT_EDITOR"],
            },
            format="json",
            HTTP_HOST=HOST_ABC,
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            AuditLog.objects.filter(
                tenant=self.tenant_a,
                actor_user=self.admin_a,
                action="user.membership_created",
                object_id=response.data["id"],
            ).exists()
        )

    def test_custom_role_mutations_are_audited(self):
        response = self._client(self.admin_a).post(
            "/api/v1/roles/",
            {
                "code": "LOCAL_AUDITOR",
                "name": "Local Auditor",
                "scope": "tenant",
                "permission_codes": ["audit.view_tenant"],
            },
            format="json",
            HTTP_HOST=HOST_ABC,
        )
        self.assertEqual(response.status_code, 201)
        role_id = response.data["id"]
        self.assertTrue(
            AuditLog.objects.filter(
                tenant=self.tenant_a,
                actor_user=self.admin_a,
                action="role.created",
                object_id=role_id,
            ).exists()
        )
        role = Role.objects.get(id=role_id)
        self.assertEqual(role.tenant, self.tenant_a)

    def test_audit_catalog_and_metadata_are_exposed(self):
        AuditLog.objects.create(
            tenant=self.tenant_a,
            actor_user=self.admin_a,
            action="website.page.published",
            object_type="PublicPage",
            after_data={"title": "About ABC University"},
        )

        catalog_response = self._client(self.admin_a).get("/api/v1/audit-logs/catalog/", HTTP_HOST=HOST_ABC)
        self.assertEqual(catalog_response.status_code, 200)
        self.assertIn("categories", catalog_response.data)
        self.assertIn("risk_levels", catalog_response.data)

        list_response = self._client(self.admin_a).get("/api/v1/audit-logs/", {"category": "website"}, HTTP_HOST=HOST_ABC)
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.data["count"], 1)
        row = list_response.data["results"][0]
        self.assertEqual(row["category"], "website")
        self.assertEqual(row["risk_level"], "critical")
        self.assertEqual(row["object_label"], "About ABC University")
        self.assertTrue(row["action_label"])

        summary_response = self._client(self.admin_a).get("/api/v1/audit-logs/summary/", HTTP_HOST=HOST_ABC)
        self.assertEqual(summary_response.status_code, 200)
        self.assertEqual(summary_response.data["website_builder_count"], 1)
        self.assertEqual(summary_response.data["critical_last_30_days"], 1)
        risk_counts = {row["label"]: row["count"] for row in summary_response.data["risk_counts"]}
        self.assertEqual(risk_counts["critical"], 1)

    def test_website_builder_homepage_and_branding_mutations_are_audited(self):
        create_response = self._client(self.admin_a).post(
            "/api/v1/website/homepage-sections/",
            {
                "section_key": "audit-test-hero",
                "title": "Audit Hero",
                "section_type": "hero_slider",
                "source_type": "manual",
                "content": {"slides": [{"title": "Welcome"}]},
                "sequence": 5,
                "is_active": True,
            },
            format="json",
            HTTP_HOST=HOST_ABC,
        )
        self.assertEqual(create_response.status_code, 201)
        section_id = create_response.data["id"]
        self.assertTrue(
            AuditLog.objects.filter(
                tenant=self.tenant_a,
                actor_user=self.admin_a,
                action="website.homepage_section.created",
                object_id=section_id,
            ).exists()
        )

        update_response = self._client(self.admin_a).patch(
            f"/api/v1/website/homepage-sections/{section_id}/",
            {"title": "Updated Audit Hero"},
            format="json",
            HTTP_HOST=HOST_ABC,
        )
        self.assertEqual(update_response.status_code, 200)
        updated_log = AuditLog.objects.filter(action="website.homepage_section.updated", object_id=section_id).latest("created_at")
        self.assertEqual(updated_log.before_data["title"], "Audit Hero")
        self.assertEqual(updated_log.after_data["title"], "Updated Audit Hero")

        branding_response = self._client(self.admin_a).patch(
            "/api/v1/website/branding-designer/",
            {"tagline": "Auditable public website"},
            format="json",
            HTTP_HOST=HOST_ABC,
        )
        self.assertEqual(branding_response.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(
                tenant=self.tenant_a,
                actor_user=self.admin_a,
                action="website.branding_updated",
            ).exists()
        )
