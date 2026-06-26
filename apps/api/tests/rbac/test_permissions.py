from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.rbac.permissions import user_has_permission
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class RbacPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "officer@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver@example.com", "DISCLOSURE_APPROVER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_officer_can_author_but_not_publish_disclosures(self):
        self.assertTrue(user_has_permission(self.officer, self.tenant, "disclosures.create"))
        self.assertTrue(user_has_permission(self.officer, self.tenant, "disclosures.submit"))
        self.assertFalse(user_has_permission(self.officer, self.tenant, "disclosures.publish"))
        self.assertFalse(user_has_permission(self.officer, self.tenant, "disclosures.approve"))

    def test_approver_can_publish_but_not_create_disclosures(self):
        self.assertTrue(user_has_permission(self.approver, self.tenant, "disclosures.publish"))
        self.assertFalse(user_has_permission(self.approver, self.tenant, "disclosures.create"))

    def test_officer_cannot_update_theme(self):
        response = self._client(self.officer).patch(
            "/api/v1/tenant-theme/", {"primary_color": "#112233"}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 403)

    def test_admin_can_update_theme_and_action_is_audited(self):
        response = self._client(self.admin).patch(
            "/api/v1/tenant-theme/", {"primary_color": "#112233"}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["primary_color"], "#112233")
        self.assertTrue(
            AuditLog.objects.filter(tenant=self.tenant, action="tenant.theme_updated").exists()
        )

    def test_officer_cannot_list_users(self):
        response = self._client(self.officer).get("/api/v1/users/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_list_roles(self):
        response = self._client(self.admin).get("/api/v1/roles/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        codes = [row["code"] for row in response.data["results"]]
        self.assertIn("TENANT_ADMIN", codes)

    def test_audit_log_is_append_only(self):
        log = AuditLog.objects.create(tenant=self.tenant, action="test.action")
        log.action = "tampered"
        with self.assertRaises(ValueError):
            log.save()
        with self.assertRaises(ValueError):
            log.delete()
