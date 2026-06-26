from pathlib import Path

from django.test import SimpleTestCase, override_settings

from apps.core.deployment import deployment_closeout_report, deployment_environment_status, deployment_source_status, repository_root


class P11DeploymentScaffoldingTests(SimpleTestCase):
    def test_required_deployment_files_are_present(self):
        status = deployment_source_status()
        self.assertTrue(status["ready"], status.get("blockers"))
        self.assertEqual(status["missing_files"], [])
        self.assertTrue(status["ci_workflow"]["ready"])
        self.assertTrue(status["release_gate_workflow"]["ready"])

    def test_provider_manifests_are_source_controlled_templates(self):
        status = deployment_source_status()
        manifests = {item["path"]: item for item in status["provider_manifests"]}
        self.assertIn("infra/deploy/docker-compose.production.yml", manifests)
        self.assertIn("infra/deploy/cloud-run/api.service.yaml", manifests)
        self.assertIn("infra/deploy/render/render.yaml", manifests)
        self.assertTrue(all(item["exists"] for item in manifests.values()))

    @override_settings(
        DEPLOYMENT_ENVIRONMENT="production",
        DEPLOYMENT_PROVIDER="gcp-cloud-run",
        DEPLOYMENT_REGION="asia-south1",
        DEPLOYMENT_RELEASE_ID="release-2026-06-16-001",
        DEPLOYMENT_ARTIFACT_TAG="registry.example/hei-saas:release-2026-06-16-001",
        API_PUBLIC_URL="https://api.example.edu",
        FRONTEND_BASE_URL="https://example.edu",
        DEPLOYMENT_WORKER_PROCESS_ENABLED=True,
        DEPLOYMENT_MANUAL_APPROVAL_REQUIRED=True,
        DEPLOYMENT_ROLLBACK_REFERENCE="registry.example/hei-saas:previous",
    )
    def test_environment_status_can_be_ready_under_strict_mode(self):
        status = deployment_environment_status(strict=True)
        self.assertEqual(status["status"], "ready")
        self.assertEqual(status["blockers"], [])

    def test_closeout_report_exposes_next_actions_without_mutating_database(self):
        payload = deployment_closeout_report(strict=False)
        self.assertEqual(payload["part"], "P11 Part 4")
        self.assertIn(payload["status"], {"ready", "warning", "blocked"})
        self.assertGreaterEqual(len(payload["next_actions"]), 1)

    def test_no_secret_values_are_committed_in_provider_env_template(self):
        text = (repository_root() / "infra/deploy/env.production.example").read_text(encoding="utf-8")
        forbidden_fragments = ["real" + "-secret", "BEGIN " + "PRIVATE KEY", "AK" + "IA", "ya" + "29."]
        for fragment in forbidden_fragments:
            self.assertNotIn(fragment, text)
