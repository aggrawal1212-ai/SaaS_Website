import json

from django.core.management import call_command
from django.test import SimpleTestCase

from apps.core.release_confidence import release_confidence_report, repository_root
from apps.core.staging_smoke import staging_smoke_dataset_payload, staging_smoke_source_status


class P12StagingSmokeRunnerTests(SimpleTestCase):
    def test_staging_smoke_required_source_files_are_present(self):
        status = staging_smoke_source_status()
        self.assertEqual(status["status"], "ready", status.get("blockers"))
        self.assertEqual(status["missing_files"], [])
        self.assertTrue(status["runner_script"]["ready"])
        self.assertTrue(status["ci_workflow"]["ready"])
        self.assertTrue(status["makefile"]["ready"])
        self.assertTrue(status["manifest"]["ready"])

    def test_staging_smoke_payload_is_deterministic_and_read_only(self):
        payload = staging_smoke_dataset_payload(include_counts=False)
        self.assertEqual(payload["tenant_slug"], "demo")
        self.assertEqual(payload["credentials"]["tenant_admin_email"], "demo-admin@example.com")
        self.assertIn("/demo/notices", payload["public_smoke_routes"])
        self.assertIn("/dashboard/welcome", payload["authenticated_smoke_routes"])
        self.assertEqual(payload["recommended_environment"]["E2E_PUBLIC_TENANT_SLUG"], "demo")

    def test_manifest_documents_routes_and_artifacts(self):
        manifest = json.loads((repository_root() / "apps/api/fixtures/staging_smoke/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["dataset"], "staging_smoke_demo")
        self.assertEqual(manifest["tenant_slug"], "demo")
        self.assertIn("/activation-request", manifest["public_routes"])
        self.assertIn("apps/web/playwright-report", manifest["artifacts"])

    def test_release_confidence_source_only_includes_staging_smoke_source(self):
        payload = release_confidence_report(source_only=True)
        self.assertEqual(payload["part"], "P12 Parts 1-4")
        self.assertEqual(payload["status"], "ready", payload.get("blockers"))
        self.assertIn("staging_smoke_source", payload)
        self.assertIn("release_evidence_source", payload)
        self.assertEqual(payload["staging_smoke_source"]["status"], "ready")

    def test_local_runner_has_expected_guardrails(self):
        script = (repository_root() / "infra/scripts/local_e2e_smoke.sh").read_text(encoding="utf-8")
        self.assertIn("trap cleanup EXIT INT TERM", script)
        self.assertIn("seed_staging_smoke_data", script)
        self.assertIn("E2E_SKIP_WEB_SERVER=1", script)
        self.assertIn("playwright-report", script)
        self.assertIn("test-results", script)

    def test_management_command_staging_smoke_only_runs(self):
        call_command("p12_release_confidence_check", staging_smoke_only=True, fail_on_blockers=True)
