from django.core.management import call_command
from django.test import TestCase

from apps.public_site.models import PublicPage
from apps.tenants.models import Tenant
from apps.website_config.setup_wizard import apply_setup_wizard, setup_wizard_catalog_payload, setup_wizard_plan


class L6SetupWizardSampleChoiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def setUp(self):
        self.tenant = Tenant.objects.create(
            name="Sample Choice University",
            short_name="SCU",
            slug="sample-choice-university",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ONBOARDING,
            primary_email="info@sample-choice.example.edu",
            primary_phone="+91-755-4200000",
            city="Chhatarpur",
            state="Madhya Pradesh",
            country="India",
        )

    def test_catalog_exposes_sample_and_blank_starter_choices(self):
        payload = setup_wizard_catalog_payload(self.tenant)

        self.assertIn("starter_modes", payload)
        self.assertEqual({row["key"] for row in payload["starter_modes"]}, {"sample", "blank"})
        self.assertIn("demo_blueprints", payload)
        self.assertGreaterEqual(len(payload["demo_blueprints"]), 7)
        self.assertEqual(payload["recommended_demo_blueprint"]["key"], "state_university_complete_demo")
        self.assertGreaterEqual(payload["recommended_demo_blueprint"]["counts"]["pages"], 6)

    def test_sample_preview_is_read_only_and_reports_sample_counts(self):
        plan = setup_wizard_plan(
            self.tenant,
            {
                "starter_mode": "sample",
                "demo_blueprint_key": "state_university_complete_demo",
                "wizard_preset_key": "state_university_complete",
                "design_preset_key": "university_classic",
            },
            dry_run=True,
        )

        self.assertEqual(plan["starter"]["mode"], "sample")
        self.assertEqual(plan["starter"]["demo_blueprint_key"], "state_university_complete_demo")
        self.assertGreaterEqual(plan["planned_records"]["sample_pages"], 6)
        self.assertGreater(plan["planned_records"]["sample_website_records"], 0)
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant).count(), 0)

    def test_apply_sample_generates_editable_public_website(self):
        result = apply_setup_wizard(
            self.tenant,
            {
                "starter_mode": "sample",
                "demo_blueprint_key": "state_university_complete_demo",
                "wizard_preset_key": "state_university_complete",
                "design_preset_key": "university_classic",
                "site_title": "Sample Choice University",
                "enabled_languages": ["en", "hi"],
                "feature_keys": ["about_institution", "admission_information", "ugc_public_self_disclosure"],
                "homepage_section_keys": ["hero", "notice_ticker", "quick_links"],
                "force_update_existing": False,
            },
            dry_run=False,
        )

        self.assertIsNotNone(result.demo_blueprint_result)
        self.assertIsNone(result.feature_result)
        self.assertEqual(result.demo_blueprint_result["blueprint_key"], "state_university_complete_demo")
        self.assertGreaterEqual(result.demo_blueprint_result["created"]["pages"], 6)
        self.assertTrue(PublicPage.objects.filter(tenant=self.tenant, slug="admissions", status="published").exists())
        admissions = PublicPage.objects.get(tenant=self.tenant, slug="admissions")
        self.assertEqual(admissions.structured_content["scope"], "informational_only")
        self.assertEqual(self.tenant.status, Tenant.Status.ACTIVE)

    def test_invalid_sample_blueprint_does_not_write(self):
        result = apply_setup_wizard(
            self.tenant,
            {
                "starter_mode": "sample",
                "demo_blueprint_key": "missing-blueprint",
                "wizard_preset_key": "state_university_complete",
                "design_preset_key": "university_classic",
            },
            dry_run=False,
        )

        self.assertIsNone(result.demo_blueprint_result)
        self.assertIn("invalid", " ".join(result.warnings).lower())
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant).count(), 0)
