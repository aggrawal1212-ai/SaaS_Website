from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.modules.models import Module, TenantModule
from apps.modules.services import ensure_tenant_modules
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class TenantModuleAdminApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")

    def setUp(self):
        ensure_tenant_modules(self.tenant)

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_list_does_not_auto_provision_modules_on_read(self):
        TenantModule.objects.filter(tenant=self.tenant).delete()
        response = self._client().get("/api/v1/tenant-modules/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        if isinstance(response.data, dict) and "count" in response.data:
            self.assertEqual(response.data["count"], 0)
        else:
            self.assertEqual(len(response.data), 0)
        self.assertEqual(TenantModule.objects.filter(tenant=self.tenant).count(), 0)

    def test_summary_reports_core_and_optional_counts(self):
        response = self._client().get("/api/v1/tenant-modules/summary/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertGreater(response.data["core_total"], 0)
        self.assertGreater(response.data["optional_total"], 0)
        self.assertIn("UGC_DISCLOSURE", response.data["core_codes"])
        self.assertIn("ADMISSIONS", response.data["disabled_optional_codes"])

    def test_optional_module_can_be_enabled_with_settings_and_audited(self):
        response = self._client().patch(
            "/api/v1/tenant-modules/ADMISSIONS/",
            {"is_enabled": True, "settings": {"mode": "local-test", "max_open_sessions": 1}},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_enabled"])
        self.assertEqual(response.data["settings"]["mode"], "local-test")
        tm = TenantModule.objects.get(tenant=self.tenant, module__code="ADMISSIONS")
        self.assertTrue(tm.is_enabled)
        self.assertEqual(tm.settings["max_open_sessions"], 1)
        self.assertEqual(self.tenant.audit_logs.filter(action="module.updated").count(), 1)

    def test_core_module_cannot_be_disabled_but_settings_can_be_saved(self):
        client = self._client()
        response = client.patch(
            "/api/v1/tenant-modules/UGC_DISCLOSURE/",
            {"is_enabled": False},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 400)

        response = client.patch(
            "/api/v1/tenant-modules/UGC_DISCLOSURE/",
            {"settings": {"review_window_days": 30}},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_enabled"])
        self.assertEqual(response.data["settings"]["review_window_days"], 30)

    def test_payload_requires_state_or_settings(self):
        response = self._client().patch(
            "/api/v1/tenant-modules/ADMISSIONS/", {}, format="json", HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 400)
