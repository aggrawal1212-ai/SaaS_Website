from django.core.management.base import BaseCommand

from apps.documents.billing import create_storage_snapshot_events, emit_media_billing_events
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Create/emit media billing hook events for tenant media usage."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default="", help="Tenant slug. Omit for all tenants.")
        parser.add_argument("--snapshot", action="store_true", help="Create a storage snapshot event before emission.")
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        tenant = None
        if options["tenant"]:
            tenant = Tenant.objects.filter(slug=options["tenant"]).first()
            if tenant is None:
                self.stderr.write(f"Tenant not found: {options['tenant']}")
                return
        result = {}
        if options["snapshot"]:
            result["snapshot"] = create_storage_snapshot_events(tenant=tenant)
        result["emit"] = emit_media_billing_events(tenant=tenant, limit=options["limit"])
        self.stdout.write(str(result))
