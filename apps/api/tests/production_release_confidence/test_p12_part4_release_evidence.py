import json
import tempfile
import zipfile
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase

from apps.core.release_confidence import release_confidence_report
from apps.core.release_evidence import (
    SIGNOFF_CHECKLIST,
    build_release_evidence_bundle,
    release_evidence_payload,
    release_evidence_source_status,
    repository_root,
)


class P12ReleaseEvidenceBundleTests(SimpleTestCase):
    def test_release_evidence_required_source_files_are_present(self):
        status = release_evidence_source_status()
        self.assertEqual(status["status"], "ready", status.get("blockers"))
        self.assertEqual(status["missing_files"], [])
        self.assertTrue(status["docs"]["ready"])
        self.assertTrue(status["checklist"]["ready"])
        self.assertTrue(status["script"]["ready"])
        self.assertTrue(status["makefile"]["ready"])
        self.assertTrue(status["ci_workflow"]["ready"])
        self.assertTrue(status["release_gate_workflow"]["ready"])

    def test_release_evidence_payload_contains_signoff_items_and_commands(self):
        payload = release_evidence_payload(release_id="release-001", artifact_tag="sha-test", environment="staging")
        self.assertEqual(payload["part"], "P12 Part 4")
        self.assertEqual(payload["metadata"]["release_id"], "release-001")
        self.assertEqual(payload["metadata"]["artifact_tag"], "sha-test")
        self.assertEqual(payload["metadata"]["environment"], "staging")
        checklist_keys = {item["key"] for item in payload["signoff_checklist"]}
        self.assertEqual(checklist_keys, {item["key"] for item in SIGNOFF_CHECKLIST})
        self.assertIn("python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test", payload["release_commands"])

    def test_bundle_generation_writes_json_markdown_manifest_and_zip(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            result = build_release_evidence_bundle(output_dir=Path(temp_dir), release_id="release-zip-test", artifact_tag="sha-zip", environment="staging")
            self.assertIn(result["status"], {"ready", "warning", "blocked"})
            files = result["files"]
            for key in ("evidence_json", "signoff_markdown", "commands_markdown", "manifest_json", "zip"):
                self.assertTrue(Path(files[key]).exists(), f"Missing generated {key}")
            evidence = json.loads(Path(files["evidence_json"]).read_text(encoding="utf-8"))
            self.assertEqual(evidence["metadata"]["release_id"], "release-zip-test")
            with zipfile.ZipFile(files["zip"]) as archive:
                names = set(archive.namelist())
            self.assertIn("release-evidence.json", names)
            self.assertIn("release-signoff-checklist.md", names)
            self.assertIn("release-commands.md", names)
            self.assertIn("release-evidence-manifest.json", names)

    def test_release_confidence_source_only_includes_release_evidence_source(self):
        payload = release_confidence_report(source_only=True)
        self.assertEqual(payload["part"], "P12 Parts 1-4")
        self.assertEqual(payload["status"], "ready", payload.get("blockers"))
        self.assertIn("release_evidence_source", payload)
        self.assertEqual(payload["release_evidence_source"]["status"], "ready")

    def test_release_evidence_docs_include_signoff_and_rollback_language(self):
        root = repository_root()
        doc = (root / "docs/RELEASE_EVIDENCE_BUNDLE_AND_SIGNOFF.md").read_text(encoding="utf-8")
        checklist = (root / "docs/RELEASE_SIGNOFF_CHECKLIST.md").read_text(encoding="utf-8")
        self.assertIn("Release evidence bundle", doc)
        self.assertIn("Sign-off checklist", doc)
        self.assertIn("rollback", doc.lower())
        self.assertIn("backup_restore", checklist)
        self.assertIn("business_acceptance", checklist)

    def test_management_commands_run_source_and_payload_modes(self):
        call_command("p12_release_evidence_bundle", source_only=True, fail_on_blockers=True)
        call_command("p12_release_evidence_bundle", payload_only=True)
        call_command("p12_release_confidence_check", evidence_only=True, fail_on_blockers=True)
