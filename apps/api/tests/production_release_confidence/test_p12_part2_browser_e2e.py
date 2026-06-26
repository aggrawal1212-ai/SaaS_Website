from django.core.management import call_command
from django.test import SimpleTestCase

from apps.core.release_confidence import (
    browser_e2e_matrix_status,
    browser_e2e_source_status,
    release_confidence_report,
    repository_root,
)


class P12BrowserE2EScaffoldingTests(SimpleTestCase):
    def test_browser_e2e_required_source_files_are_present(self):
        status = browser_e2e_source_status()
        self.assertEqual(status["status"], "ready", status.get("blockers"))
        self.assertEqual(status["missing_files"], [])
        self.assertTrue(status["package_scripts"]["ready"])
        self.assertTrue(status["tsconfig"]["ready"])
        self.assertTrue(status["ci_workflow"]["ready"])

    def test_browser_e2e_matrix_tracks_public_and_authenticated_specs(self):
        status = browser_e2e_matrix_status(strict=False)
        self.assertIn(status["status"], {"ready", "warning"})
        self.assertEqual(status["blockers"], [])
        keys = {item["key"] for item in status["specs"]}
        self.assertEqual(
            keys,
            {"public_site", "activation_request", "dashboard_authenticated", "platform_admin"},
        )
        self.assertGreaterEqual(status["summary"]["auth_required_count"], 2)

    def test_release_confidence_source_only_includes_browser_e2e_source(self):
        payload = release_confidence_report(source_only=True)
        self.assertEqual(payload["part"], "P12 Parts 1-4")
        self.assertEqual(payload["status"], "ready", payload.get("blockers"))
        self.assertIn("browser_e2e_source", payload)
        self.assertIn("release_evidence_source", payload)
        self.assertEqual(payload["browser_e2e_source"]["status"], "ready")

    def test_browser_e2e_docs_include_execution_commands(self):
        root = repository_root()
        doc = (root / "docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md").read_text(encoding="utf-8")
        self.assertIn("npm run e2e:public", doc)
        self.assertIn("E2E_ADMIN_EMAIL", doc)
        self.assertIn("P12_E2E_SOURCE_ONLY", doc)

    def test_playwright_specs_include_accessibility_smoke_helper(self):
        root = repository_root()
        public_spec = (root / "apps/web/e2e/public-site.smoke.spec.ts").read_text(encoding="utf-8")
        onboarding_spec = (root / "apps/web/e2e/onboarding.smoke.spec.ts").read_text(encoding="utf-8")
        helper = (root / "apps/web/e2e/helpers/accessibility-smoke.ts").read_text(encoding="utf-8")
        self.assertIn("expectBasicAccessibility", public_spec)
        self.assertIn("expectBasicAccessibility", onboarding_spec)
        self.assertIn("All links should have visible text", helper)
        self.assertIn("Images should use alt text", helper)

    def test_management_command_browser_only_runs(self):
        call_command("p12_release_confidence_check", browser_e2e_only=True, fail_on_blockers=True)
