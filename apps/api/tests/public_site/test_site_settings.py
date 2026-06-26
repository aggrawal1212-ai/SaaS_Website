from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.public_site.models import PublicNavigationItem
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class PublicSiteSettingsTests(TestCase):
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

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_admin_can_create_public_navigation_item(self):
        response = self._client(self.admin_a).post(
            "/api/v1/public-navigation/",
            {"label": "UGC Disclosures", "url": "/abc/disclosures", "sequence": 2},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["label"], "UGC Disclosures")
        self.assertTrue(PublicNavigationItem.objects.filter(tenant=self.tenant_a).exists())

    def test_officer_cannot_manage_public_navigation(self):
        response = self._client(self.officer_a).post(
            "/api/v1/public-navigation/",
            {"label": "Notices", "url": "/abc/notices"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 403)

    def test_public_site_config_exposes_theme_settings_and_active_navigation_only(self):
        PublicNavigationItem.objects.create(
            tenant=self.tenant_a,
            label="Home",
            url="/abc",
            sequence=1,
            is_active=True,
        )
        PublicNavigationItem.objects.create(
            tenant=self.tenant_a,
            label="Hidden",
            url="/abc/hidden",
            sequence=2,
            is_active=False,
        )

        response = APIClient().get("/api/v1/public/abc/site-config/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], "abc")
        self.assertIn("theme", response.data)
        self.assertIn("settings", response.data)
        labels = [row["label"] for row in response.data["navigation"]]
        self.assertEqual(labels, ["Home"])

    def test_public_site_config_is_tenant_scoped(self):
        PublicNavigationItem.objects.create(
            tenant=self.tenant_a, label="ABC Home", url="/abc", sequence=1
        )
        PublicNavigationItem.objects.create(
            tenant=self.tenant_b, label="XYZ Home", url="/xyz", sequence=1
        )

        response = APIClient().get("/api/v1/public/abc/site-config/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        labels = [row["label"] for row in response.data["navigation"]]
        self.assertEqual(labels, ["ABC Home"])
