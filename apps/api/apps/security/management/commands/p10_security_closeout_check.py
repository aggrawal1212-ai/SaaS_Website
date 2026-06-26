import json

from django.core.management.base import BaseCommand, CommandError

from apps.security.management.commands.p10_security_privacy_check import p10_security_source_readiness_payload
from apps.security.services import security_closeout_report
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Run the P10 Part 3 security closeout report."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="")
        parser.add_argument("--source-only", action="store_true")
        parser.add_argument("--pretty", action="store_true")
        parser.add_argument("--fail-on-blockers", action="store_true")

    def handle(self, *args, **options):
        source = p10_security_source_readiness_payload()
        payload = {"part": "P10 Part 3", "source": source}
        if not options["source_only"]:
            tenant = None
            if options.get("tenant_slug"):
                tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
                if tenant is None:
                    raise CommandError(f"Tenant not found: {options['tenant_slug']}")
            payload["security_closeout"] = security_closeout_report(tenant=tenant)
        self.stdout.write(json.dumps(payload, indent=2 if options["pretty"] else None, sort_keys=True))
        closeout_blockers = bool(payload.get("security_closeout", {}).get("blockers"))
        if options["fail_on_blockers"] and (not source["summary"]["ready"] or closeout_blockers):
            raise CommandError("P10 security closeout check has blockers.")
