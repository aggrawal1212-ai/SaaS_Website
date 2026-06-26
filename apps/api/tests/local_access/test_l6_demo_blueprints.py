import json

from django.test import SimpleTestCase

from apps.modules.access_profiles import INSTITUTION_FEATURE_PROFILES, institution_feature_profile_payload
from apps.website_config.demo_blueprints import (
    CORE_PUBLIC_ROUTE_KEYS,
    DEMO_WEBSITE_BLUEPRINTS,
    OUT_OF_SCOPE_SAMPLE_TERMS,
    WEBSITE_BUILDER_SAMPLE_SCOPE,
    demo_blueprint_catalog_payload,
    recommended_demo_blueprint_key,
    validate_demo_blueprint_catalog,
)


class L6DemoBlueprintCatalogTests(SimpleTestCase):
    def test_each_institution_profile_references_existing_blueprint(self):
        for institution_type, profile in INSTITUTION_FEATURE_PROFILES.items():
            with self.subTest(institution_type=institution_type):
                self.assertIn(profile.recommended_demo_template, DEMO_WEBSITE_BLUEPRINTS)
                self.assertEqual(recommended_demo_blueprint_key(profile.institution_type), profile.recommended_demo_template)

    def test_blueprints_are_complete_for_public_website_builder_scope(self):
        required_page_slugs = {"about", "administration", "governance", "academics", "departments", "programmes", "admissions", "iqac", "facilities", "downloads", "public-information-rti", "policies", "notices-circulars", "tenders-recruitment", "naac-nirf-aqar"}
        required_nav_labels = {"Home", "Institution", "Academics", "Admissions", "Notices", "Documents", "Gallery", "Disclosures", "Contact", "Search"}
        for key, blueprint in DEMO_WEBSITE_BLUEPRINTS.items():
            with self.subTest(blueprint=key):
                self.assertTrue(set(WEBSITE_BUILDER_SAMPLE_SCOPE).issubset(set(blueprint.editable_scope)))
                self.assertTrue(set(CORE_PUBLIC_ROUTE_KEYS).issubset(set(blueprint.route_keys)))
                self.assertTrue(required_page_slugs.issubset({page.slug for page in blueprint.pages}))
                self.assertTrue(required_nav_labels.issubset({item.label for item in blueprint.navigation}))
                self.assertGreaterEqual(len(blueprint.homepage_sections), 10)
                self.assertGreaterEqual(len(blueprint.notices), 12)
                self.assertGreaterEqual(len(blueprint.documents), 20)
                self.assertGreaterEqual(len(blueprint.gallery_albums), 3)
                self.assertTrue(all(len(album.images) >= 4 for album in blueprint.gallery_albums))
                self.assertGreaterEqual(len(blueprint.contact_directory), 8)
                self.assertGreaterEqual(len(blueprint.disclosures), 8)
                self.assertGreaterEqual(len(blueprint.admissions.important_dates), 3)
                self.assertTrue(blueprint.admissions.admission_link)

    def test_blueprints_remain_website_content_not_erp_workflows(self):
        self.assertEqual(validate_demo_blueprint_catalog(), [])
        serialized = json.dumps([blueprint.as_dict() for blueprint in DEMO_WEBSITE_BLUEPRINTS.values()]).lower()
        for term in OUT_OF_SCOPE_SAMPLE_TERMS:
            with self.subTest(term=term):
                self.assertNotIn(term, serialized)

    def test_catalog_payload_is_deterministic_and_json_serializable(self):
        payload = demo_blueprint_catalog_payload()
        keys = [row["key"] for row in payload]
        self.assertEqual(keys, sorted(keys))
        json.dumps(payload)
        for row in payload:
            self.assertIn("counts", row)
            self.assertGreaterEqual(row["counts"]["pages"], 6)
            self.assertGreaterEqual(row["counts"]["documents"], 10)
            self.assertGreaterEqual(row["counts"]["disclosure_examples"], 8)

    def test_institution_profile_payload_embeds_blueprint_summary(self):
        payload = institution_feature_profile_payload()
        for institution_type, row in payload.items():
            with self.subTest(institution_type=institution_type):
                self.assertIn("recommended_demo_blueprint", row)
                blueprint = row["recommended_demo_blueprint"]
                self.assertEqual(blueprint["key"], row["recommended_demo_template"])
                self.assertIn("counts", blueprint)
                self.assertGreaterEqual(blueprint["counts"]["pages"], 20)
