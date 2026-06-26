from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.website_config.sample_completeness import sample_audit_payload


class Command(BaseCommand):
    help = "Audit demo sample website blueprints feature-by-feature and page-by-page."

    def add_arguments(self, parser):
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument("--fail-on-gaps", action="store_true", help="Exit non-zero if any critical sample website gap remains.")

    def handle(self, *args, **options):
        payload = sample_audit_payload()
        if options["format"] == "json":
            self.stdout.write(json.dumps(payload, indent=2, default=str))
        else:
            self.stdout.write(_markdown(payload))
        if options["fail_on_gaps"] and payload["critical_failed"]:
            raise CommandError(f"Demo sample website audit has {payload['critical_failed']} critical gap(s).")


def _markdown(payload: dict) -> str:
    lines = [
        "# Demo Sample Website Completeness Audit",
        "",
        f"Status: **{payload['status']}**",
        f"Blueprints ready: {payload['ready_blueprints']}/{payload['total_blueprints']}",
        f"Checks passed: {payload['passed_checks']}/{payload['total_checks']}",
        f"Critical failed: {payload['critical_failed']}",
        "",
    ]
    for audit in payload["audits"]:
        summary = audit["summary"]
        lines.extend([
            f"## {audit['label']}",
            f"- Key: `{audit['blueprint_key']}`",
            f"- Institution type: `{audit['institution_type']}`",
            f"- Status: {'ready' if audit['passed'] else 'blocked'}",
            f"- Checks: {summary['passed']}/{summary['total']} passed; critical failed: {summary['critical_failed']}",
        ])
        failed = [check for check in audit["checks"] if not check["passed"]]
        if failed:
            lines.append("- Open gaps:")
            for check in failed:
                actual = f" Actual: {check['actual']}" if check.get("actual") else ""
                lines.append(f"  - {check['title']}: {check['detail']}{actual}")
        else:
            lines.append("- Open gaps: none")
        lines.append("")
    return "\n".join(lines)
