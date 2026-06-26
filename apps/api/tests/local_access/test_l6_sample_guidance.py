from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.public_site.models import PublicPage
from apps.tenants.models import Tenant
from apps.website_config.demo_blueprint_generator import apply_demo_blueprint_to_tenant
from apps.website_config.models import WebsiteConfig
from apps.website_config.sample_guidance import SAMPLE_UNEDITED, sample_website_acceptance, sample_website_guidance
from apps.website_config.setup_wizard import setup_wizard_catalog_payload


class L6SampleGuidanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def setUp(self):
        self.tenant = Tenant.objects.create(
            name="Guidance Test University",
            short_name="GTU",
            slug="guidance-test-university",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="info@guidance.example.edu",
            primary_phone="+91-755-4300000",
            city="Chhatarpur",
            state="Madhya Pradesh",
            country="India",
        )

    def test_guidance_is_empty_for_non_sample_tenant(self):
        payload = sample_website_guidance(self.tenant)

        self.assertFalse(payload["is_sample_site"])
        self.assertFalse(payload["launch_blocking"])
        self.assertEqual(payload["open_sample_marker_count"], 0)

    def test_sample_apply_marks_content_and_catalog_guidance_is_read_only(self):
        apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)

        config = WebsiteConfig.objects.get(tenant=self.tenant)
        self.assertEqual(config.sample_content_metadata["source"], "l6_demo_blueprint")
        self.assertEqual(config.sample_content_metadata["blueprint_key"], "state_university_complete_demo")

        about = PublicPage.objects.get(tenant=self.tenant, slug="about")
        self.assertEqual(about.structured_content["sample_content_status"], SAMPLE_UNEDITED)
        self.assertEqual(about.structured_content["sample_blueprint_key"], "state_university_complete_demo")

        guidance = sample_website_guidance(self.tenant)
        self.assertTrue(guidance["is_sample_site"])
        self.assertTrue(guidance["launch_blocking"])
        self.assertGreater(guidance["tracked_counts"]["unedited_sample_pages"], 0)
        self.assertGreater(guidance["open_sample_marker_count"], 0)

        catalog = setup_wizard_catalog_payload(self.tenant)
        self.assertTrue(catalog["sample_content_guidance"]["is_sample_site"])
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant).count(), guidance["tracked_counts"]["sample_pages"])

    def test_acceptance_command_can_fail_on_open_sample_markers(self):
        apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)

        acceptance = sample_website_acceptance(self.tenant)
        self.assertEqual(acceptance["status"], "sample_review_required")
        with self.assertRaises(CommandError):
            call_command(
                "check_sample_website_acceptance",
                "--tenant",
                self.tenant.slug,
                "--fail-on-open-sample",
                verbosity=0,
            )
    def test_mark_sample_page_reviewed_clears_page_marker(self):
        from apps.website_config.sample_guidance import SAMPLE_REVIEWED, mark_public_page_sample_reviewed

        apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)
        about = PublicPage.objects.get(tenant=self.tenant, slug="about")
        self.assertEqual(about.structured_content["sample_content_status"], SAMPLE_UNEDITED)

        changed = mark_public_page_sample_reviewed(about, reason="Reviewed in test")

        self.assertTrue(changed)
        about.refresh_from_db()
        self.assertEqual(about.structured_content["sample_content_status"], SAMPLE_REVIEWED)
        self.assertIn("sample_reviewed_at", about.structured_content)

    def test_group_review_marks_all_open_markers_and_updates_acceptance(self):
        from apps.website_config.sample_guidance import SAMPLE_REVIEWED, mark_sample_content_group_reviewed
        from apps.website_config.models import HomepageSection
        from apps.documents.models import FileAsset

        apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)
        before = sample_website_acceptance(self.tenant)
        self.assertFalse(before["passed"])

        result = mark_sample_content_group_reviewed(self.tenant, group_key="all", reason="Reviewed during local acceptance")

        self.assertTrue(result["acceptance"]["passed"])
        self.assertGreater(result["updated"]["pages"], 0)
        self.assertGreater(result["updated"]["homepage_sections"], 0)
        self.assertEqual(
            PublicPage.objects.filter(tenant=self.tenant, structured_content__sample_content_status=SAMPLE_UNEDITED).count(),
            0,
        )
        self.assertEqual(
            HomepageSection.objects.for_tenant(self.tenant).filter(content__sample_content_status=SAMPLE_UNEDITED).count(),
            0,
        )
        self.assertEqual(
            FileAsset.objects.filter(tenant=self.tenant, metadata__sample_content_status=SAMPLE_UNEDITED).count(),
            0,
        )
        config = WebsiteConfig.objects.get(tenant=self.tenant)
        self.assertEqual(config.sample_content_metadata["status"], SAMPLE_REVIEWED)

    def test_mark_sample_content_reviewed_command_is_dry_run_unless_apply(self):
        from apps.website_config.models import HomepageSection

        apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)
        open_before = HomepageSection.objects.for_tenant(self.tenant).filter(content__sample_content_status=SAMPLE_UNEDITED).count()
        self.assertGreater(open_before, 0)

        call_command("mark_sample_content_reviewed", "--tenant", self.tenant.slug, "--group", "homepage_sections", verbosity=0)
        self.assertEqual(
            HomepageSection.objects.for_tenant(self.tenant).filter(content__sample_content_status=SAMPLE_UNEDITED).count(),
            open_before,
        )

        call_command("mark_sample_content_reviewed", "--tenant", self.tenant.slug, "--group", "homepage_sections", "--apply", verbosity=0)
        self.assertEqual(
            HomepageSection.objects.for_tenant(self.tenant).filter(content__sample_content_status=SAMPLE_UNEDITED).count(),
            0,
        )

