from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.tenants.models import Tenant
from apps.website_config.sample_guidance import mark_sample_content_group_reviewed, sample_website_acceptance


class Command(BaseCommand):
    help = "Mark generated sample website content markers as reviewed for a tenant. This does not create ERP/admission workflow records."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant slug")
        parser.add_argument(
            "--group",
            default="all",
            choices=["pages", "homepage_sections", "documents", "gallery", "all"],
            help="Sample content group to mark reviewed.",
        )
        parser.add_argument("--reason", default="", help="Review note stored in sample metadata.")
        parser.add_argument("--format", choices=["text", "json"], default="text")
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Actually mark records reviewed. Without this flag the command only prints current acceptance status.",
        )

    def handle(self, *args, **options):
        tenant = Tenant.objects.filter(slug=options["tenant"]).first()
        if tenant is None:
            raise CommandError(f"Tenant not found: {options['tenant']}")

        if options["apply"]:
            payload = mark_sample_content_group_reviewed(
                tenant,
                group_key=options["group"],
                reason=options.get("reason") or "Sample content manually reviewed from local management command.",
            )
        else:
            payload = {
                "tenant": tenant.slug,
                "dry_run": True,
                "group_key": options["group"],
                "detail": "No records were changed. Add --apply to mark sample markers reviewed.",
                "acceptance": sample_website_acceptance(tenant),
            }

        if options["format"] == "json":
            self.stdout.write(json.dumps(payload, indent=2, sort_keys=True, default=str))
            return

        acceptance = payload.get("acceptance", {})
        guidance = acceptance.get("guidance", {})
        self.stdout.write(f"Tenant: {tenant.slug}")
        self.stdout.write(f"Status: {acceptance.get('status')}")
        self.stdout.write(f"Passed: {acceptance.get('passed')}")
        self.stdout.write(f"Open sample markers: {guidance.get('open_sample_marker_count', 0)}")
        if options["apply"]:
            self.stdout.write(f"Updated: {payload.get('updated', {})}")
        else:
            self.stdout.write("Dry-run only. Add --apply to update sample markers.")
