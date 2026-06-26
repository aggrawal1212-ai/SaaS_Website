from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.website_config.pilot_readiness import local_pilot_readiness_report, render_pilot_readiness_markdown


class Command(BaseCommand):
    help = "Read-only local pilot-readiness report for institution-type sample websites."

    def add_arguments(self, parser):
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument(
            "--fail-on-blockers",
            action="store_true",
            help="Return a command error if critical local pilot-readiness blockers remain.",
        )

    def handle(self, *args, **options):
        report = local_pilot_readiness_report()
        if options["format"] == "json":
            self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
        else:
            self.stdout.write(render_pilot_readiness_markdown(report))
        if options["fail_on_blockers"] and report["summary"]["critical_failed"]:
            raise CommandError(f"Local pilot readiness is blocked by {report['summary']['critical_failed']} critical issue(s).")
