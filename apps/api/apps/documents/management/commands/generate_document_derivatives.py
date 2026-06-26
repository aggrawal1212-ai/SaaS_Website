from django.core.management.base import BaseCommand

from apps.documents.derivatives import generate_due_derivatives
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Generate queued/planned responsive image derivatives for media assets."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", help="Limit generation to one tenant slug.")
        parser.add_argument("--force", action="store_true", help="Regenerate existing derivatives too.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.get(slug=options["tenant_slug"])
        result = generate_due_derivatives(tenant=tenant, force=options.get("force", False))
        self.stdout.write(self.style.SUCCESS(
            f"Processed {result['asset_count']} image asset(s); generated {result['generated_count']} derivative(s); "
            f"failed assets: {result['failed_asset_count']}; blocked assets: {result['blocked_asset_count']}."
        ))
