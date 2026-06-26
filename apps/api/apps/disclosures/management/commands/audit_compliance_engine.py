from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.disclosures.compliance_audit import (
    build_compliance_engine_inventory,
    render_markdown_inventory,
)


class Command(BaseCommand):
    help = "Audit the P6 compliance/disclosure engine inventory and workflow gaps without mutating data."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", help="Optional tenant slug for tenant-checklist snapshot.")
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument("--output", help="Optional file path to write the audit report.")
        parser.add_argument(
            "--fail-on-missing-blockers",
            action="store_true",
            help="Return a non-zero exit code if required P6 blocker gaps are still present.",
        )
        parser.add_argument(
            "--fail-on-missing-tenant",
            action="store_true",
            help="Return a non-zero exit code when --tenant is supplied but not found.",
        )

    def handle(self, *args, **options):
        tenant_slug = options.get("tenant")
        inventory = build_compliance_engine_inventory(tenant_slug=tenant_slug)
        if options["format"] == "json":
            content = json.dumps(inventory, indent=2, default=str)
        else:
            content = render_markdown_inventory(inventory)

        output = options.get("output")
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.stdout.write(f"Compliance engine audit written to {path}")
        else:
            self.stdout.write(content)

        if tenant_slug and options.get("fail_on_missing_tenant") and not inventory.get("tenant_found"):
            raise CommandError(f"Tenant not found: {tenant_slug}")
        if options.get("fail_on_missing_blockers") and inventory["summary"]["blocking_gap_count"]:
            raise CommandError(
                f"P6 compliance engine has {inventory['summary']['blocking_gap_count']} blocking gap(s)."
            )
