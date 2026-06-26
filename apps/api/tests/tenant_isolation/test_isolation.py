"""Milestone test (project plan section 23): Tenant A and Tenant B can exist
in the same database, log in separately, and cannot see each other's data."""
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class TenantIsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant_a = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College", slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE, status=Tenant.Status.ACTIVE,
        )
        cls.admin_a = create_member(cls.tenant_a, "admin-a@example.com", "TENANT_ADMIN")
        cls.admin_b = create_member(cls.tenant_b, "admin-b@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_subdomain_resolves_correct_tenant(self):
        response = self._client(self.admin_a).get("/api/v1/tenants/current/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["slug"], "abc")

    def test_user_list_is_scoped_to_current_tenant(self):
        response = self._client(self.admin_a).get("/api/v1/users/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)
        emails = [row["user"]["email"] for row in response.data["results"]]
        self.assertIn("admin-a@example.com", emails)
        self.assertNotIn("admin-b@example.com", emails)

    def test_tenant_a_admin_cannot_list_tenant_b_users(self):
        response = self._client(self.admin_a).get("/api/v1/users/", HTTP_HOST=HOST_B)
        self.assertEqual(response.status_code, 403)

    def test_tenant_a_admin_cannot_read_tenant_b_settings(self):
        response = self._client(self.admin_a).get("/api/v1/tenant-settings/", HTTP_HOST=HOST_B)
        self.assertEqual(response.status_code, 403)

    def test_tenant_a_admin_cannot_update_tenant_b_theme(self):
        response = self._client(self.admin_a).patch(
            "/api/v1/tenant-theme/", {"primary_color": "#000000"}, HTTP_HOST=HOST_B
        )
        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_request_is_rejected(self):
        response = APIClient().get("/api/v1/users/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 401)

    def test_tenant_list_requires_platform_staff(self):
        response = self._client(self.admin_a).get("/api/v1/tenants/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 403)
