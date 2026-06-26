import json

from django.core.management.base import BaseCommand

from apps.documents.provider_setup import media_provider_setup_checklist
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Print production media provider setup checklist."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="", help="Optional tenant slug for quota-aware checks.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.get(slug=options["tenant_slug"])
        payload = media_provider_setup_checklist(tenant=tenant)
        self.stdout.write(json.dumps(payload, indent=2 if options.get("pretty") else None, default=str))
