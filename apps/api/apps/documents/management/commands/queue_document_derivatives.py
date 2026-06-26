from django.core.management.base import BaseCommand, CommandError

from apps.documents.derivatives import queue_due_derivatives
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Queue planned responsive image derivatives for document/media assets."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", help="Limit queueing to one tenant slug.")
        parser.add_argument("--force", action="store_true", help="Re-queue variants even if they are already queued/generated.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
            if tenant is None:
                raise CommandError(f"Tenant not found: {options['tenant_slug']}")
        count = queue_due_derivatives(tenant=tenant, force=bool(options.get("force")))
        suffix = f" for tenant {tenant.slug}" if tenant is not None else ""
        self.stdout.write(self.style.SUCCESS(f"Queued {count} derivative variant(s){suffix}."))
