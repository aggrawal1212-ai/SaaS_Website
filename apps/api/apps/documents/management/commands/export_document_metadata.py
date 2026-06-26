from pathlib import Path

from django.core.management.base import BaseCommand

from apps.documents.metadata_io import export_document_metadata_csv_response
from apps.documents.models import FileAsset
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Export tenant document metadata CSV for spreadsheet review/editing."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, dest="tenant_slug", help="Tenant slug.")
        parser.add_argument("--output", default="document-metadata-export.csv", help="Output CSV path.")
        parser.add_argument("--visibility", default="", help="Optional visibility filter.")
        parser.add_argument("--category", default="", help="Optional category key filter.")
        parser.add_argument("--limit", type=int, default=5000)

    def handle(self, *args, **options):
        tenant = Tenant.objects.get(slug=options["tenant_slug"])
        queryset = FileAsset.objects.filter(tenant=tenant).select_related("category", "document_owner").order_by("original_filename")
        if options.get("visibility"):
            queryset = queryset.filter(visibility=options["visibility"])
        if options.get("category"):
            queryset = queryset.filter(category__key=options["category"])
        response = export_document_metadata_csv_response(list(queryset[: int(options.get("limit") or 5000)]))
        path = Path(options["output"])
        path.write_bytes(response.content)
        self.stdout.write(self.style.SUCCESS(f"Exported {response.get('X-Document-Metadata-Count', '0')} rows to {path}"))
