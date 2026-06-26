from django.test import SimpleTestCase

from apps.website_config.demo_blueprints import DEMO_WEBSITE_BLUEPRINTS, validate_demo_blueprint_catalog
from apps.website_config.sample_completeness import audit_demo_sample_websites, sample_audit_payload


class L8SampleWebsiteCompletenessTests(SimpleTestCase):
    def test_blueprint_catalog_validation_has_no_gaps(self):
        self.assertEqual(validate_demo_blueprint_catalog(), [])

    def test_sample_websites_pass_feature_by_feature_audit(self):
        audits = audit_demo_sample_websites()
        self.assertGreaterEqual(len(audits), 9)
        for audit in audits:
            with self.subTest(blueprint=audit.blueprint_key):
                failed = [check.as_dict() for check in audit.checks if not check.passed]
                self.assertEqual(failed, [])

    def test_sample_audit_payload_is_ready(self):
        payload = sample_audit_payload()
        self.assertEqual(payload["status"], "ready")
        self.assertEqual(payload["ready_blueprints"], payload["total_blueprints"])
        self.assertEqual(payload["critical_failed"], 0)
        self.assertGreaterEqual(payload["total_checks"], 9 * 18)

    def test_each_blueprint_uses_valid_schema_aligned_page_types(self):
        for key, blueprint in DEMO_WEBSITE_BLUEPRINTS.items():
            with self.subTest(blueprint=key):
                page_types = {page.page_type_key for page in blueprint.pages}
                self.assertIn("admission_page", page_types)
                self.assertIn("iqac_page", page_types)
                self.assertIn("download_page", page_types)
                self.assertIn("rti_page", page_types)
                self.assertIn("policy_page", page_types)
                self.assertNotIn("admission_information", page_types)
                self.assertNotIn("academic_programmes", page_types)
                self.assertNotIn("governance_bodies", page_types)
                self.assertNotIn("schools_departments_centres", page_types)
