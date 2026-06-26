import json

from django.core.management.base import BaseCommand

from apps.documents.storage_health import media_storage_health_payload


class Command(BaseCommand):
    help = "Print media storage, delivery, signed URL, and direct-upload health payload."

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(media_storage_health_payload(), indent=2, sort_keys=True, default=str))
