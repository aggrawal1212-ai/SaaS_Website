from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.documents.models import DocumentCategory, FileAsset
from apps.public_site.models import ContentStatus, Notice, NoticeCategory, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant, TenantSettings
from apps.website_config.models import FooterColumn, HomepageSection, PublicLinkGroup, PublicQuickLink, ContentTranslation, ContentVersion, ReusableContentBlock, WebsiteConfig
from apps.website_config.academic_features import FEATURE_BY_KEY
from apps.website_config.setup_wizard import WIZARD_PRESETS
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class WebsiteConfigApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant_a = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="contact@abc.local",
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin_a = create_member(cls.tenant_a, "admin-a@example.com", "TENANT_ADMIN")
        cls.admin_b = create_member(cls.tenant_b, "admin-b@example.com", "TENANT_ADMIN")
        cls.officer_a = create_member(cls.tenant_a, "officer-a@example.com", "DISCLOSURE_OFFICER")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_get_config_auto_provisions_tenant_website_config(self):
        response = self._client(self.admin_a).get("/api/v1/website/config/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant_slug"], "abc")
        self.assertEqual(response.data["site_title"], "ABC University")
        self.assertTrue(WebsiteConfig.objects.filter(tenant=self.tenant_a).exists())

    def test_admin_can_update_config_but_officer_cannot(self):
        response = self._client(self.admin_a).patch(
            "/api/v1/website/config/",
            {"tagline": "Configurable University", "enabled_languages": ["en", "hi"], "default_language": "hi"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["default_language"], "hi")

        denied = self._client(self.officer_a).patch(
            "/api/v1/website/config/",
            {"tagline": "Should fail"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(denied.status_code, 403)

    def test_invalid_language_configuration_is_rejected(self):
        response = self._client(self.admin_a).patch(
            "/api/v1/website/config/",
            {"enabled_languages": ["en"], "default_language": "hi"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)

    def test_apply_preset_creates_editable_tenant_owned_builder_records(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/presets/apply/",
            {"preset_key": "university_classic"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["preset_key"], "university_classic")
        self.assertTrue(HomepageSection.objects.for_tenant(self.tenant_a).filter(section_key="hero").exists())
        self.assertTrue(FooterColumn.objects.for_tenant(self.tenant_a).exists())
        self.assertTrue(PublicLinkGroup.objects.for_tenant(self.tenant_a).exists())
        self.assertTrue(PublicQuickLink.objects.for_tenant(self.tenant_a).exists())
        self.assertTrue(PublicNavigationItem.objects.for_tenant(self.tenant_a).filter(label="UGC Disclosures").exists())


    def test_homepage_section_editor_catalog_exposes_no_code_samples(self):
        response = self._client(self.admin_a).get(
            "/api/v1/website/homepage-section-types/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("sections", response.data)
        by_key = {row["key"]: row for row in response.data["sections"]}
        self.assertIn("hero_slider", by_key)
        self.assertIn("quick_links", by_key)
        self.assertEqual(by_key["hero_slider"]["editor_mode"], "slides")
        self.assertIn("sample_content", by_key["quick_links"])
        self.assertGreaterEqual(len(by_key["quick_links"]["fields"]), 2)

    def test_homepage_section_api_is_tenant_scoped(self):
        HomepageSection.objects.create(
            tenant=self.tenant_a,
            section_key="abc-only",
            title="ABC Only",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=1,
        )
        HomepageSection.objects.create(
            tenant=self.tenant_b,
            section_key="xyz-only",
            title="XYZ Only",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=1,
        )

        response = self._client(self.admin_a).get("/api/v1/website/homepage-sections/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        rows = response.data["results"] if isinstance(response.data, dict) and "results" in response.data else response.data
        keys = {row["section_key"] for row in rows}
        self.assertEqual(keys, {"abc-only"})

    def test_health_endpoint_reports_builder_state(self):
        response = self._client(self.admin_a).get("/api/v1/website/health/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        self.assertIn("checks", response.data)
        self.assertIn("missing_homepage_sections", response.data["checks"])

    def test_preset_preview_is_tenant_tokenized_without_creating_records(self):
        response = self._client(self.admin_a).get(
            "/api/v1/website/presets/university_classic/preview/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["key"], "university_classic")
        self.assertGreaterEqual(response.data["record_counts"]["navigation"], 1)
        urls = [item["url"] for item in response.data["navigation"]]
        self.assertIn("/abc", urls[0])
        self.assertEqual(PublicNavigationItem.objects.for_tenant(self.tenant_a).count(), 0)


    def test_admissions_information_page_type_is_informational_only(self):
        response = self._client(self.admin_a).get("/api/v1/website/page-types/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        rows = response.data["results"] if isinstance(response.data, dict) and "results" in response.data else response.data
        admission_type = next(row for row in rows if row["key"] == "admission_page")
        field_map = {field["field_key"]: field for field in admission_type["fields"]}

        self.assertEqual(admission_type["name"], "Admissions information")
        self.assertIn("admission_link", field_map)
        self.assertIn("prospectus", field_map)
        self.assertIn("important_dates", field_map)
        self.assertIn("contact_email", field_map)
        self.assertFalse(field_map["eligibility"]["required"])
        self.assertNotIn("application_form", field_map)
        self.assertNotIn("merit_list", field_map)
        self.assertNotIn("payment_gateway", field_map)

        create_response = self._client(self.admin_a).post(
            "/api/v1/website/pages/",
            {
                "slug": "admissions",
                "title": "Admissions",
                "summary": "Admission link, dates, brochure and contact details.",
                "page_type_key": "admission_page",
                "content_body": "Admissions information only.",
                "structured_content": {
                    "admission_link": "https://admissions.example.ac.in",
                    "important_dates": [{"title": "Application opens", "date": "2026-07-01"}],
                    "links": [{"label": "Admission notices", "url": "/abc/notices?type=admission"}],
                    "contact_email": "admission@abc.local",
                    "contact_phone": "+91-7000000000",
                },
                "status": "published",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(create_response.data["public_url"], "/abc/pages/admissions")
        self.assertTrue(PublicPage.objects.for_tenant(self.tenant_a).filter(slug="admissions", status=ContentStatus.PUBLISHED).exists())

    def test_link_builder_catalog_exposes_no_code_academic_samples(self):
        response = self._client(self.admin_a).get(
            "/api/v1/website/link-builder-catalog/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("menu_areas", response.data)
        self.assertIn("recommended_navigation", response.data)
        self.assertIn("recommended_footer", response.data)
        self.assertIn("recommended_quick_link_groups", response.data)
        nav_labels = {row["label"] for row in response.data["recommended_navigation"]}
        self.assertIn("UGC Disclosures", nav_labels)
        self.assertTrue(any(link["url"].startswith("/abc") for link in response.data["recommended_navigation"]))

    def test_navigation_builder_tree_is_nested_and_tenant_scoped(self):
        parent = PublicNavigationItem.objects.create(
            tenant=self.tenant_a,
            label="Academics",
            url="/abc/search?q=academics",
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            sequence=1,
        )
        PublicNavigationItem.objects.create(
            tenant=self.tenant_a,
            parent=parent,
            label="Departments",
            url="/abc/search?q=department",
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            sequence=1,
        )
        PublicNavigationItem.objects.create(
            tenant=self.tenant_b,
            label="XYZ Only",
            url="/xyz",
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            sequence=1,
        )

        response = self._client(self.admin_a).get(
            "/api/v1/website/navigation/tree/?menu_area=main",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        roots = response.data["main"]
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]["label"], "Academics")
        self.assertEqual(roots[0]["children"][0]["label"], "Departments")
        self.assertNotIn("XYZ Only", {item["label"] for item in roots})

    def test_public_homepage_payload_exposes_builder_navigation_footer_and_links(self):
        apply = self._client(self.admin_a).post(
            "/api/v1/website/presets/apply/",
            {"preset_key": "university_classic"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(apply.status_code, 200)

        response = APIClient().get("/api/v1/public/abc/homepage/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("navigation", response.data)
        self.assertGreaterEqual(len(response.data["navigation"]), 1)
        self.assertGreaterEqual(len(response.data["sections"]), 1)
        self.assertGreaterEqual(len(response.data["footer"]), 1)
        self.assertGreaterEqual(len(response.data["quick_link_groups"]), 1)

    def test_render_preview_and_broken_link_report_are_available(self):
        PublicNavigationItem.objects.create(
            tenant=self.tenant_a,
            label="Broken",
            url="",
            link_type=PublicNavigationItem.LinkType.ANCHOR,
            menu_area=PublicNavigationItem.MenuArea.MAIN,
            sequence=1,
        )

        preview = self._client(self.admin_a).get("/api/v1/website/render-preview/", HTTP_HOST=HOST_A)
        broken_links = self._client(self.admin_a).get("/api/v1/website/broken-links/", HTTP_HOST=HOST_A)

        self.assertEqual(preview.status_code, 200)
        self.assertIn("navigation", preview.data)
        self.assertIn("broken_links", preview.data)
        self.assertEqual(broken_links.status_code, 200)
        self.assertEqual(broken_links.data["status"], "critical")

    def test_homepage_preview_and_readiness_are_available(self):
        apply = self._client(self.admin_a).post(
            "/api/v1/website/presets/apply/",
            {"preset_key": "university_classic"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(apply.status_code, 200)

        preview = self._client(self.admin_a).get("/api/v1/website/homepage-preview/", HTTP_HOST=HOST_A)
        readiness = self._client(self.admin_a).get("/api/v1/website/homepage-readiness/", HTTP_HOST=HOST_A)
        render_preview = self._client(self.admin_a).get("/api/v1/website/render-preview/", HTTP_HOST=HOST_A)

        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.data["tenant"]["slug"], "abc")
        self.assertIn("theme", preview.data)
        self.assertIn("contact", preview.data)
        self.assertIn("readiness", preview.data)
        self.assertGreaterEqual(len(preview.data["sections"]), 1)
        self.assertEqual(readiness.status_code, 200)
        self.assertIn(readiness.data["status"], {"blocked", "warning", "ready"})
        self.assertIn("criteria", readiness.data)
        self.assertIn("homepage_readiness", render_preview.data)
        self.assertIn("homepage_visual_preview", render_preview.data)

    def test_homepage_section_reorder_updates_sequence_and_visibility(self):
        first = HomepageSection.objects.create(
            tenant=self.tenant_a,
            section_key="first",
            title="First",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=1,
        )
        second = HomepageSection.objects.create(
            tenant=self.tenant_a,
            section_key="second",
            title="Second",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=2,
        )

        response = self._client(self.admin_a).post(
            "/api/v1/website/homepage-sections/reorder/",
            {"items": [{"id": str(first.id), "sequence": 20, "is_active": False}, {"id": str(second.id), "sequence": 10}]},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.sequence, 20)
        self.assertFalse(first.is_active)
        self.assertEqual(second.sequence, 10)

    def test_invalid_homepage_section_json_is_rejected_cleanly(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/homepage-sections/",
            {
                "section_key": "unsafe-html",
                "title": "Unsafe HTML",
                "section_type": HomepageSection.SectionType.CUSTOM_HTML_LIMITED,
                "source_type": HomepageSection.SourceType.MANUAL,
                "content": {"html": "<script>alert('x')</script>"},
                "sequence": 1,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("section_config", response.data)

    def test_public_homepage_sections_include_rendered_content_and_validation(self):
        apply = self._client(self.admin_a).post(
            "/api/v1/website/presets/apply/",
            {"preset_key": "university_classic"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(apply.status_code, 200)

        response = APIClient().get("/api/v1/public/abc/homepage/")

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.data["sections"]), 1)
        self.assertIn("rendered_content", response.data["sections"][0])
        self.assertIn("validation", response.data["sections"][0]["rendered_content"])



    def test_structured_page_publish_requires_page_type_fields(self):
        invalid = self._client(self.admin_a).post(
            "/api/v1/website/pages/",
            {
                "slug": "about",
                "title": "About ABC",
                "page_type_key": "about_institution",
                "structured_content": {},
                "status": ContentStatus.PUBLISHED,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(invalid.status_code, 400)
        self.assertIn("page_readiness", invalid.data)

        valid = self._client(self.admin_a).post(
            "/api/v1/website/pages/",
            {
                "slug": "about",
                "title": "About ABC",
                "summary": "Structured about page",
                "page_type_key": "about_institution",
                "structured_content": {"overview": "ABC University overview"},
                "status": ContentStatus.PUBLISHED,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(valid.status_code, 201)
        self.assertTrue(valid.data["page_readiness"]["publish_ready"])
        page = PublicPage.objects.get(tenant=self.tenant_a, slug="about")
        self.assertIsNotNone(page.published_at)

    def test_structured_page_builder_generates_slug_and_rejects_duplicate_slug(self):
        created = self._client(self.admin_a).post(
            "/api/v1/website/pages/",
            {
                "title": "About the Institution",
                "page_type_key": "about_institution",
                "structured_content": {"overview": "About ABC."},
                "status": ContentStatus.DRAFT,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["slug"], "about-the-institution")

        duplicate = self._client(self.admin_a).post(
            "/api/v1/website/pages/",
            {
                "slug": "about-the-institution",
                "title": "Duplicate About",
                "page_type_key": "about_institution",
                "structured_content": {"overview": "Duplicate."},
                "status": ContentStatus.DRAFT,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("slug", duplicate.data)

        tenant_b_same_slug = self._client(self.admin_b).post(
            "/api/v1/website/pages/",
            {
                "slug": "about-the-institution",
                "title": "XYZ About",
                "page_type_key": "about_institution",
                "structured_content": {"overview": "About XYZ."},
                "status": ContentStatus.DRAFT,
            },
            format="json",
            HTTP_HOST=HOST_B,
        )

        self.assertEqual(tenant_b_same_slug.status_code, 201)


    def test_structured_page_api_is_tenant_scoped_and_previewable(self):
        page_a = PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="physics",
            title="Department of Physics",
            summary="Physics department",
            page_type_key="department_page",
            structured_content={"overview": "Department profile"},
            status=ContentStatus.DRAFT,
        )
        PublicPage.objects.create(
            tenant=self.tenant_b,
            slug="physics",
            title="XYZ Physics",
            page_type_key="department_page",
            structured_content={"overview": "XYZ only"},
            status=ContentStatus.DRAFT,
        )

        listing = self._client(self.admin_a).get("/api/v1/website/pages/", HTTP_HOST=HOST_A)
        self.assertEqual(listing.status_code, 200)
        rows = listing.data["results"] if isinstance(listing.data, dict) and "results" in listing.data else listing.data
        self.assertEqual({row["title"] for row in rows}, {"Department of Physics"})

        preview = self._client(self.admin_a).get(f"/api/v1/website/pages/{page_a.id}/preview/", HTTP_HOST=HOST_A)
        self.assertEqual(preview.status_code, 200)
        self.assertTrue(preview.data["validation"]["publish_ready"])
        self.assertEqual(preview.data["rendered_blocks"][0]["field_key"], "overview")

    def test_page_publish_check_and_safe_publish_endpoint(self):
        blocked_page = PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="incomplete-program",
            title="Incomplete Program",
            page_type_key="program_page",
            structured_content={},
            status=ContentStatus.DRAFT,
        )
        blocked_check = self._client(self.admin_a).get(
            f"/api/v1/website/pages/{blocked_page.id}/publish-check/",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(blocked_check.status_code, 200)
        self.assertFalse(blocked_check.data["publish_ready"])
        self.assertGreaterEqual(len(blocked_check.data["blocking_issues"]), 1)

        blocked_publish = self._client(self.admin_a).post(
            f"/api/v1/website/pages/{blocked_page.id}/publish/",
            {"change_summary": "Attempt publish."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(blocked_publish.status_code, 400)
        blocked_page.refresh_from_db()
        self.assertEqual(blocked_page.status, ContentStatus.DRAFT)

        ready_page = PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="ready-about",
            title="Ready About",
            page_type_key="about_institution",
            structured_content={"overview": "Ready overview."},
            status=ContentStatus.DRAFT,
        )
        preview = self._client(self.admin_a).get(
            f"/api/v1/website/pages/{ready_page.id}/preview/",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(preview.status_code, 200)
        self.assertIn("publish_check", preview.data)
        self.assertTrue(preview.data["publish_check"]["publish_ready"])
        self.assertTrue(preview.data["preview_mode"]["is_dashboard_preview"])

        published = self._client(self.admin_a).post(
            f"/api/v1/website/pages/{ready_page.id}/publish/",
            {"change_summary": "Safe publish."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(published.status_code, 200)
        ready_page.refresh_from_db()
        self.assertEqual(ready_page.status, ContentStatus.PUBLISHED)
        self.assertIsNotNone(ready_page.published_at)
        self.assertTrue(ContentVersion.objects.for_tenant(self.tenant_a).filter(object_id=ready_page.id, status="published").exists())

    def test_public_structured_page_detail_reads_published_pages_only(self):
        PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="contact",
            title="Contact ABC",
            page_type_key="contact_page",
            structured_content={"email": "contact@abc.local", "phone": "+91-7000000000"},
            status=ContentStatus.PUBLISHED,
        )
        PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="draft-page",
            title="Draft ABC",
            page_type_key="generic_page",
            content_body="Draft only",
            status=ContentStatus.DRAFT,
        )

        published = APIClient().get("/api/v1/public/abc/pages/contact/")
        draft = APIClient().get("/api/v1/public/abc/pages/draft-page/")

        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.data["page"]["slug"], "contact")
        self.assertEqual(draft.status_code, 404)

    def test_structured_page_validation_endpoint_returns_required_field_status(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/pages/validate/",
            {"page_type_key": "program_page", "structured_content": {}},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["publish_ready"])
        self.assertIn(
            "level",
            {item["field_key"] for item in response.data["missing_required_fields"]},
        )


    def test_website_media_picker_is_tenant_scoped_and_public_safe(self):
        FileAsset.objects.create(
            tenant=self.tenant_a,
            original_filename="abc-banner.png",
            mime_type="image/png",
            visibility=FileAsset.Visibility.PUBLIC,
            storage_path="tenants/abc/public/banner.png",
        )
        FileAsset.objects.create(
            tenant=self.tenant_b,
            original_filename="xyz-banner.png",
            mime_type="image/png",
            visibility=FileAsset.Visibility.PUBLIC,
            storage_path="tenants/xyz/public/banner.png",
        )

        response = self._client(self.admin_a).get(
            "/api/v1/website/media-assets/?visibility=public&media_type=image",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        rows = response.data["results"] if isinstance(response.data, dict) and "results" in response.data else response.data
        self.assertEqual({row["original_filename"] for row in rows}, {"abc-banner.png"})
        self.assertTrue(rows[0]["is_public_safe"])

    def test_published_structured_page_rejects_private_media_reference(self):
        private_asset = FileAsset.objects.create(
            tenant=self.tenant_a,
            original_filename="private-authority.jpg",
            mime_type="image/jpeg",
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            storage_path="tenants/abc/private/private-authority.jpg",
        )

        response = self._client(self.admin_a).post(
            "/api/v1/website/pages/",
            {
                "slug": "vc-message",
                "title": "VC Message",
                "page_type_key": "authority_profile",
                "structured_content": {
                    "designation": "Vice Chancellor",
                    "portrait": {"asset_id": str(private_asset.id)},
                },
                "status": ContentStatus.PUBLISHED,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("page_readiness", response.data)

        validation = self._client(self.admin_a).post(
            "/api/v1/website/pages/validate/",
            {
                "page_type_key": "generic_page",
                "structured_content": {"body": "ok", "attachment": {"asset_id": str(private_asset.id)}},
                "status": ContentStatus.PUBLISHED,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(validation.status_code, 200)
        self.assertFalse(validation.data["publish_ready"])
        self.assertIn("attachment", validation.data["field_errors"])

    def test_reusable_content_blocks_are_tenant_scoped_and_previewable(self):
        asset = FileAsset.objects.create(
            tenant=self.tenant_a,
            original_filename="principal.jpg",
            mime_type="image/jpeg",
            visibility=FileAsset.Visibility.PUBLIC,
            storage_path="tenants/abc/public/principal.jpg",
        )
        response = self._client(self.admin_a).post(
            "/api/v1/website/reusable-blocks/",
            {
                "block_key": "principal-message",
                "title": "Principal Message",
                "block_type": "authority_message",
                "summary": "Reusable authority block",
                "content": {"person_name": "ABC Principal", "message": "Welcome"},
                "status": "ready",
                "linked_assets": [str(asset.id)],
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ReusableContentBlock.objects.for_tenant(self.tenant_a).count(), 1)
        block_id = response.data["id"]
        preview = self._client(self.admin_a).get(f"/api/v1/website/reusable-blocks/{block_id}/preview/", HTTP_HOST=HOST_A)
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.data["block_key"], "principal-message")
        self.assertEqual(preview.data["linked_assets"][0]["filename"], "principal.jpg")

        listing_b = self._client(self.admin_b).get("/api/v1/website/reusable-blocks/", HTTP_HOST=HOST_B)
        rows_b = listing_b.data["results"] if isinstance(listing_b.data, dict) and "results" in listing_b.data else listing_b.data
        self.assertEqual(rows_b, [])

    def test_publish_readiness_reports_blockers_and_next_actions(self):
        PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="about",
            title="About ABC",
            page_type_key="about_institution",
            structured_content={"overview": "ABC overview"},
            status=ContentStatus.PUBLISHED,
        )

        response = self._client(self.admin_a).get("/api/v1/website/publish-readiness/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        self.assertIn(response.data["status"], {"blocked", "warning", "ready"})
        self.assertIn("criteria", response.data)
        self.assertIn("next_actions", response.data)
        self.assertIn("compliance_pages", response.data)
        criterion_keys = {item["key"] for item in response.data["criteria"]}
        self.assertIn("critical_compliance", criterion_keys)
        self.assertIn("broken_links", criterion_keys)
        self.assertGreaterEqual(response.data["summary"]["total"], 1)

    def test_compliance_pages_matrix_uses_contact_fallback_and_published_pages(self):
        PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="about",
            title="About ABC",
            page_type_key="about_institution",
            structured_content={"overview": "ABC overview"},
            status=ContentStatus.PUBLISHED,
        )

        response = self._client(self.admin_a).get("/api/v1/website/compliance-pages/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        items = {item["key"]: item for item in response.data["items"]}
        self.assertTrue(items["about"]["passed"])
        self.assertTrue(items["contact"]["passed"])
        self.assertEqual(items["about"]["page_slug"], "about")
        self.assertIn("disclosure_coverage_percent", response.data["summary"])


    def test_structured_page_review_workflow_submit_approve_and_publish(self):
        page = PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="workflow-about",
            title="Workflow About",
            page_type_key="about_institution",
            structured_content={"overview": "Workflow-ready institutional overview."},
            status=ContentStatus.DRAFT,
        )

        submit = self._client(self.admin_a).post(
            f"/api/v1/website/pages/{page.id}/workflow/",
            {"action": "submit_for_review", "change_summary": "Ready for reviewer."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(submit.status_code, 200)
        self.assertEqual(submit.data["version"]["status"], "under_review")
        self.assertTrue(ContentVersion.objects.for_tenant(self.tenant_a).filter(object_id=page.id, status="under_review").exists())

        queue = self._client(self.admin_a).get("/api/v1/website/review-queue/", HTTP_HOST=HOST_A)
        self.assertEqual(queue.status_code, 200)
        self.assertEqual(queue.data["summary"]["under_review"], 1)
        self.assertEqual(queue.data["items"][0]["page"]["title"], "Workflow About")

        approve = self._client(self.admin_a).post(
            f"/api/v1/website/pages/{page.id}/workflow/",
            {"action": "approve", "change_summary": "Approved."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(approve.status_code, 200)
        self.assertEqual(approve.data["version"]["status"], "approved")

        publish = self._client(self.admin_a).post(
            f"/api/v1/website/pages/{page.id}/workflow/",
            {"action": "publish_approved", "change_summary": "Published approved copy."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(publish.status_code, 200)
        page.refresh_from_db()
        self.assertEqual(page.status, ContentStatus.PUBLISHED)
        self.assertIsNotNone(page.published_at)
        self.assertEqual(publish.data["version"]["status"], "published")

        public = APIClient().get("/api/v1/public/abc/pages/workflow-about/")
        self.assertEqual(public.status_code, 200)

    def test_workflow_submit_rejects_page_that_is_not_publish_ready(self):
        page = PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="bad-program",
            title="Bad Program",
            page_type_key="program_page",
            structured_content={},
            status=ContentStatus.DRAFT,
        )

        response = self._client(self.admin_a).post(
            f"/api/v1/website/pages/{page.id}/workflow/",
            {"action": "submit_for_review"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("page_readiness", response.data)
        self.assertFalse(ContentVersion.objects.for_tenant(self.tenant_a).filter(object_id=page.id).exists())


    def test_localization_summary_and_public_page_translation_overlay(self):
        config = WebsiteConfig.objects.create(
            tenant=self.tenant_a,
            site_title="ABC University",
            default_language="en",
            enabled_languages=["en", "hi"],
            enable_language_switch=True,
        )
        page = PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="translated-about",
            title="About ABC",
            summary="English summary",
            content_body="English body",
            page_type_key="about_institution",
            structured_content={"overview": "English overview"},
            status=ContentStatus.PUBLISHED,
        )
        translation = ContentTranslation.objects.create(
            tenant=self.tenant_a,
            content_type="public_page",
            object_id=page.id,
            language_code="hi",
            translated_title="एबीसी के बारे में",
            translated_summary="हिंदी सारांश",
            translated_body="हिंदी सामग्री",
            translated_json={"structured_content": {"overview": "हिंदी परिचय"}},
            status="published",
            version_number=1,
        )
        config.save()

        summary = self._client(self.admin_a).get("/api/v1/website/localization/summary/", HTTP_HOST=HOST_A)
        self.assertEqual(summary.status_code, 200)
        hindi = [row for row in summary.data["enabled_languages"] if row["code"] == "hi"][0]
        self.assertEqual(hindi["published_page_translations"], 1)
        self.assertEqual(summary.data["summary"]["lowest_coverage_percent"], 100)

        public = APIClient().get("/api/v1/public/abc/pages/translated-about/?lang=hi")
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.data["page"]["title"], translation.translated_title)
        self.assertTrue(public.data["language"]["is_translated"])
        self.assertEqual(public.data["rendered_blocks"][0]["value"], "हिंदी परिचय")

    def test_accessibility_audit_reports_toolbar_and_image_alt_issues(self):
        WebsiteConfig.objects.create(
            tenant=self.tenant_a,
            site_title="ABC University",
            default_language="en",
            enabled_languages=["en", "hi"],
            enable_language_switch=True,
            enable_accessibility_toolbar=False,
        )
        PublicPage.objects.create(
            tenant=self.tenant_a,
            slug="image-page",
            title="Image Page",
            page_type_key="authority_profile",
            structured_content={"designation": "VC", "portrait": {"url": "/media/portrait.jpg"}},
            status=ContentStatus.PUBLISHED,
        )

        response = self._client(self.admin_a).get("/api/v1/website/accessibility/audit/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "blocked")
        keys = {item["key"] for item in response.data["criteria"] if not item["passed"]}
        self.assertIn("accessibility_toolbar", keys)
        self.assertTrue(any(key.startswith("page-image-alt-") for key in keys))

    def test_onboarding_checklist_exposes_guided_builder_stages(self):
        self._client(self.admin_a).post(
            "/api/v1/website/presets/apply/",
            {"preset_key": "university_classic"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        response = self._client(self.admin_a).get("/api/v1/website/onboarding-checklist/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        self.assertIn(response.data["status"], {"blocked", "in_progress", "ready"})
        self.assertGreaterEqual(response.data["summary"]["stages"], 4)
        stage_keys = {stage["key"] for stage in response.data["stages"]}
        self.assertIn("identity", stage_keys)
        self.assertIn("builder", stage_keys)
        self.assertIn("content", stage_keys)
        self.assertIn("compliance", stage_keys)
        self.assertTrue(response.data["dashboard_urls"]["website"].startswith("/dashboard/website"))

    def test_phase1_handoff_summary_consolidates_validation_commands(self):
        response = self._client(self.admin_a).get("/api/v1/website/phase1-handoff/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        self.assertIn(response.data["status"], {"local_mvp_ready", "needs_mvp_cleanup"})
        self.assertIn("backend", response.data["validation_commands"])
        self.assertIn("frontend", response.data["validation_commands"])
        backend_commands = {row["command"] for row in response.data["validation_commands"]["backend"]}
        self.assertIn("python manage.py test tests.website_config", backend_commands)
        self.assertIn("/dashboard/website", response.data["admin_routes"])
        self.assertIn("/abc", response.data["public_routes"])


    def test_notice_category_api_and_public_filter_are_tenant_scoped(self):
        category_a = NoticeCategory.objects.create(
            tenant=self.tenant_a,
            key="exam",
            name="Exam Notices",
            sequence=1,
        )
        NoticeCategory.objects.create(tenant=self.tenant_b, key="exam", name="XYZ Exam Notices", sequence=1)
        Notice.objects.create(
            tenant=self.tenant_a,
            category=category_a,
            title="ABC Exam Timetable",
            body="Exam timetable published.",
            notice_type=Notice.NoticeType.EXAM,
            status=ContentStatus.PUBLISHED,
            is_urgent=True,
        )
        Notice.objects.create(
            tenant=self.tenant_b,
            title="XYZ Private",
            body="Should not leak.",
            notice_type=Notice.NoticeType.EXAM,
            status=ContentStatus.PUBLISHED,
        )

        admin = self._client(self.admin_a).get("/api/v1/notice-categories/", HTTP_HOST=HOST_A)
        public = APIClient().get("/api/v1/public/abc/notices/?category=exam")

        self.assertEqual(admin.status_code, 200)
        rows = admin.data["results"] if isinstance(admin.data, dict) and "results" in admin.data else admin.data
        self.assertEqual({row["key"] for row in rows}, {"exam"})
        self.assertEqual(public.status_code, 200)
        self.assertEqual(len(public.data["results"]), 1)
        self.assertEqual(public.data["results"][0]["category_key"], "exam")
        self.assertTrue(public.data["results"][0]["is_urgent"])
        self.assertNotIn("XYZ", public.data["results"][0]["title"])

    def test_document_category_api_public_library_and_search_index(self):
        category = DocumentCategory.objects.create(
            tenant=self.tenant_a,
            key="syllabus",
            name="Syllabus",
            public_by_default=True,
            sequence=1,
        )
        DocumentCategory.objects.create(tenant=self.tenant_b, key="syllabus", name="XYZ Syllabus")
        asset = FileAsset.objects.create(
            tenant=self.tenant_a,
            category=category,
            original_filename="physics-syllabus.pdf",
            mime_type="application/pdf",
            visibility=FileAsset.Visibility.PUBLIC,
            storage_path="tenants/abc/public/physics-syllabus.pdf",
            metadata={"title": "Physics Syllabus"},
        )
        FileAsset.objects.create(
            tenant=self.tenant_b,
            original_filename="xyz-syllabus.pdf",
            mime_type="application/pdf",
            visibility=FileAsset.Visibility.PUBLIC,
            storage_path="tenants/xyz/public/xyz-syllabus.pdf",
        )

        from apps.search.services import index_public_document

        index_public_document(asset)

        admin = self._client(self.admin_a).get("/api/v1/document-categories/", HTTP_HOST=HOST_A)
        public = APIClient().get("/api/v1/public/abc/documents/?category=syllabus")
        search = APIClient().get("/api/v1/public/abc/search/?q=syllabus")

        self.assertEqual(admin.status_code, 200)
        rows = admin.data["results"] if isinstance(admin.data, dict) and "results" in admin.data else admin.data
        self.assertEqual({row["key"] for row in rows}, {"syllabus"})
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.data["categories"][0]["key"], "syllabus")
        self.assertEqual(len(public.data["results"]), 1)
        self.assertEqual(public.data["results"][0]["category_key"], "syllabus")
        self.assertEqual(search.status_code, 200)
        self.assertTrue(any(row["source_type"] == "document" for row in search.data["results"]))

    def test_academic_feature_catalog_exposes_research_backed_groups(self):
        response = self._client(self.admin_a).get("/api/v1/website/academic-features/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data["summary"]["features"], 50)
        group_keys = {group["key"] for group in response.data["groups"]}
        self.assertIn("institution", group_keys)
        self.assertIn("compliance", group_keys)
        self.assertIn("student_life", group_keys)
        ugc_features = [
            feature
            for group in response.data["groups"]
            for feature in group["features"]
            if "UGC" in feature["required_by"]
        ]
        self.assertGreaterEqual(len(ugc_features), 20)

    def test_generate_academic_features_creates_draft_pages_and_navigation(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/academic-features/generate/",
            {
                "feature_keys": ["about_institution", "ugc_public_self_disclosure", "schools_departments_centres"],
                "publish_pages": False,
                "create_navigation": True,
                "create_homepage_sections": True,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["created"]["pages"], 3)
        self.assertTrue(PublicPage.objects.for_tenant(self.tenant_a).filter(slug="about", status=ContentStatus.DRAFT).exists())
        self.assertTrue(PublicPage.objects.for_tenant(self.tenant_a).filter(slug="ugc-public-self-disclosure", page_type_key="ugc_public_self_disclosure").exists())
        ugc_nav = PublicNavigationItem.objects.for_tenant(self.tenant_a).get(label="UGC Disclosure")
        self.assertIsNotNone(ugc_nav.parent_id)
        self.assertEqual(ugc_nav.parent.label, "Compliance")
        departments_nav = PublicNavigationItem.objects.for_tenant(self.tenant_a).get(label="Departments")
        self.assertIsNotNone(departments_nav.parent_id)
        self.assertEqual(departments_nav.parent.label, "Academics")
        root_labels = set(PublicNavigationItem.objects.for_tenant(self.tenant_a).filter(parent__isnull=True).values_list("label", flat=True))
        self.assertIn("Compliance", root_labels)
        self.assertIn("Academics", root_labels)
        self.assertTrue(HomepageSection.objects.for_tenant(self.tenant_a).filter(section_key="schools_departments_centres").exists())

    def test_generate_academic_features_supports_dry_run_without_creating_records(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/academic-features/generate/",
            {"feature_keys": ["about_institution"], "dry_run": True},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["dry_run"])
        self.assertFalse(PublicPage.objects.for_tenant(self.tenant_a).filter(slug="about").exists())
    def test_setup_wizard_presets_only_reference_known_academic_features(self):
        unknown_by_preset = {
            preset.key: sorted(set(preset.feature_keys) - set(FEATURE_BY_KEY.keys()))
            for preset in WIZARD_PRESETS
            if set(preset.feature_keys) - set(FEATURE_BY_KEY.keys())
        }

        self.assertEqual(unknown_by_preset, {})

    def test_setup_wizard_default_catalog_selection_applies_without_400(self):
        catalog = self._client(self.admin_a).get("/api/v1/website/setup-wizard/", HTTP_HOST=HOST_A)
        self.assertEqual(catalog.status_code, 200)
        preset = catalog.data["wizard_presets"][0]

        response = self._client(self.admin_a).post(
            "/api/v1/website/setup-wizard/apply/",
            {
                "wizard_preset_key": preset["key"],
                "design_preset_key": preset["design_preset_key"],
                "site_title": "ABC University Website",
                "tagline": "Local first website",
                "default_language": preset["default_language"],
                "enabled_languages": preset["languages"],
                "feature_keys": preset["feature_keys"],
                "homepage_section_keys": preset["homepage_section_keys"],
                "publish_pages": False,
                "create_navigation": True,
                "create_homepage_sections": True,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["wizard_preset_key"], preset["key"])
        self.assertTrue(response.data["feature_result"])

    def test_setup_wizard_catalog_and_preview_expose_guided_flow(self):
        catalog = self._client(self.admin_a).get("/api/v1/website/setup-wizard/", HTTP_HOST=HOST_A)
        self.assertEqual(catalog.status_code, 200)
        self.assertIn("wizard_presets", catalog.data)
        self.assertGreaterEqual(len(catalog.data["wizard_presets"]), 3)
        self.assertIn("academic_feature_catalog", catalog.data)

        preset = catalog.data["wizard_presets"][0]
        preview = self._client(self.admin_a).post(
            "/api/v1/website/setup-wizard/preview/",
            {
                "wizard_preset_key": preset["key"],
                "site_title": "ABC University Website",
                "feature_keys": ["about_institution", "ugc_public_self_disclosure"],
                "homepage_section_keys": ["hero", "notice_ticker"],
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(preview.status_code, 200)
        self.assertTrue(preview.data["dry_run"])
        self.assertEqual(preview.data["selected"]["feature_count"], 2)
        self.assertEqual(PublicPage.objects.for_tenant(self.tenant_a).count(), 0)


    def test_setup_wizard_catalog_is_read_only_for_missing_tenant_defaults(self):
        WebsiteConfig.objects.filter(tenant=self.tenant_b).delete()
        TenantSettings.objects.filter(tenant=self.tenant_b).delete()
        before_counts = {
            "config": WebsiteConfig.objects.filter(tenant=self.tenant_b).count(),
            "settings": TenantSettings.objects.filter(tenant=self.tenant_b).count(),
            "sections": HomepageSection.objects.for_tenant(self.tenant_b).count(),
            "navigation": PublicNavigationItem.objects.for_tenant(self.tenant_b).count(),
        }

        response = self._client(self.admin_b).get("/api/v1/website/setup-wizard/", HTTP_HOST=HOST_B)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["current_config"]["site_title"], "XYZ College")
        self.assertFalse(response.data["setup_state"]["applied"])
        self.assertEqual(
            before_counts,
            {
                "config": WebsiteConfig.objects.filter(tenant=self.tenant_b).count(),
                "settings": TenantSettings.objects.filter(tenant=self.tenant_b).count(),
                "sections": HomepageSection.objects.for_tenant(self.tenant_b).count(),
                "navigation": PublicNavigationItem.objects.for_tenant(self.tenant_b).count(),
            },
        )

    def test_setup_wizard_apply_saves_selected_design_even_without_preset_generation(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/setup-wizard/apply/",
            {
                "wizard_preset_key": "affiliated_college_essential",
                "design_preset_key": "minimal_college",
                "site_title": "ABC Local Website",
                "tagline": "Local website builder smoke",
                "default_language": "en",
                "enabled_languages": ["en", "hi"],
                "feature_keys": ["about_institution"],
                "homepage_section_keys": ["hero"],
                "apply_design_preset": False,
                "publish_pages": False,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        config = WebsiteConfig.objects.get(tenant=self.tenant_a)
        self.assertEqual(config.default_template_key, "minimal_college")
        self.assertEqual(config.site_title, "ABC Local Website")
        self.assertEqual(response.data["public_preview_url"], "/abc")

    def test_setup_wizard_apply_makes_public_preview_payload_available(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/setup-wizard/apply/",
            {
                "wizard_preset_key": "affiliated_college_essential",
                "site_title": "ABC College Portal",
                "tagline": "Configurable public website",
                "feature_keys": ["about_institution", "admission_information", "ugc_public_self_disclosure"],
                "homepage_section_keys": ["hero", "notice_ticker", "quick_links"],
                "publish_pages": False,
                "create_navigation": True,
                "create_homepage_sections": True,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 200)

        public_config = APIClient().get("/api/v1/public/abc/site-config/")
        public_home = APIClient().get("/api/v1/public/abc/homepage/")

        self.assertEqual(public_config.status_code, 200)
        self.assertEqual(public_config.data["website"]["site_title"], "ABC College Portal")
        self.assertEqual(public_home.status_code, 200)
        self.assertEqual(public_home.data["website"]["site_title"], "ABC College Portal")
        self.assertGreaterEqual(len(public_home.data["sections"]), 1)

    def test_setup_wizard_apply_creates_website_skeleton_without_publishing_by_default(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/setup-wizard/apply/",
            {
                "wizard_preset_key": "affiliated_college_essential",
                "site_title": "ABC College Portal",
                "tagline": "Configurable public website",
                "default_language": "en",
                "enabled_languages": ["en", "hi"],
                "feature_keys": ["about_institution", "admission_information", "ugc_public_self_disclosure"],
                "homepage_section_keys": ["hero", "notice_ticker", "quick_links"],
                "publish_pages": False,
                "create_navigation": True,
                "create_homepage_sections": True,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["updated"]["website_config"], 1)
        self.assertTrue(response.data["feature_result"])
        self.assertTrue(PublicPage.objects.for_tenant(self.tenant_a).filter(slug="about", status=ContentStatus.DRAFT).exists())
        self.assertTrue(PublicPage.objects.for_tenant(self.tenant_a).filter(slug="admissions", status=ContentStatus.DRAFT).exists())
        self.assertTrue(PublicNavigationItem.objects.for_tenant(self.tenant_a).filter(label="Admissions").exists())
        self.assertTrue(HomepageSection.objects.for_tenant(self.tenant_a).filter(section_key="hero").exists())


    def test_branding_designer_exposes_no_code_catalog_and_current_theme(self):
        response = self._client(self.admin_a).get(
            "/api/v1/website/branding-designer/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("catalog", response.data)
        self.assertIn("branding", response.data)
        self.assertIn("readiness", response.data)
        self.assertIn("color_palettes", response.data["catalog"])
        self.assertIn("header_variants", response.data["catalog"])
        self.assertEqual(response.data["branding"]["tenant"]["slug"], "abc")
        self.assertIn("primary_color", response.data["branding"]["theme"])

    def test_branding_designer_preview_validates_accessible_colors(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/branding-designer/preview/",
            {"primary_color": "#ffffff", "secondary_color": "#ffffff", "accent_color": "#ffffff"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "abc")
        criteria = {row["key"]: row for row in response.data["readiness"]["criteria"]}
        self.assertFalse(criteria["primary_contrast"]["passed"])
        self.assertIn("homepage_preview", response.data)

    def test_branding_designer_patch_updates_tenant_theme_and_config(self):
        response = self._client(self.admin_a).patch(
            "/api/v1/website/branding-designer/",
            {
                "name": "ABC State University",
                "short_name": "ABCSU",
                "site_title": "ABC State University",
                "tagline": "Knowledge and public service",
                "primary_color": "#7f1d1d",
                "secondary_color": "#1f2937",
                "accent_color": "#d97706",
                "font_family": "Noto Sans, system-ui, sans-serif",
                "header_variant": "mega_menu",
                "footer_variant": "disclosure_heavy",
                "homepage_layout_key": "formal",
                "design_tokens": {"button_radius": "pill", "card_radius": "large", "header_density": "spacious", "background_tone": "warm", "show_topbar": True},
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.tenant_a.refresh_from_db()
        self.assertEqual(self.tenant_a.name, "ABC State University")
        self.assertEqual(self.tenant_a.short_name, "ABCSU")
        theme = self.tenant_a.theme
        config = self.tenant_a.website_config
        self.assertEqual(theme.primary_color, "#7f1d1d")
        self.assertEqual(theme.homepage_layout_key, "formal")
        self.assertEqual(theme.custom_css["design_tokens"]["button_radius"], "pill")
        self.assertEqual(config.header_variant, "mega_menu")
        self.assertEqual(config.footer_variant, "disclosure_heavy")

    def test_launch_center_rolls_up_readiness_and_launch_actions(self):
        response = self._client(self.admin_a).get("/api/v1/website/launch-center/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], "abc")
        self.assertIn(response.data["status"], {"blocked", "ready_to_open", "review_required", "launched"})
        self.assertIn("stages", response.data)
        self.assertIn("launch_actions", response.data)
        stage_keys = {stage["key"] for stage in response.data["stages"]}
        self.assertIn("branding", stage_keys)
        self.assertIn("homepage", stage_keys)
        self.assertIn("launch", stage_keys)
        self.assertIn("can_open_public_site", response.data["launch_actions"])

    def test_launch_action_refuses_open_site_with_critical_blockers(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/launch-center/action/",
            {"action": "open_public_site"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("action", response.data)

    def test_launch_action_can_toggle_maintenance_and_indexing(self):
        maintenance = self._client(self.admin_a).post(
            "/api/v1/website/launch-center/action/",
            {"action": "put_under_maintenance", "maintenance_message": "Local review in progress."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(maintenance.status_code, 200)
        self.assertTrue(maintenance.data["public_status"]["maintenance_mode"])
        self.assertEqual(maintenance.data["public_status"]["maintenance_message"], "Local review in progress.")

        noindex = self._client(self.admin_a).post(
            "/api/v1/website/launch-center/action/",
            {"action": "disable_indexing"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(noindex.status_code, 200)
        self.assertEqual(noindex.data["public_status"]["robots_policy"], "noindex_nofollow")
