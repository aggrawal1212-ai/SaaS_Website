import json

from django.core.management.base import BaseCommand, CommandError

from apps.documents.maintenance import media_maintenance_payload, run_media_maintenance_action
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Inspect or repair media storage, derivative metadata, and public delivery state."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", help="Limit maintenance to one tenant slug.")
        parser.add_argument(
            "--action",
            choices=["inspect_storage", "queue_derivatives", "generate_derivatives", "repair_metadata"],
            default="inspect_storage",
        )
        parser.add_argument("--fix", action="store_true", help="Persist repair actions where supported.")
        parser.add_argument("--force", action="store_true", help="Force queue/regeneration where supported.")
        parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    def handle(self, *args, **options):
        tenant = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
            if tenant is None:
                raise CommandError(f"Tenant not found: {options['tenant_slug']}")
        result = run_media_maintenance_action(
            options["action"],
            tenant=tenant,
            force=options.get("force", False),
            fix=options.get("fix", False),
        )
        payload = {"result": result, "maintenance": media_maintenance_payload(tenant=tenant)}
        if options.get("json"):
            self.stdout.write(json.dumps(payload, indent=2, default=str))
            return
        self.stdout.write(self.style.SUCCESS(f"Media maintenance action completed: {options['action']}"))
        self.stdout.write(json.dumps(payload, indent=2, default=str))
