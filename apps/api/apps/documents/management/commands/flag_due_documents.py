from django.core.management.base import BaseCommand

from apps.documents.tasks import flag_due_document_lifecycle


class Command(BaseCommand):
    help = "Flag document assets whose review or expiry date is due."

    def handle(self, *args, **options):
        count = flag_due_document_lifecycle()
        self.stdout.write(self.style.SUCCESS(f"Flagged {count} document asset(s)."))
