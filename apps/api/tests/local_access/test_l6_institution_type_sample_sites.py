from django.core.management import call_command
from django.test import TestCase

from apps.public_site.models import GalleryAlbum, Notice, PublicPage
from apps.tenants.models import Tenant
from apps.website_config.models import HomepageSection, WebsiteConfig
from apps.website_config.sample_sites import prepare_institution_type_sample_sites, sample_site_slugs


class L6InstitutionTypeSampleSitesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def test_dry_run_lists_all_institution_type_sample_sites_without_creating_tenants(self):
        results = prepare_institution_type_sample_sites(apply=False)

        self.assertEqual(len(results), 9)
        self.assertEqual([item.slug for item in results], sample_site_slugs())
        self.assertFalse(Tenant.objects.filter(slug__startswith="sample-").exists())
        self.assertTrue(all(item.dry_run for item in results))
        self.assertTrue(all(item.blueprint_result and item.blueprint_result["dry_run"] for item in results))

    def test_apply_creates_one_complete_public_sample_site_per_institution_type(self):
        results = prepare_institution_type_sample_sites(apply=True)

        self.assertEqual(len(results), 9)
        for item in results:
            tenant = Tenant.objects.get(slug=item.slug)
            self.assertEqual(tenant.institution_type, item.institution_type)
            self.assertEqual(tenant.status, Tenant.Status.ACTIVE)
            self.assertTrue(PublicPage.objects.filter(tenant=tenant, status="published", slug="about").exists())
            self.assertTrue(PublicPage.objects.filter(tenant=tenant, status="published", slug="admissions").exists())
            self.assertGreaterEqual(HomepageSection.objects.filter(tenant=tenant, is_active=True).count(), 11)
            self.assertGreaterEqual(Notice.objects.filter(tenant=tenant, status="published").count(), 8)
            self.assertGreaterEqual(GalleryAlbum.objects.filter(tenant=tenant, status="published").count(), 3)
            config = WebsiteConfig.objects.get(tenant=tenant)
            self.assertEqual(config.sample_content_metadata["source"], "l6_demo_blueprint")
            self.assertEqual(config.sample_content_metadata["blueprint_key"], item.blueprint_key)

    def test_command_is_dry_run_unless_apply_is_supplied(self):
        call_command("prepare_institution_type_sample_sites", "--skip-seed-platform", verbosity=0)
        self.assertFalse(Tenant.objects.filter(slug__startswith="sample-").exists())

        call_command("prepare_institution_type_sample_sites", "--skip-seed-platform", "--only", "government_college", "--apply", verbosity=0)
        self.assertTrue(Tenant.objects.filter(slug="sample-government-college", institution_type=Tenant.InstitutionType.GOVERNMENT_COLLEGE).exists())
        self.assertFalse(Tenant.objects.filter(slug="sample-state-university").exists())
