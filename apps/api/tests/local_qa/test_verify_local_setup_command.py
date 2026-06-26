from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.modules.models import Module
from apps.website_config.models import PageTypeCatalog, WebsiteTemplatePreset


class VerifyLocalSetupCommandTests(TestCase):
    def test_verify_local_setup_is_read_only_without_seed_flag(self):
        self.assertEqual(Module.objects.count(), 0)
        with self.assertRaises(CommandError):
            call_command("verify_local_setup", stdout=StringIO())
        self.assertEqual(Module.objects.count(), 0)
        self.assertEqual(WebsiteTemplatePreset.objects.count(), 0)
        self.assertEqual(PageTypeCatalog.objects.count(), 0)

    def test_seed_platform_populates_required_website_catalogs(self):
        call_command("seed_platform", stdout=StringIO())
        self.assertGreater(WebsiteTemplatePreset.objects.filter(is_active=True).count(), 0)
        self.assertGreater(PageTypeCatalog.objects.filter(is_active=True).count(), 0)
        output = StringIO()
        call_command("verify_local_setup", stdout=output)
        self.assertIn("Local setup verification passed", output.getvalue())

    def test_verify_local_setup_can_explicitly_seed_platform(self):
        output = StringIO()
        call_command("verify_local_setup", "--seed-platform", stdout=output)
        self.assertIn("Running explicit platform seed", output.getvalue())
        self.assertGreater(Module.objects.count(), 0)
        self.assertIn("Local setup verification passed", output.getvalue())

    def test_verify_local_setup_includes_demo_after_demo_seed(self):
        call_command("seed_demo_local", stdout=StringIO())
        output = StringIO()
        call_command("verify_local_setup", "--include-demo", stdout=output)
        self.assertIn("tenant 'demo' exists and is active", output.getvalue())
        self.assertIn("tenant website config", output.getvalue())
