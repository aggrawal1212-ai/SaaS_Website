from django.core.management.base import BaseCommand

from apps.documents.storage_lifecycle import apply_storage_lifecycle_policy, storage_lifecycle_policy_payload


class Command(BaseCommand):
    help = "Print or apply cloud media storage lifecycle policy rules."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Apply the lifecycle policy instead of dry-run output.")
        parser.add_argument("--json", action="store_true", help="Print a Python/JSON-like payload.")

    def handle(self, *args, **options):
        if options["apply"]:
            result = apply_storage_lifecycle_policy(force=True)
        else:
            result = {"applied": False, "dry_run": True, "policy": storage_lifecycle_policy_payload()}
        self.stdout.write(str(result))
