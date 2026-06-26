from django.core.management.base import BaseCommand

from apps.documents.audit_delivery import scheduled_media_audit_report_delivery


class Command(BaseCommand):
    help = "Create/send scheduled media audit-report deliveries."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="")
        parser.add_argument("--days", dest="period_days", type=int, default=None)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        result = scheduled_media_audit_report_delivery(
            tenant_slug=options.get("tenant_slug") or None,
            period_days=options.get("period_days"),
            dry_run=options.get("dry_run", False),
        )
        self.stdout.write(self.style.SUCCESS(str(result)))
