import json

from django.core.management.base import BaseCommand, CommandError

from apps.documents.audit_delivery import media_governance_sla_payload
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Print the media governance SLA dashboard payload for a tenant."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", required=True)
        parser.add_argument("--days", type=int, default=30)

    def handle(self, *args, **options):
        tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
        if tenant is None:
            raise CommandError("Tenant not found.")
        payload = media_governance_sla_payload(tenant=tenant, days=options["days"])
        self.stdout.write(json.dumps(payload, indent=2, default=str))
