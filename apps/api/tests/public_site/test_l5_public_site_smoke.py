from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.public_site.models import ContentStatus, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant


class L5PublicSiteSmokeTests(TestCase):
    """Source-grounded local public-site smoke checks for the demo tenant."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo_local", verbosity=0)
        cls.tenant = Tenant.objects.get(slug="demo")

    def test_demo_seed_contains_informational_admissions_page_without_requiring_admission_erp(self):
        page = PublicPage.objects.get(tenant=self.tenant, slug="admissions")

        self.assertEqual(page.status, ContentStatus.PUBLISHED)
        self.assertEqual(page.page_type_key, "admission_page")
        self.assertEqual(page.layout.get("scope"), "information_only")
        self.assertIn("admission_link", page.structured_content)
        self.assertIn("important_dates", page.structured_content)
        self.assertNotIn("application_form", page.structured_content)
        self.assertNotIn("payment", page.structured_content)
        self.assertTrue(
            Notice.objects.filter(
                tenant=self.tenant,
                notice_type=Notice.NoticeType.ADMISSION,
                status=ContentStatus.PUBLISHED,
            ).exists()
        )

    def test_demo_public_api_routes_return_success(self):
        client = APIClient()
        paths = [
            "/api/v1/public/demo/site-config/",
            "/api/v1/public/demo/homepage/",
            "/api/v1/public/demo/pages/",
            "/api/v1/public/demo/pages/about/",
            "/api/v1/public/demo/pages/admissions/",
            "/api/v1/public/demo/notices/",
            "/api/v1/public/demo/notices/?notice_type=admission",
            "/api/v1/public/demo/documents/",
            "/api/v1/public/demo/gallery/",
            "/api/v1/public/demo/contact/",
            "/api/v1/public/demo/disclosures/",
            "/api/v1/public/demo/search/?q=Demo",
            "/api/v1/public/demo/robots.txt",
            "/api/v1/public/demo/sitemap.xml",
        ]

        for path in paths:
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200, getattr(response, "data", response.content))

    def test_demo_public_navigation_and_sitemap_use_real_contact_and_admissions_routes(self):
        contact = PublicNavigationItem.objects.get(tenant=self.tenant, label="Contact", url="/demo/contact")
        admissions = PublicNavigationItem.objects.get(tenant=self.tenant, label="Admissions", url="/demo/admissions")

        self.assertEqual(contact.link_type, PublicNavigationItem.LinkType.INTERNAL)
        self.assertEqual(admissions.link_type, PublicNavigationItem.LinkType.INTERNAL)
        self.assertFalse(PublicNavigationItem.objects.filter(tenant=self.tenant, label="Contact", url="#contact").exists())

        sitemap = APIClient().get("/api/v1/public/demo/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        body = sitemap.content.decode("utf-8")
        self.assertIn("/demo/contact", body)
        self.assertIn("/demo/admissions", body)
        self.assertIn("/demo/pages/admissions", body)
