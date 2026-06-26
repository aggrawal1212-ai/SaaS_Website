from django.core.management.base import BaseCommand

from apps.documents.jobs import process_queued_media_jobs
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Process queued media jobs using the local database-backed runner."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", help="Optional tenant slug to limit jobs.")
        parser.add_argument("--limit", type=int, default=None, help="Maximum queued jobs to process.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant"):
            tenant = Tenant.objects.filter(slug=options["tenant"]).first()
            if tenant is None:
                self.stderr.write(self.style.ERROR(f"Tenant not found: {options['tenant']}"))
                return
        result = process_queued_media_jobs(tenant=tenant, limit=options.get("limit"))
        self.stdout.write(self.style.SUCCESS(
            f"Processed {result['processed']} media job(s): {result['succeeded']} succeeded, {result['failed']} failed."
        ))
