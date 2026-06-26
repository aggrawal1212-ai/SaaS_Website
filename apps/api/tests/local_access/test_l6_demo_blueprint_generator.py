from django.core.management import call_command
from django.test import TestCase

from apps.documents.models import FileAsset
from apps.public_site.models import ContactDirectoryEntry, GalleryAlbum, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant
from apps.website_config.demo_blueprint_generator import apply_demo_blueprint_to_tenant
from apps.website_config.demo_blueprints import get_demo_blueprint
from apps.website_config.models import FooterColumn, HomepageSection, PublicLinkGroup


class L6DemoBlueprintGeneratorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def setUp(self):
        self.tenant = Tenant.objects.create(
            name="Generator Test University",
            short_name="GTU",
            slug="generator-test-university",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="info@gtu.example.edu",
            primary_phone="+91-755-4100000",
            city="Chhatarpur",
            state="Madhya Pradesh",
            country="India",
        )

    def test_dry_run_does_not_create_public_content(self):
        result = apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=True)

        self.assertTrue(result.dry_run)
        self.assertGreaterEqual(result.created["pages"], 6)
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant).count(), 0)
        self.assertEqual(Notice.objects.filter(tenant=self.tenant).count(), 0)
        self.assertEqual(FileAsset.objects.filter(tenant=self.tenant).count(), 0)

    def test_apply_generates_complete_editable_public_website_content(self):
        blueprint = get_demo_blueprint("state_university_complete_demo")
        result = apply_demo_blueprint_to_tenant(self.tenant, blueprint.key, dry_run=False)

        self.assertFalse(result.dry_run)
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant, status="published").count(), len(blueprint.pages))
        self.assertGreaterEqual(HomepageSection.objects.filter(tenant=self.tenant, is_active=True).count(), len(blueprint.homepage_sections))
        self.assertGreaterEqual(PublicNavigationItem.objects.filter(tenant=self.tenant, is_active=True).count(), len(blueprint.navigation))
        self.assertEqual(Notice.objects.filter(tenant=self.tenant, status="published").count(), len(blueprint.notices))
        self.assertGreaterEqual(FileAsset.objects.filter(tenant=self.tenant, visibility=FileAsset.Visibility.PUBLIC).count(), len(blueprint.documents))
        self.assertEqual(GalleryAlbum.objects.filter(tenant=self.tenant, status="published").count(), len(blueprint.gallery_albums))
        self.assertEqual(ContactDirectoryEntry.objects.filter(tenant=self.tenant).count(), len(blueprint.contact_directory))
        self.assertGreaterEqual(PublicLinkGroup.objects.filter(tenant=self.tenant, is_active=True).count(), len(blueprint.quick_link_groups))
        self.assertGreaterEqual(FooterColumn.objects.filter(tenant=self.tenant, is_active=True).count(), len(blueprint.footer_columns))

        admissions = PublicPage.objects.get(tenant=self.tenant, slug="admissions")
        self.assertEqual(admissions.structured_content["scope"], "informational_only")
        self.assertIn("admissions_information", admissions.structured_content)
        self.assertIn(self.tenant.name, admissions.title)

    def test_second_apply_is_idempotent_without_force(self):
        first = apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)
        second = apply_demo_blueprint_to_tenant(self.tenant, "state_university_complete_demo", dry_run=False)

        self.assertGreater(first.created["pages"], 0)
        self.assertEqual(second.created["pages"], 0)
        self.assertGreater(second.skipped["pages"], 0)
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant, slug="about").count(), 1)
        self.assertEqual(PublicNavigationItem.objects.filter(tenant=self.tenant, label="Home").count(), 1)
