from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.public_site.rendering_audit import build_public_rendering_inventory, render_markdown_inventory


class Command(BaseCommand):
    help = "Audit public website routes, page-type renderer coverage, and P5 template gaps without mutating data."

    def add_arguments(self, parser):
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument("--output", help="Optional file path to write the audit report.")
        parser.add_argument(
            "--fail-on-missing-route",
            action="store_true",
            help="Return a non-zero exit code if an expected frontend public route file is missing.",
        )

    def handle(self, *args, **options):
        inventory = build_public_rendering_inventory()
        if options["format"] == "json":
            content = json.dumps(inventory, indent=2, default=str)
        else:
            content = render_markdown_inventory(inventory)

        output = options.get("output")
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.stdout.write(f"Public rendering audit written to {path}")
        else:
            self.stdout.write(content)

        missing = inventory.get("missing_frontend_routes") or []
        if options.get("fail_on_missing_route") and missing:
            raise CommandError(f"Missing public frontend route files: {len(missing)}")
