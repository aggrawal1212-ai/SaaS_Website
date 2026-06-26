from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.public_site.models import ContentStatus, PublicPage
from apps.tenants.models import Tenant, TenantDomain
from apps.website_config.models import WebsiteConfig
from tests.helpers import create_member

HOST = "abc.heiplatform.local"
CUSTOM_HOST = "www.abcuniversity.edu.in"


class P8Part2DomainAwarePublicUrlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="info@abc.test",
        )
        cls.page = PublicPage.objects.create(
            tenant=cls.tenant,
            slug="about",
            title="About ABC University",
            summary="About ABC University summary.",
            page_type_key="about_institution",
            status=ContentStatus.PUBLISHED,
        )
        cls.admin = create_member(cls.tenant, "abc-admin@example.com", "TENANT_ADMIN")
        cls.domain = TenantDomain.objects.create(
            tenant=cls.tenant,
            domain=CUSTOM_HOST,
            domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
            is_primary=True,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
            verification_method=TenantDomain.VerificationMethod.DNS_TXT,
            verified_at=timezone.now(),
            ssl_status=TenantDomain.SSLStatus.ACTIVE,
            redirect_mode=TenantDomain.RedirectMode.WWW_TO_APEX,
        )

    def test_verified_custom_host_resolves_to_tenant_for_frontend_rewrite(self):
        client = APIClient()
        response = client.get("/api/v1/public/resolve-host/", {"host": CUSTOM_HOST})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], "abc")
        self.assertEqual(response.data["route_strategy"], "domain_root")
        self.assertEqual(response.data["route_prefix"], "")
        self.assertEqual(response.data["canonical_base_url"], f"https://{CUSTOM_HOST}")

    def test_unverified_custom_host_does_not_resolve(self):
        TenantDomain.objects.create(
            tenant=self.tenant,
            domain="pending.abcuniversity.edu.in",
            domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
            verification_status=TenantDomain.VerificationStatus.PENDING,
            ssl_status=TenantDomain.SSLStatus.PENDING,
        )
        response = APIClient().get("/api/v1/public/resolve-host/", {"host": "pending.abcuniversity.edu.in"})
        self.assertEqual(response.status_code, 404)

    def test_sitemap_and_robots_use_custom_domain_canonical_urls(self):
        client = APIClient()
        robots = client.get("/api/v1/public/abc/robots.txt", HTTP_HOST=HOST)
        self.assertEqual(robots.status_code, 200)
        robots_body = robots.content.decode()
        self.assertIn(f"Sitemap: https://{CUSTOM_HOST}/sitemap.xml", robots_body)
        self.assertNotIn("/abc/sitemap.xml", robots_body)

        sitemap = client.get("/api/v1/public/abc/sitemap.xml", HTTP_HOST=HOST)
        self.assertEqual(sitemap.status_code, 200)
        body = sitemap.content.decode()
        self.assertIn(f"<loc>https://{CUSTOM_HOST}</loc>", body)
        self.assertIn(f"https://{CUSTOM_HOST}/pages/about", body)
        self.assertNotIn("http://localhost:3001/abc", body)

    def test_public_site_config_exposes_domain_aware_public_urls(self):
        response = APIClient().get("/api/v1/public/abc/site-config/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        public_urls = response.data["public_urls"]
        self.assertEqual(public_urls["canonical_base_url"], f"https://{CUSTOM_HOST}")
        self.assertEqual(public_urls["homepage_url"], f"https://{CUSTOM_HOST}")
        self.assertEqual(public_urls["robots_txt_url"], f"https://{CUSTOM_HOST}/robots.txt")
        self.assertTrue(public_urls["is_custom_domain_primary"])

    def test_page_detail_and_search_index_use_domain_aware_urls(self):
        page_detail = APIClient().get("/api/v1/public/abc/pages/about/", HTTP_HOST=HOST)
        self.assertEqual(page_detail.status_code, 200)
        self.assertEqual(page_detail.data["page"]["public_url"], f"https://{CUSTOM_HOST}/pages/about")

        from apps.search.services import index_public_page

        entry = index_public_page(self.page)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.public_url, f"https://{CUSTOM_HOST}/pages/about")

    def test_maintenance_robots_remain_noindex_on_custom_domain(self):
        WebsiteConfig.objects.create(
            tenant=self.tenant,
            site_title="ABC University",
            robots_policy=WebsiteConfig.RobotsPolicy.INDEX_FOLLOW,
            maintenance_mode=True,
            maintenance_message="Scheduled maintenance",
        )
        client = APIClient()
        robots = client.get("/api/v1/public/abc/robots.txt", HTTP_HOST=HOST)
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Disallow: /", robots.content.decode())
        self.assertIn(f"Sitemap: https://{CUSTOM_HOST}/sitemap.xml", robots.content.decode())
        self.assertEqual(robots.headers["X-Robots-Tag"], "noindex, nofollow")
        sitemap = client.get("/api/v1/public/abc/sitemap.xml", HTTP_HOST=HOST)
        self.assertEqual(sitemap.status_code, 503)

    def test_launch_center_reports_domain_aware_public_urls(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.get("/api/v1/website/launch-center/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["public_status"]["public_url"], f"https://{CUSTOM_HOST}")
        self.assertEqual(response.data["public_status"]["canonical_base_url"], f"https://{CUSTOM_HOST}")
        self.assertEqual(response.data["public_status"]["robots_txt_url"], f"https://{CUSTOM_HOST}/robots.txt")
        self.assertEqual(response.data["public_status"]["sitemap_xml_url"], f"https://{CUSTOM_HOST}/sitemap.xml")
