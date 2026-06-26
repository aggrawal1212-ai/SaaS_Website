from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.tenants.models import Tenant, TenantDomain
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


@override_settings(PLATFORM_BASE_DOMAIN="heiplatform.local", DOMAIN_CNAME_TARGET="sites.heiplatform.local")
class TenantDomainManagementTests(TestCase):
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
        cls.admin_a = create_member(cls.tenant_a, "domain-admin-a@example.com", "TENANT_ADMIN")
        cls.admin_b = create_member(cls.tenant_b, "domain-admin-b@example.com", "TENANT_ADMIN")
        cls.officer_a = create_member(cls.tenant_a, "domain-officer-a@example.com", "DISCLOSURE_OFFICER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_domain_list_auto_provisions_verified_subdomain_fallback(self):
        response = self._client(self.admin_a).get("/api/v1/tenant-domains/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        rows = response.data["results"] if isinstance(response.data, dict) and "results" in response.data else response.data
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["domain"], "abc.heiplatform.local")
        self.assertEqual(rows[0]["domain_type"], "subdomain")
        self.assertEqual(rows[0]["verification_status"], "verified")
        self.assertTrue(rows[0]["is_primary"])
        self.assertEqual(rows[0]["dns_instructions"]["mode"], "automatic_subdomain")

    def test_tenant_admin_can_request_custom_domain_with_dns_instructions(self):
        response = self._client(self.admin_a).post(
            "/api/v1/tenant-domains/",
            {"domain": "https://www.abcuniversity.edu.in/path", "redirect_mode": "www_to_apex"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["domain"], "www.abcuniversity.edu.in")
        self.assertEqual(response.data["verification_status"], "pending")
        self.assertEqual(response.data["redirect_mode"], "www_to_apex")
        instructions = response.data["dns_instructions"]
        self.assertEqual(instructions["txt_record_host"], "_hei-verify.www.abcuniversity.edu.in")
        self.assertTrue(instructions["txt_record_value"].startswith("hei-site-verification="))
        self.assertEqual(instructions["cname_target"], "sites.heiplatform.local")

    def test_disclosure_officer_cannot_manage_domains(self):
        response = self._client(self.officer_a).post(
            "/api/v1/tenant-domains/",
            {"domain": "officer.example.edu"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)

    def test_custom_domain_verification_uses_observed_txt_values_and_can_be_primary(self):
        create = self._client(self.admin_a).post(
            "/api/v1/tenant-domains/",
            {"domain": "abcuniversity.edu.in"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(create.status_code, 201)
        token = create.data["verification_token"]
        domain_id = create.data["id"]

        verify = self._client(self.admin_a).post(
            f"/api/v1/tenant-domains/{domain_id}/verify/",
            {"observed_txt_values": [token], "observed_cname_target": "sites.heiplatform.local"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(verify.status_code, 200)
        self.assertEqual(verify.data["domain"]["verification_status"], "verified")
        self.assertEqual(verify.data["verification_result"]["txt_ok"], True)

        primary = self._client(self.admin_a).patch(
            f"/api/v1/tenant-domains/{domain_id}/",
            {"make_primary": True},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(primary.status_code, 200)
        self.assertTrue(primary.data["is_primary"])
        self.assertFalse(TenantDomain.objects.get(tenant=self.tenant_a, domain="abc.heiplatform.local").is_primary)

    def test_unverified_custom_domain_cannot_be_primary(self):
        create = self._client(self.admin_a).post(
            "/api/v1/tenant-domains/",
            {"domain": "pending.example.edu"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(create.status_code, 201)

        response = self._client(self.admin_a).patch(
            f"/api/v1/tenant-domains/{create.data['id']}/",
            {"make_primary": True},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("is_primary", response.data)

    def test_custom_domains_are_tenant_scoped(self):
        create = self._client(self.admin_a).post(
            "/api/v1/tenant-domains/",
            {"domain": "scope.abcuniversity.edu.in"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(create.status_code, 201)

        response_b = self._client(self.admin_b).get("/api/v1/tenant-domains/", HTTP_HOST=HOST_B)
        rows_b = response_b.data["results"] if isinstance(response_b.data, dict) and "results" in response_b.data else response_b.data
        self.assertNotIn("scope.abcuniversity.edu.in", {row["domain"] for row in rows_b})
        self.assertEqual({row["domain"] for row in rows_b}, {"xyz.heiplatform.local"})
