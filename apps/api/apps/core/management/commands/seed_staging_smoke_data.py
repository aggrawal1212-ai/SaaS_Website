from __future__ import annotations

import json
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core.staging_smoke import staging_smoke_dataset_payload


class Command(BaseCommand):
    help = "Seed deterministic P12 staging smoke data and print an E2E handoff payload."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default="demo", help="Smoke tenant slug. P12 Part 3 currently uses the deterministic demo tenant.")
        parser.add_argument("--skip-seed", action="store_true", help="Only print/report the smoke payload; do not call seed_local_acceptance.")
        parser.add_argument("--output", default="", help="Optional JSON output path for CI/local handoff metadata.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--print-env", action="store_true", help="Also print shell export lines for browser E2E variables.")

    @transaction.atomic
    def handle(self, *args, **options):
        tenant_slug = options.get("tenant") or "demo"
        if tenant_slug != "demo":
            raise CommandError("P12 staging smoke data currently supports only --tenant demo because it reuses seed_local_acceptance.")

        if not options.get("skip_seed"):
            call_command("seed_local_acceptance", verbosity=0)

        payload = staging_smoke_dataset_payload(tenant_slug=tenant_slug, include_counts=True)
        body = json.dumps(payload, indent=2 if options.get("pretty") else None, sort_keys=True, default=str)

        output = options.get("output") or ""
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body + "\n", encoding="utf-8")
            self.stdout.write(f"P12 staging smoke handoff written to {path}")
        else:
            self.stdout.write(body)

        if options.get("print_env"):
            for key, value in payload["recommended_environment"].items():
                self.stdout.write(f"export {key}={json.dumps(value)}")
