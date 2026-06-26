import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.tenants.models import Tenant
from apps.website_config.launch_closeout import p8_launch_closeout_payload


class Command(BaseCommand):
    help = "Print P8 launch/domain/SEO/public-operations closeout readiness checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="", help="Optional tenant slug for a single tenant launch gate.")
        parser.add_argument(
            "--skip-tenant-data",
            action="store_true",
            help="Check only source/repository closeout surfaces, not tenant launch readiness.",
        )
        parser.add_argument(
            "--include-onboarding",
            action="store_true",
            help="When no --tenant is supplied, include onboarding tenants as well as active tenants.",
        )
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--output", default="", help="Optional path to write the JSON payload.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero if closeout blockers are present.")

    def handle(self, *args, **options):
        tenant = None
        queryset = None
        if options.get("tenant_slug"):
            tenant = Tenant.objects.filter(slug=options["tenant_slug"]).first()
            if tenant is None:
                raise CommandError("Tenant not found.")
        elif not options.get("skip_tenant_data"):
            statuses = [Tenant.Status.ACTIVE]
            if options.get("include_onboarding"):
                statuses.append(Tenant.Status.ONBOARDING)
            queryset = Tenant.objects.filter(status__in=statuses).order_by("slug")

        payload = p8_launch_closeout_payload(
            tenant=tenant,
            include_tenants=not options.get("skip_tenant_data"),
            tenant_queryset=queryset,
        )
        body = json.dumps(payload, indent=2 if options.get("pretty") else None, default=str)
        if options.get("output"):
            output_path = Path(options["output"])
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(body + "\n", encoding="utf-8")
            self.stdout.write(f"P8 closeout payload written to {output_path}")
        else:
            self.stdout.write(body)
        if options.get("fail_on_blockers") and payload.get("status") == "blocked":
            raise CommandError(f"P8 closeout blocked by {payload.get('summary', {}).get('blocker_count', 0)} item(s).")
