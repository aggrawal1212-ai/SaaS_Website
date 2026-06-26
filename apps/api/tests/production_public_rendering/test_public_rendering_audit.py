from io import StringIO
import json

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.documents.models import DocumentCategory, FileAsset
from apps.public_site.models import ContentStatus, GalleryAlbum, GalleryImage, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant, TenantSettings, TenantTheme
from apps.website_config.models import FooterColumn, FooterLink, PublicLinkGroup, PublicQuickLink, WebsiteConfig
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class PublicRenderingRouteContractTests(TestCase):
    def assertPublicCacheHeaders(self, response, *, max_age=None):
        cache_control = response.headers.get("Cache-Control", "")
        self.assertIn("public", cache_control)
        self.assertIn("stale-while-revalidate", cache_control)
        if max_age is not None:
            self.assertIn(f"max-age={max_age}", cache_control)
        self.assertIn("ETag", response.headers)
        self.assertIn("Accept", response.headers.get("Vary", ""))

    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="info@abc.test",
            primary_phone="1234567890",
            city="Chhatarpur",
            state="Madhya Pradesh",
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.page = PublicPage.objects.create(
            tenant=cls.tenant,
            slug="about",
            title="About ABC University",
            page_type_key="about_institution",
            status=ContentStatus.PUBLISHED,
            structured_content={"overview": "ABC University public profile."},
        )
        PublicPage.objects.create(
            tenant=cls.other_tenant,
            slug="about",
            title="About XYZ College",
            page_type_key="about_institution",
            status=ContentStatus.PUBLISHED,
            structured_content={"overview": "XYZ College public profile."},
        )
        Notice.objects.create(
            tenant=cls.tenant,
            title="Counselling notice",
            body="Public counselling information.",
            status=ContentStatus.PUBLISHED,
        )
        album = GalleryAlbum.objects.create(
            tenant=cls.tenant,
            title="Campus",
            slug="campus",
            status=ContentStatus.PUBLISHED,
        )
        category = DocumentCategory.objects.create(
            tenant=cls.tenant,
            key="downloads",
            name="Downloads",
            audience=DocumentCategory.Audience.PUBLIC,
            public_by_default=True,
        )
        cls.public_asset = FileAsset.objects.create(
            tenant=cls.tenant,
            category=category,
            original_filename="prospectus.pdf",
            mime_type="application/pdf",
            size_bytes=128,
            storage_path="tenant/abc/prospectus.pdf",
            visibility=FileAsset.Visibility.PUBLIC,
        )
        cls.gallery_asset = FileAsset.objects.create(
            tenant=cls.tenant,
            category=category,
            original_filename="campus.jpg",
            mime_type="image/jpeg",
            size_bytes=256,
            storage_path="tenant/abc/campus.jpg",
            visibility=FileAsset.Visibility.PUBLIC,
        )
        GalleryImage.objects.create(
            tenant=cls.tenant,
            album=album,
            file_asset=cls.gallery_asset,
            caption="",
            sequence=1,
        )
        cls.album = album
        cls.tenant_admin = create_member(cls.tenant, "tenant-admin@example.com", "TENANT_ADMIN")

    def test_public_core_routes_return_stable_empty_or_published_payloads(self):
        client = APIClient()
        expectations = [
            ("/api/v1/public/abc/site-config/", ["tenant", "settings", "theme", "website", "navigation"]),
            ("/api/v1/public/abc/homepage/", ["tenant", "website", "navigation", "sections", "quick_link_groups", "footer"]),
            ("/api/v1/public/abc/pages/", ["tenant", "results"]),
            ("/api/v1/public/abc/pages/about/", ["tenant", "page", "schema", "validation", "rendered_blocks"]),
            ("/api/v1/public/abc/notices/", ["tenant", "categories", "results"]),
            ("/api/v1/public/abc/gallery/", ["tenant", "results"]),
            ("/api/v1/public/abc/contact/", ["tenant", "institution", "directory"]),
            ("/api/v1/public/abc/documents/", ["tenant", "categories", "results"]),
            ("/api/v1/public/abc/disclosures/", ["tenant", "summary", "sections", "results"]),
            ("/api/v1/public/abc/search/?q=Counselling", ["tenant", "query", "source_type", "source_types", "pagination", "results"]),
        ]
        for path, keys in expectations:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 200)
                self.assertPublicCacheHeaders(response)
                for key in keys:
                    self.assertIn(key, response.data)

        page_list = client.get("/api/v1/public/abc/pages/", HTTP_HOST=HOST)
        self.assertEqual([row["slug"] for row in page_list.data["results"]], ["about"])
        page_detail = client.get("/api/v1/public/abc/pages/about/", HTTP_HOST=HOST)
        self.assertEqual(page_detail.data["page"]["page_type_key"], "about_institution")
        self.assertEqual(page_detail.data["schema"]["key"], "about_institution")
        document_payload = client.get("/api/v1/public/abc/documents/", HTTP_HOST=HOST)
        self.assertIn("prospectus.pdf", [row["original_filename"] for row in document_payload.data["results"]])



    def test_final_public_visitor_smoke_covers_major_routes_without_login(self):
        client = APIClient()
        routes = [
            ("/api/v1/public/abc/site-config/", "json"),
            ("/api/v1/public/abc/homepage/", "json"),
            ("/api/v1/public/abc/pages/", "json"),
            ("/api/v1/public/abc/pages/about/", "json"),
            ("/api/v1/public/abc/notices/", "json"),
            ("/api/v1/public/abc/documents/", "json"),
            ("/api/v1/public/abc/disclosures/", "json"),
            ("/api/v1/public/abc/gallery/", "json"),
            ("/api/v1/public/abc/search/?q=Counselling", "json"),
            ("/api/v1/public/abc/robots.txt", "text"),
            ("/api/v1/public/abc/sitemap.xml", "xml"),
        ]

        for path, response_type in routes:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("Set-Cookie", response.headers)
                if response_type == "json":
                    self.assertIn("tenant", response.data)
                    tenant_payload = response.data["tenant"]
                    tenant_slug = tenant_payload.get("slug") if isinstance(tenant_payload, dict) else tenant_payload
                    self.assertEqual(tenant_slug, "abc")
                    self.assertPublicCacheHeaders(response)
                elif response_type == "text":
                    self.assertIn("User-agent: *", response.content.decode())
                else:
                    self.assertIn("<urlset", response.content.decode())

        page_list = client.get("/api/v1/public/abc/pages/", HTTP_HOST=HOST)
        self.assertEqual([row["title"] for row in page_list.data["results"]], ["About ABC University"])
        search = client.get("/api/v1/public/abc/search/?q=XYZ", HTTP_HOST=HOST)
        self.assertNotIn("About XYZ College", [row["title"] for row in search.data["results"]])

    def test_public_cache_headers_use_conservative_route_specific_ttl(self):
        client = APIClient()
        site_config = client.get("/api/v1/public/abc/site-config/", HTTP_HOST=HOST)
        search = client.get("/api/v1/public/abc/search/?q=Counselling", HTTP_HOST=HOST)

        self.assertEqual(site_config.status_code, 200)
        self.assertEqual(search.status_code, 200)
        self.assertPublicCacheHeaders(site_config, max_age=300)
        self.assertPublicCacheHeaders(search, max_age=30)

    def test_public_gallery_payload_includes_alt_text_fallback_status(self):
        client = APIClient()
        response = client.get("/api/v1/public/abc/gallery/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        image = response.data["results"][0]["images"][0]
        self.assertEqual(image["alt_text"], "Campus")
        self.assertTrue(image["alt_text_missing"])

    def test_public_seo_files_are_tenant_scoped_and_include_published_routes(self):
        client = APIClient()
        robots = client.get("/api/v1/public/abc/robots.txt", HTTP_HOST=HOST)
        self.assertEqual(robots.status_code, 200)
        self.assertEqual(robots.headers["Content-Type"].split(";")[0], "text/plain")
        self.assertIn("User-agent: *", robots.content.decode())
        self.assertIn("Allow: /", robots.content.decode())
        self.assertIn("/abc/sitemap.xml", robots.content.decode())
        self.assertEqual(robots.headers["X-Robots-Tag"], "index, follow")

        sitemap = client.get("/api/v1/public/abc/sitemap.xml", HTTP_HOST=HOST)
        self.assertEqual(sitemap.status_code, 200)
        self.assertEqual(sitemap.headers["Content-Type"].split(";")[0], "application/xml")
        body = sitemap.content.decode()
        self.assertIn("<urlset", body)
        self.assertIn("http://localhost:3000/abc</loc>", body)
        self.assertIn("http://localhost:3000/abc/pages/about", body)
        self.assertIn("http://localhost:3000/abc/notices", body)
        self.assertIn("http://localhost:3000/abc/documents", body)
        self.assertIn("http://localhost:3000/abc/disclosures", body)
        self.assertIn("http://localhost:3000/abc/gallery", body)
        self.assertIn("http://localhost:3000/abc/search", body)
        self.assertNotIn("XYZ College", body)
        self.assertNotIn("/xyz/", body)

    def test_robots_policy_and_maintenance_state_are_safe(self):
        client = APIClient()
        WebsiteConfig.objects.create(
            tenant=self.tenant,
            site_title="ABC University",
            robots_policy=WebsiteConfig.RobotsPolicy.NOINDEX_NOFOLLOW,
        )
        robots = client.get("/api/v1/public/abc/robots.txt", HTTP_HOST=HOST)
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Disallow: /", robots.content.decode())
        self.assertEqual(robots.headers["X-Robots-Tag"], "noindex, nofollow")

        WebsiteConfig.objects.filter(tenant=self.tenant).update(
            robots_policy=WebsiteConfig.RobotsPolicy.INDEX_FOLLOW,
            maintenance_mode=True,
            maintenance_message="Scheduled maintenance",
        )
        robots = client.get("/api/v1/public/abc/robots.txt", HTTP_HOST=HOST)
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Disallow: /", robots.content.decode())
        self.assertEqual(robots.headers["X-Robots-Tag"], "noindex, nofollow")
        sitemap = client.get("/api/v1/public/abc/sitemap.xml", HTTP_HOST=HOST)
        self.assertEqual(sitemap.status_code, 503)

    def test_public_seo_files_respect_disabled_site(self):
        TenantSettings.objects.create(tenant=self.tenant, public_site_enabled=False)
        client = APIClient()
        for path in ["/api/v1/public/abc/robots.txt", "/api/v1/public/abc/sitemap.xml"]:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 404)

    def test_launch_center_includes_seo_readiness_files(self):
        client = APIClient()
        client.force_authenticate(self.tenant_admin)
        response = client.get("/api/v1/website/launch-center/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        stages = {stage["key"]: stage for stage in response.data["stages"]}
        self.assertIn("seo", stages)
        seo_keys = {item["key"] for item in stages["seo"]["items"]}
        self.assertTrue({"seo-homepage-metadata", "seo-robots-file", "seo-sitemap-file", "seo-core-routes-discoverable"}.issubset(seo_keys))
        self.assertEqual(response.data["public_status"]["robots_txt_url"], "/abc/robots.txt")
        self.assertEqual(response.data["public_status"]["sitemap_xml_url"], "/abc/sitemap.xml")
        self.assertIn("seo", response.data["source_reports"])

    def test_broken_link_report_groups_malformed_and_unpublished_public_links(self):
        draft_page = PublicPage.objects.create(
            tenant=self.tenant,
            slug="draft-policy",
            title="Draft policy",
            page_type_key="policy_page",
            status=ContentStatus.DRAFT,
        )
        PublicNavigationItem.objects.create(
            tenant=self.tenant,
            label="Draft policy",
            link_type=PublicNavigationItem.LinkType.INTERNAL_PAGE,
            page=draft_page,
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            sequence=10,
        )
        group = PublicLinkGroup.objects.create(tenant=self.tenant, name="Student zone", area=PublicLinkGroup.Area.HOMEPAGE)
        PublicQuickLink.objects.create(
            tenant=self.tenant,
            group=group,
            label="Missing page",
            url="/abc/pages/does-not-exist",
            sequence=1,
        )

        client = APIClient()
        client.force_authenticate(self.tenant_admin)
        response = client.get("/api/v1/website/broken-links/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "critical")
        self.assertIn("issues_by_source", response.data)
        self.assertIn("route_checks", response.data)
        codes = {issue["code"] for issue in response.data["issues"]}
        self.assertIn("unpublished_public_page", codes)
        self.assertIn("missing_public_page", codes)
        sources = {group["source"] for group in response.data["issues_by_source"]}
        self.assertTrue({"navigation", "quick_link"}.issubset(sources))
        for issue in response.data["issues"]:
            self.assertIn("suggested_fix_path", issue)

    def test_broken_link_report_rejects_cross_tenant_public_routes(self):
        group = PublicLinkGroup.objects.create(tenant=self.tenant, name="Cross tenant", area=PublicLinkGroup.Area.HOMEPAGE)
        PublicQuickLink.objects.create(
            tenant=self.tenant,
            group=group,
            label="Wrong institution",
            url="/xyz/pages/about",
            sequence=1,
        )

        client = APIClient()
        client.force_authenticate(self.tenant_admin)
        response = client.get("/api/v1/website/broken-links/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        codes = {issue["code"] for issue in response.data["issues"]}
        self.assertIn("cross_tenant_public_link", codes)
        self.assertEqual(response.data["status"], "critical")

    def test_broken_link_report_rejects_private_document_references(self):
        private_asset = FileAsset.objects.create(
            tenant=self.tenant,
            original_filename="internal.pdf",
            mime_type="application/pdf",
            size_bytes=64,
            storage_path="tenant/abc/internal.pdf",
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
        )
        column = FooterColumn.objects.create(tenant=self.tenant, title="Downloads", sequence=1)
        FooterLink.objects.create(
            tenant=self.tenant,
            column=column,
            label="Internal document",
            link_type=FooterLink.LinkType.DOCUMENT,
            document=private_asset,
            sequence=1,
        )

        client = APIClient()
        client.force_authenticate(self.tenant_admin)
        response = client.get("/api/v1/website/broken-links/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        private_issues = [issue for issue in response.data["issues"] if issue["code"] == "private_document_link"]
        self.assertEqual(len(private_issues), 1)
        self.assertEqual(private_issues[0]["source_area"], "footer")
        self.assertEqual(private_issues[0]["severity"], "critical")

    def test_launch_center_link_stage_uses_grouped_broken_link_report(self):
        group = PublicLinkGroup.objects.create(tenant=self.tenant, name="Bad links", area=PublicLinkGroup.Area.HOMEPAGE)
        PublicQuickLink.objects.create(tenant=self.tenant, group=group, label="Bad external", url="www.example.com", sequence=1)

        client = APIClient()
        client.force_authenticate(self.tenant_admin)
        response = client.get("/api/v1/website/launch-center/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        self.assertIn("broken_links", response.data["source_reports"])
        broken_links = response.data["source_reports"]["broken_links"]
        self.assertGreaterEqual(broken_links["warning_count"], 1)
        direct = client.get("/api/v1/website/broken-links/", HTTP_HOST=HOST)
        self.assertIn("quick_link", {group["source"] for group in direct.data["issues_by_source"]})

    def test_public_get_routes_do_not_create_default_settings_theme_or_website_config(self):
        TenantSettings.objects.filter(tenant=self.tenant).delete()
        TenantTheme.objects.filter(tenant=self.tenant).delete()
        WebsiteConfig.objects.filter(tenant=self.tenant).delete()

        client = APIClient()
        for path in [
            "/api/v1/public/abc/site-config/",
            "/api/v1/public/abc/homepage/",
            "/api/v1/public/abc/pages/",
            "/api/v1/public/abc/pages/about/",
            "/api/v1/public/abc/robots.txt",
            "/api/v1/public/abc/sitemap.xml",
        ]:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 200)

        self.assertFalse(TenantSettings.objects.filter(tenant=self.tenant).exists())
        self.assertFalse(TenantTheme.objects.filter(tenant=self.tenant).exists())
        self.assertFalse(WebsiteConfig.objects.filter(tenant=self.tenant).exists())

    def test_public_documents_and_search_respect_disabled_site_and_maintenance(self):
        settings = TenantSettings.objects.create(tenant=self.tenant, public_site_enabled=False)
        client = APIClient()
        for path in ["/api/v1/public/abc/documents/", "/api/v1/public/abc/search/?q=Counselling"]:
            with self.subTest(path=path, state="disabled"):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 404)

        settings.public_site_enabled = True
        settings.save(update_fields=["public_site_enabled", "updated_at"])
        WebsiteConfig.objects.create(
            tenant=self.tenant,
            site_title="ABC University",
            maintenance_mode=True,
            maintenance_message="Scheduled maintenance",
        )
        for path in ["/api/v1/public/abc/documents/", "/api/v1/public/abc/search/?q=Counselling"]:
            with self.subTest(path=path, state="maintenance"):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 503)

    def test_public_route_payloads_are_tenant_scoped(self):
        client = APIClient()
        response = client.get("/api/v1/public/abc/pages/", HTTP_HOST=HOST)
        titles = [row["title"] for row in response.data["results"]]
        self.assertEqual(titles, ["About ABC University"])
        self.assertNotIn("About XYZ College", titles)


class PublicRenderingInventoryCommandTests(TestCase):
    def test_command_outputs_route_and_renderer_gap_inventory(self):
        stdout = StringIO()
        call_command("audit_public_rendering", "--format", "json", stdout=stdout)
        inventory = json.loads(stdout.getvalue())

        self.assertEqual(inventory["phase"], "P5")
        self.assertGreaterEqual(inventory["summary"]["page_type_count"], 30)
        self.assertGreaterEqual(inventory["summary"]["public_route_count"], 8)
        self.assertEqual(inventory["summary"]["missing_frontend_route_count"], 0)
        self.assertGreaterEqual(inventory["summary"]["accessibility_check_count"], 7)
        self.assertEqual(inventory["summary"]["accessibility_failure_count"], 0)
        self.assertFalse(inventory["accessibility_failures"])
        self.assertGreaterEqual(inventory["summary"]["performance_check_count"], 4)
        self.assertEqual(inventory["summary"]["performance_failure_count"], 0)
        self.assertFalse(inventory["performance_failures"])
        self.assertGreaterEqual(inventory["summary"]["responsive_layout_check_count"], 7)
        self.assertEqual(inventory["summary"]["responsive_layout_failure_count"], 0)
        self.assertFalse(inventory["responsive_layout_failures"])
        self.assertGreaterEqual(inventory["summary"]["image_optimization_check_count"], 4)
        self.assertEqual(inventory["summary"]["image_optimization_failure_count"], 0)
        self.assertFalse(inventory["image_optimization_failures"])
        accessibility_keys = {row["key"] for row in inventory["accessibility_checks"] if row["passes"]}
        self.assertTrue({"homepage", "structured_page", "notices", "documents", "disclosures", "gallery", "search"}.issubset(accessibility_keys))
        performance_keys = {row["key"] for row in inventory["performance_checks"] if row["passes"]}
        self.assertTrue({"backend_public_cache_headers", "frontend_public_revalidation", "frontend_public_metadata", "frontend_public_seo_files"}.issubset(performance_keys))
        responsive_keys = {row["key"] for row in inventory["responsive_layout_checks"] if row["passes"]}
        self.assertTrue({"homepage", "structured_page", "notices", "documents", "disclosures", "gallery", "search"}.issubset(responsive_keys))
        image_keys = {row["key"] for row in inventory["image_optimization_checks"] if row["passes"]}
        self.assertTrue({
            "shared_public_image_component",
            "homepage_priority_images",
            "gallery_lazy_images",
            "structured_page_media_images",
        }.issubset(image_keys))
        renderer_keys = {row["key"] for row in inventory["page_types"] if row["has_specialized_renderer"]}
        self.assertTrue({"department_page", "faculty_profile", "staff_directory", "authority_profile"}.issubset(renderer_keys))
        self.assertTrue({
            "ugc_public_self_disclosure",
            "disclosure_page",
            "iqac_page",
            "naac_page",
            "nirf_page",
            "aishe_page",
            "rti_page",
            "grievance_page",
            "committee_page",
        }.issubset(renderer_keys))
        self.assertTrue({
            "about_institution",
            "program_page",
            "academic_calendar_page",
            "syllabus_page",
            "examination_page",
            "admission_page",
            "student_service_page",
            "library_page",
            "central_facility_page",
            "research_page",
        }.issubset(renderer_keys))
        self.assertTrue({
            "contact_page",
            "download_page",
            "notice_board_page",
            "event_page",
            "faq_page",
            "gallery_page",
            "organogram_page",
            "policy_page",
            "ordinance_page",
            "timetable_page",
        }.issubset(renderer_keys))
        self.assertTrue({
            "alumni_page",
            "mou_collaboration_page",
            "recruitment_page",
            "scholarship_page",
            "tender_page",
        }.issubset(renderer_keys))
        gap_keys = {row["key"] for row in inventory["renderer_gaps"]}
        self.assertNotIn("about_institution", gap_keys)
        self.assertNotIn("program_page", gap_keys)
        self.assertNotIn("academic_calendar_page", gap_keys)
        self.assertNotIn("admission_page", gap_keys)
        self.assertNotIn("library_page", gap_keys)
        self.assertNotIn("contact_page", gap_keys)
        self.assertNotIn("download_page", gap_keys)
        self.assertNotIn("notice_board_page", gap_keys)
        self.assertNotIn("event_page", gap_keys)
        self.assertNotIn("faq_page", gap_keys)
        self.assertNotIn("gallery_page", gap_keys)
        self.assertNotIn("organogram_page", gap_keys)
        self.assertNotIn("policy_page", gap_keys)
        self.assertNotIn("ordinance_page", gap_keys)
        self.assertNotIn("timetable_page", gap_keys)
        self.assertNotIn("ugc_public_self_disclosure", gap_keys)
        self.assertNotIn("committee_page", gap_keys)
        self.assertNotIn("tender_page", gap_keys)
        self.assertNotIn("scholarship_page", gap_keys)
        self.assertNotIn("recruitment_page", gap_keys)
        self.assertNotIn("mou_collaboration_page", gap_keys)
        self.assertNotIn("alumni_page", gap_keys)

    def test_command_fail_on_missing_route_passes_for_current_tree(self):
        call_command("audit_public_rendering", "--fail-on-missing-route", stdout=StringIO())
