from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.documents.metadata_io import import_document_metadata_csv
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Bulk import document metadata from a CSV exported by the document manager."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", help="Path to metadata CSV file.")
        parser.add_argument("--tenant", required=True, dest="tenant_slug", help="Tenant slug.")
        parser.add_argument("--actor-email", default="", help="Optional user email recorded as actor.")
        parser.add_argument("--dry-run", action="store_true", help="Validate without saving changes.")
        parser.add_argument("--force", action="store_true", help="Apply rows even when updated_at conflict protection detects stale spreadsheet edits.")

    def handle(self, *args, **options):
        path = Path(options["csv_path"])
        if not path.exists():
            raise CommandError(f"CSV file not found: {path}")
        tenant = Tenant.objects.get(slug=options["tenant_slug"])
        actor = None
        if options.get("actor_email"):
            actor = User.objects.filter(email=options["actor_email"]).first()
        result = import_document_metadata_csv(
            tenant=tenant,
            actor=actor,
            content=path.read_bytes(),
            dry_run=bool(options.get("dry_run")),
            force=bool(options.get("force")),
        ).as_dict()
        self.stdout.write(self.style.SUCCESS(str(result)))
