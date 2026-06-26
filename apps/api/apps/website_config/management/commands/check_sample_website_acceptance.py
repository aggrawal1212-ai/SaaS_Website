from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.tenants.models import Tenant
from apps.website_config.sample_guidance import sample_website_acceptance


class Command(BaseCommand):
    help = "Read-only local acceptance check for tenants generated from L6 demo sample websites."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant slug to inspect, e.g. demo")
        parser.add_argument("--format", choices=["text", "json"], default="text")
        parser.add_argument(
            "--fail-on-open-sample",
            action="store_true",
            help="Exit with code 1 when tracked sample markers still need replacement/review.",
        )

    def handle(self, *args, **options):
        slug = options["tenant"]
        try:
            tenant = Tenant.objects.get(slug=slug)
        except Tenant.DoesNotExist as exc:
            raise CommandError(f"Tenant not found: {slug}") from exc

        payload = sample_website_acceptance(tenant)
        if options["format"] == "json":
            self.stdout.write(json.dumps(payload, indent=2, default=str))
        else:
            self.stdout.write(f"Tenant: {payload['tenant']}")
            self.stdout.write(f"Status: {payload['status']}")
            self.stdout.write(payload["summary"])
            guidance = payload.get("guidance") or {}
            if guidance.get("is_sample_site"):
                self.stdout.write(f"Blueprint: {guidance.get('blueprint_label')} ({guidance.get('blueprint_key')})")
                self.stdout.write(f"Open sample markers: {guidance.get('open_sample_marker_count', 0)}")
                for group in guidance.get("action_groups", []):
                    self.stdout.write(
                        f"- {group['title']}: {group.get('open_count', 0)}/{group.get('total_count', 0)} open · {group['action_url']}"
                    )

        if options["fail_on_open_sample"] and payload["status"] == "sample_review_required":
            raise CommandError(payload["summary"])
