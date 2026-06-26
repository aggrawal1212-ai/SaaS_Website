from django.core.management.base import BaseCommand, CommandError

from apps.modules.hierarchy import hierarchy_feature_access_payload, render_hierarchy_access_markdown
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Check tenant hierarchy feature access without mutating data."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant slug to check.")
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
        parser.add_argument("--fail-on-blockers", action="store_true")

    def handle(self, *args, **options):
        try:
            tenant = Tenant.objects.get(slug=options["tenant"])
        except Tenant.DoesNotExist as exc:
            raise CommandError(f"Tenant not found: {options['tenant']}") from exc

        payload = hierarchy_feature_access_payload(tenant)
        if options["format"] == "json":
            import json

            self.stdout.write(json.dumps(payload, indent=2, default=str))
        else:
            self.stdout.write(render_hierarchy_access_markdown(payload))
        if options["fail_on_blockers"] and payload["blockers"]:
            raise CommandError("Hierarchy feature access has blockers.")
