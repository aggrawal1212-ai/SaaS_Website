import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.security.services import production_environment_checklist, production_hardening_closeout_report, production_runbook_source_status
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Run P10 Part 4 final production hardening closeout checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="", help="Optional tenant slug for tenant-specific launch/security checks.")
        parser.add_argument("--strict", action="store_true", help="Treat high/critical production environment gaps as blockers.")
        parser.add_argument("--source-only", action="store_true", help="Only validate source/runbook/check-command presence.")
        parser.add_argument("--environment-only", action="store_true", help="Only print the production environment checklist.")
        parser.add_argument("--skip-launch", action="store_true", help="Skip P8 launch closeout aggregation.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--output", default="", help="Optional file path for JSON output.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero if blockers are present.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
            if tenant is None:
                raise CommandError(f"Tenant not found: {options['tenant_slug']}")

        if options.get("source_only"):
            payload = {"part": "P10 Part 4", "source": production_runbook_source_status()}
        elif options.get("environment_only"):
            payload = {"part": "P10 Part 4", "environment": production_environment_checklist(strict=options.get("strict"))}
        else:
            payload = production_hardening_closeout_report(
                tenant=tenant,
                strict=options.get("strict"),
                include_launch=not options.get("skip_launch"),
            )

        body = json.dumps(payload, indent=2 if options.get("pretty") else None, sort_keys=True, default=str)
        if options.get("output"):
            output_path = Path(options["output"])
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(body + "\n", encoding="utf-8")
            self.stdout.write(f"P10 Part 4 closeout payload written to {output_path}")
        else:
            self.stdout.write(body)

        blocked = False
        if options.get("source_only"):
            blocked = not payload.get("source", {}).get("ready", False)
        elif options.get("environment_only"):
            blocked = bool(payload.get("environment", {}).get("blockers"))
        else:
            blocked = payload.get("status") == "blocked"
        if options.get("fail_on_blockers") and blocked:
            raise CommandError("P10 Part 4 production closeout has blockers.")
