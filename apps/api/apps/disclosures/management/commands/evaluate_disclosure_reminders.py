from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.disclosures.services import compliance_reminder_report
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Evaluate disclosure assignment/review reminders. Dry-run by default; --emit records an audit event only."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant slug to evaluate.")
        parser.add_argument(
            "--emit",
            action="store_true",
            help="Record a disclosure.reminder_report_emitted audit event. No email is sent.",
        )
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument("--output", help="Optional file path to write the reminder report.")
        parser.add_argument(
            "--fail-on-critical",
            action="store_true",
            help="Return non-zero when critical escalation candidates are present.",
        )

    def handle(self, *args, **options):
        tenant = Tenant.objects.filter(slug=options["tenant"]).first()
        if tenant is None:
            raise CommandError(f"Tenant not found: {options['tenant']}")

        report = compliance_reminder_report(tenant, emit=options["emit"])
        if options["format"] == "json":
            content = json.dumps(report, indent=2, default=str)
        else:
            content = _render_markdown(report)

        output = options.get("output")
        if output:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.stdout.write(f"Disclosure reminder report written to {path}")
        else:
            self.stdout.write(content)

        if options["fail_on_critical"] and report["summary"]["critical_escalations"]:
            raise CommandError(
                f"Tenant {tenant.slug} has {report['summary']['critical_escalations']} critical disclosure reminder escalation(s)."
            )


def _render_markdown(report):
    summary = report["summary"]
    lines = [
        "# Disclosure Reminder Report",
        "",
        f"Tenant: `{report['tenant']['slug']}`",
        f"Dry run: {report['dry_run']}",
        f"Transport: {report['transport']}",
        f"Email delivery enabled: {report['email_delivery_enabled']}",
        "",
        "## Summary",
        "",
        f"- Total reminders: {summary['total_reminders']}",
        f"- Total escalations: {summary['total_escalations']}",
        f"- Critical escalations: {summary['critical_escalations']}",
        f"- Owner overdue: {summary['owner_overdue']}",
        f"- Reviewer overdue: {summary['reviewer_overdue']}",
        f"- Public review overdue: {summary['public_review_overdue']}",
        f"- Unassigned mandatory items: {summary['unassigned_mandatory']}",
    ]
    if report["escalations"]:
        lines.extend(["", "## Escalations", ""])
        for row in report["escalations"][:20]:
            lines.append(f"- `{row['code']}` {row['title']} — {row['reason']} ({row['severity']})")
    return "\n".join(lines) + "\n"
