from django.core.management.base import BaseCommand

from apps.documents.tasks import send_document_review_reminders_scheduled


class Command(BaseCommand):
    help = "Create idempotent document owner review/expiry reminder notifications."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="", help="Optional tenant slug.")
        parser.add_argument("--window-days", type=int, default=None, help="Reminder window in days.")
        parser.add_argument("--dry-run", action="store_true", help="Show impacted documents without creating notifications.")

    def handle(self, *args, **options):
        result = send_document_review_reminders_scheduled(
            tenant_slug=options.get("tenant_slug") or None,
            window_days=options.get("window_days"),
            dry_run=bool(options.get("dry_run")),
        )
        self.stdout.write(self.style.SUCCESS(str(result)))
