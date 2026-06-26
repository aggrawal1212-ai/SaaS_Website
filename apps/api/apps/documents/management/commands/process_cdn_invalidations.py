from django.core.management.base import BaseCommand

from apps.documents.cdn import process_cdn_invalidation_requests
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Process pending media CDN invalidation requests."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default=None)
        parser.add_argument("--limit", type=int, default=None)

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.get(slug=options["tenant_slug"])
        result = process_cdn_invalidation_requests(tenant=tenant, limit=options.get("limit"))
        self.stdout.write(self.style.SUCCESS(str(result)))
