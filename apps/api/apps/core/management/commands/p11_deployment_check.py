from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.core.deployment import deployment_closeout_report, deployment_environment_status, deployment_source_status


class Command(BaseCommand):
    help = "Run P11 Part 4 deployment architecture and CI/CD source/environment checks."

    def add_arguments(self, parser):
        parser.add_argument("--source-only", action="store_true", help="Only validate source-controlled deployment/CI scaffolding.")
        parser.add_argument("--environment-only", action="store_true", help="Only validate deployment environment metadata.")
        parser.add_argument("--strict", action="store_true", help="Treat deployment environment gaps as blockers.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--output", default="", help="Optional JSON output file path.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero when blockers are present.")

    def handle(self, *args, **options):
        if options.get("source_only"):
            payload = {"part": "P11 Part 4", "source": deployment_source_status()}
            blocked = not payload["source"].get("ready", False)
        elif options.get("environment_only"):
            payload = {"part": "P11 Part 4", "environment": deployment_environment_status(strict=options.get("strict"))}
            blocked = bool(payload["environment"].get("blockers"))
        else:
            payload = deployment_closeout_report(strict=options.get("strict"))
            blocked = payload.get("status") == "blocked"

        body = json.dumps(payload, indent=2 if options.get("pretty") else None, sort_keys=True, default=str)
        output = options.get("output") or ""
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body + "\n", encoding="utf-8")
            self.stdout.write(f"P11 deployment closeout payload written to {path}")
        else:
            self.stdout.write(body)

        if blocked and options.get("fail_on_blockers"):
            raise CommandError("P11 deployment/CI check has blockers.")
