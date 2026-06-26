from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.core.release_evidence import release_evidence_source_status
from apps.core.release_confidence import (
    browser_e2e_matrix_status,
    browser_e2e_source_status,
    e2e_matrix_status,
    non_functional_gate_status,
    regression_suite_status,
    release_confidence_report,
    release_confidence_source_status,
)
from apps.core.staging_smoke import staging_smoke_source_status


class Command(BaseCommand):
    help = "Run P12 release confidence, browser E2E and regression-suite checks."

    def add_arguments(self, parser):
        parser.add_argument("--source-only", action="store_true", help="Only validate source-controlled P12 files and CI markers.")
        parser.add_argument("--suites-only", action="store_true", help="Only report regression suite organisation.")
        parser.add_argument("--e2e-only", action="store_true", help="Only report the E2E scenario matrix.")
        parser.add_argument("--non-functional-only", action="store_true", help="Only report non-functional release gates.")
        parser.add_argument("--browser-e2e-only", action="store_true", help="Only report browser E2E and accessibility smoke scaffolding.")
        parser.add_argument("--staging-smoke-only", action="store_true", help="Only report staging smoke-data and local E2E runner scaffolding.")
        parser.add_argument("--evidence-only", action="store_true", help="Only report final release-evidence bundle scaffolding.")
        parser.add_argument("--strict", action="store_true", help="Treat manual critical gates and unmapped E2E scenarios as blockers.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--output", default="", help="Optional JSON output file path.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero when blockers are present.")

    def handle(self, *args, **options):
        if options.get("source_only"):
            payload = release_confidence_report(source_only=True)
        elif options.get("suites_only"):
            suites = regression_suite_status()
            payload = {"phase": "P12", "part": "P12 Part 1", "status": suites["status"], "regression_suites": suites, "blockers": suites["blockers"], "warnings": suites["warnings"]}
        elif options.get("e2e_only"):
            e2e = e2e_matrix_status(strict=options.get("strict"))
            payload = {"phase": "P12", "part": "P12 Part 1", "status": e2e["status"], "e2e_matrix": e2e, "blockers": e2e["blockers"], "warnings": e2e["warnings"]}
        elif options.get("non_functional_only"):
            gates = non_functional_gate_status(strict=options.get("strict"))
            payload = {"phase": "P12", "part": "P12 Part 1", "status": gates["status"], "non_functional_gates": gates, "blockers": gates["blockers"], "warnings": gates["warnings"]}
        elif options.get("staging_smoke_only"):
            source = staging_smoke_source_status()
            payload = {"phase": "P12", "part": "P12 Part 3", "status": source["status"], "staging_smoke_source": source, "blockers": source["blockers"], "warnings": []}
        elif options.get("evidence_only"):
            source = release_evidence_source_status()
            payload = {"phase": "P12", "part": "P12 Part 4", "status": source["status"], "release_evidence_source": source, "blockers": source["blockers"], "warnings": []}
        elif options.get("browser_e2e_only"):
            source = browser_e2e_source_status()
            matrix = browser_e2e_matrix_status(strict=options.get("strict"))
            blockers = list(source.get("blockers") or []) + list(matrix.get("blockers") or [])
            warnings = list(matrix.get("warnings") or [])
            payload = {"phase": "P12", "part": "P12 Part 2", "status": "blocked" if blockers else "warning" if warnings else "ready", "browser_e2e_source": source, "browser_e2e": matrix, "blockers": blockers, "warnings": warnings}
        else:
            payload = release_confidence_report(strict=options.get("strict"))

        body = json.dumps(payload, indent=2 if options.get("pretty") else None, sort_keys=True, default=str)
        output = options.get("output") or ""
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body + "\n", encoding="utf-8")
            self.stdout.write(f"P12 release confidence payload written to {path}")
        else:
            self.stdout.write(body)

        if payload.get("blockers") and options.get("fail_on_blockers"):
            raise CommandError("P12 release confidence check has blockers.")
