from django.core.management.base import BaseCommand, CommandError

from apps.documents.models import DirectUploadProviderEventLog
from apps.documents.provider_event_logs import replay_provider_event_log


class Command(BaseCommand):
    help = "Replay one failed/received direct-upload provider event log."

    def add_arguments(self, parser):
        parser.add_argument("event_log_id")

    def handle(self, *args, **options):
        log = DirectUploadProviderEventLog.objects.filter(pk=options["event_log_id"]).first()
        if log is None:
            raise CommandError("Provider event log not found.")
        result = replay_provider_event_log(log=log)
        self.stdout.write(self.style.SUCCESS(str(result)))
