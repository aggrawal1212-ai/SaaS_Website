from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from apps.core.release_confidence import (
    E2E_SCENARIOS,
    REGRESSION_SUITES,
    e2e_matrix_status,
    non_functional_gate_status,
    regression_suite_status,
    release_confidence_report,
    release_confidence_source_status,
    repository_root,
)


class P12ReleaseConfidenceTests(SimpleTestCase):
    def test_required_p12_source_files_and_ci_markers_are_present(self):
        status = release_confidence_source_status()
        self.assertTrue(status["ready"], status.get("blockers"))
        self.assertEqual(status["missing_files"], [])
        self.assertTrue(status["makefile"]["ready"])
        self.assertTrue(status["ci_workflow"]["ready"])
        self.assertTrue(status["matrix_document"]["ready"])

    def test_regression_suites_have_mapped_source_test_packages_or_markers(self):
        status = regression_suite_status()
        self.assertEqual(status["status"], "ready", status.get("blockers"))
        self.assertGreaterEqual(status["summary"]["critical_suite_count"], 1)
        self.assertGreaterEqual(len(REGRESSION_SUITES), 5)

    def test_e2e_matrix_contains_all_critical_scenarios_from_plan(self):
        status = e2e_matrix_status(strict=False)
        scenario_ids = {item["id"] for item in status["scenarios"]}
        for expected in {f"E2E-{index:02d}" for index in range(1, 15)}:
            self.assertIn(expected, scenario_ids)
        self.assertEqual(len(E2E_SCENARIOS), 14)
        self.assertNotEqual(status["status"], "blocked")

    def test_non_functional_gates_warn_locally_and_block_in_strict_mode(self):
        local_status = non_functional_gate_status(strict=False)
        self.assertIn(local_status["status"], {"warning", "ready"})
        self.assertEqual(local_status["blockers"], [])

        strict_status = non_functional_gate_status(strict=True)
        self.assertEqual(strict_status["status"], "blocked")
        self.assertGreaterEqual(len(strict_status["blockers"]), 1)

    @override_settings(RELEASE_CONFIDENCE_STRICT=False)
    def test_full_report_aggregates_source_suites_e2e_and_non_functional_gates(self):
        payload = release_confidence_report(strict=False)
        self.assertEqual(payload["part"], "P12 Parts 1-4")
        self.assertIn(payload["status"], {"ready", "warning", "blocked"})
        self.assertIn("source", payload)
        self.assertIn("browser_e2e_source", payload)
        self.assertIn("staging_smoke_source", payload)
        self.assertIn("release_evidence_source", payload)
        self.assertIn("regression_suites", payload)
        self.assertIn("e2e_matrix", payload)
        self.assertIn("non_functional_gates", payload)
        self.assertGreaterEqual(len(payload["next_actions"]), 1)

    def test_release_confidence_docs_contain_matrix_and_backup_restore_gate(self):
        root = repository_root()
        matrix = (root / "docs/RELEASE_CONFIDENCE_TEST_MATRIX.md").read_text(encoding="utf-8")
        regression = (root / "docs/REGRESSION_SUITE_ORGANIZATION.md").read_text(encoding="utf-8")
        self.assertIn("E2E-14", matrix)
        self.assertIn("Backup restore gate", matrix)
        self.assertIn("release-confidence-matrix", regression)

    def test_management_command_source_only_runs(self):
        call_command("p12_release_confidence_check", source_only=True, fail_on_blockers=True)

    def test_management_command_suites_only_runs(self):
        call_command("p12_release_confidence_check", suites_only=True, fail_on_blockers=True)
