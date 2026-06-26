from pathlib import Path

from django.core.management.base import BaseCommand

from apps.documents.analytics import media_audit_report_csv_response, media_audit_report_payload
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Export the production media audit report for a tenant as CSV."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, dest="tenant_slug", help="Tenant slug.")
        parser.add_argument("--days", type=int, default=30, help="Lookback window for event/download analytics.")
        parser.add_argument("--output", default="", help="Optional output CSV path. Defaults to stdout.")

    def handle(self, *args, **options):
        tenant = Tenant.objects.get(slug=options["tenant_slug"])
        payload = media_audit_report_payload(tenant=tenant, days=options["days"])
        response = media_audit_report_csv_response(payload)
        content = response.content.decode("utf-8")
        if options.get("output"):
            path = Path(options["output"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Media audit report exported to {path}"))
        else:
            self.stdout.write(content)
