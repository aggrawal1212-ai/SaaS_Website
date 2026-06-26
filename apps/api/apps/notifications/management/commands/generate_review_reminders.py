from django.core.management.base import BaseCommand

from apps.notifications.services import generate_disclosure_review_reminders
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Generate in-app review reminders for UGC disclosure items due soon or overdue."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", help="Optional tenant slug.")
        parser.add_argument("--window-days", type=int, default=14, help="Due-soon reminder window in days.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.get(slug=options["tenant_slug"])
        result = generate_disclosure_review_reminders(
            tenant=tenant,
            window_days=options["window_days"],
        )
        self.stdout.write(self.style.SUCCESS("Disclosure review reminder generation completed."))
        self.stdout.write(f"Scanned items: {result.scanned_items}")
        self.stdout.write(f"Recipients: {result.recipient_count}")
        self.stdout.write(f"Created notifications: {result.created_count}")
        self.stdout.write(f"Existing notifications refreshed: {result.existing_count}")
