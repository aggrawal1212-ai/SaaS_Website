from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.disclosures.services import checklist_reconciliation_plan, reconcile_tenant_checklist
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Preview or repair tenant UGC disclosure checklist rows. Dry-run by default."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant slug to reconcile.")
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Create missing tenant checklist rows. Without this flag the command is dry-run only.",
        )
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument("--output", help="Optional file path to write the reconciliation report.")
        parser.add_argument(
            "--fail-on-missing",
            action="store_true",
            help="Return non-zero in dry-run mode when missing tenant checklist rows are found.",
        )

    def handle(self, *args, **options):
        tenant_slug = options["tenant"]
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            raise CommandError(f"Tenant not found: {tenant_slug}")

        dry_run = not options["apply"]
        report = reconcile_tenant_checklist(tenant, dry_run=dry_run)
        if dry_run:
            # Rebuild through the pure plan helper to make the dry-run contract explicit.
            report["after"] = checklist_reconciliation_plan(tenant)

        if options["format"] == "json":
            content = json.dumps(report, indent=2, default=str)
        else:
            content = _render_markdown(report)

        output = options.get("output")
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.stdout.write(f"Disclosure checklist reconciliation report written to {path}")
        else:
            self.stdout.write(content)

        if dry_run and options["fail_on_missing"] and report["before"]["missing_items_count"]:
            raise CommandError(
                f"Tenant {tenant.slug} has {report['before']['missing_items_count']} missing checklist row(s)."
            )


def _render_markdown(report):
    before = report["before"]
    after = report["after"]
    lines = [
        "# Disclosure Checklist Reconciliation",
        "",
        f"Tenant: `{before['tenant']['slug']}`",
        f"Dry run: {report['dry_run']}",
        f"Missing before: {before['missing_items_count']}",
        f"Created: {report['created_items_count']}",
        f"Missing after: {after['missing_items_count']}",
    ]
    if before["missing_item_codes"]:
        lines.extend(["", "## Missing before", ""])
        for code in before["missing_item_codes"]:
            lines.append(f"- `{code}`")
    if report["created_item_codes"]:
        lines.extend(["", "## Created", ""])
        for code in report["created_item_codes"]:
            lines.append(f"- `{code}`")
    return "\n".join(lines) + "\n"
