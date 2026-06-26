from django.core.management.base import BaseCommand

from apps.documents.services import purge_archived_asset_files
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Physically purge archived media files whose retention window has expired."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", help="Optional tenant slug to limit purge.")
        parser.add_argument("--force", action="store_true", help="Ignore archive retention dates.")
        parser.add_argument("--limit", type=int, default=None, help="Maximum archived files to inspect.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant"):
            tenant = Tenant.objects.filter(slug=options["tenant"]).first()
            if tenant is None:
                self.stderr.write(self.style.ERROR(f"Tenant not found: {options['tenant']}"))
                return
        result = purge_archived_asset_files(
            tenant=tenant,
            force=bool(options.get("force")),
            limit=options.get("limit"),
        )
        self.stdout.write(self.style.SUCCESS(
            f"Checked {result['checked']} archived asset(s); purged {result['purged']}; skipped {result['skipped']}."
        ))
