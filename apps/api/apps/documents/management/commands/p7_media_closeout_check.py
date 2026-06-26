import json

from django.core.management.base import BaseCommand, CommandError

from apps.documents.closeout import p7_closeout_payload
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Print P7 media/document lifecycle closeout readiness checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="", help="Optional tenant slug for tenant-specific data checks.")
        parser.add_argument("--days", type=int, default=None, help="SLA/audit lookback window in days.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit with an error if closeout blockers are present.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
            if tenant is None:
                raise CommandError("Tenant not found.")
        payload = p7_closeout_payload(tenant=tenant, days=options.get("days"))
        self.stdout.write(json.dumps(payload, indent=2 if options.get("pretty") else None, default=str))
        if options.get("fail_on_blockers") and payload.get("status") == "blocked":
            raise CommandError(f"P7 closeout blocked by {payload.get('summary', {}).get('blocker_count', 0)} item(s).")
