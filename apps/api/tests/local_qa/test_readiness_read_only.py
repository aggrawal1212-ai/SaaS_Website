from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.public_site.models import ContentStatus, PublicPage
from apps.tenants.models import Tenant
from tests.helpers import create_member


HOST = "abc.heiplatform.local"


class PageReadinessReadOnlyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-a@example.com", "TENANT_ADMIN")
        cls.page = PublicPage.objects.create(
            tenant=cls.tenant,
            slug="about",
            title="About ABC",
            summary="About ABC University",
            page_type_key="about_institution",
            content_body="About ABC University",
            structured_content={
                "overview": "ABC overview",
                "vision": "ABC vision",
                "mission": "ABC mission",
            },
            status=ContentStatus.PUBLISHED,
        )

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_legacy_public_page_list_readiness_does_not_seed_catalog_on_read(self):
        with patch("apps.website_config.services.ensure_page_type_catalog") as ensure_catalog:
            response = self._client().get("/api/v1/public-pages/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_catalog.assert_not_called()

    def test_website_page_builder_list_readiness_does_not_seed_catalog_on_read(self):
        with patch("apps.website_config.services.ensure_page_type_catalog") as ensure_catalog:
            response = self._client().get("/api/v1/website/pages/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_catalog.assert_not_called()


class WebsiteBuilderCatalogReadOnlyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        from apps.website_config.services import ensure_page_type_catalog, ensure_system_presets

        ensure_system_presets()
        ensure_page_type_catalog()
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-overview@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_website_overview_does_not_seed_global_catalogs_on_read(self):
        with patch("apps.website_config.views.ensure_system_presets") as ensure_presets, patch(
            "apps.website_config.views.ensure_page_type_catalog"
        ) as ensure_catalog:
            response = self._client().get("/api/v1/website/overview/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_presets.assert_not_called()
        ensure_catalog.assert_not_called()

    def test_preset_list_does_not_seed_presets_on_read(self):
        with patch("apps.website_config.views.ensure_system_presets") as ensure_presets:
            response = self._client().get("/api/v1/website/presets/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_presets.assert_not_called()

    def test_preset_preview_does_not_seed_global_catalogs_on_read(self):
        with patch("apps.website_config.services.ensure_system_presets") as ensure_presets, patch(
            "apps.website_config.services.ensure_page_type_catalog"
        ) as ensure_catalog:
            response = self._client().get("/api/v1/website/presets/university_classic/preview/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_presets.assert_not_called()
        ensure_catalog.assert_not_called()

    def test_page_type_catalog_reads_do_not_seed_catalog(self):
        with patch("apps.website_config.views.ensure_page_type_catalog") as ensure_catalog:
            response = self._client().get("/api/v1/website/page-types/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_catalog.assert_not_called()

    def test_page_template_field_reads_do_not_seed_catalog(self):
        with patch("apps.website_config.views.ensure_page_type_catalog") as ensure_catalog:
            response = self._client().get("/api/v1/website/page-template-fields/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        ensure_catalog.assert_not_called()
