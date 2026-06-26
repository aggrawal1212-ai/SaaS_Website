from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.tenants.models import Tenant
from apps.website_config.demo_blueprint_generator import apply_demo_blueprint_to_tenant
from apps.website_config.demo_blueprints import demo_blueprint_catalog_payload, get_demo_blueprint, recommended_demo_blueprint_key


class Command(BaseCommand):
    help = "Apply an L6 complete sample website blueprint to a tenant. Dry-run by default; pass --apply to write."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant slug to receive the sample website content.")
        parser.add_argument("--blueprint", help="Blueprint key. Defaults to the tenant institution-type recommendation.")
        parser.add_argument("--apply", action="store_true", help="Write editable sample content. Without this flag, only a dry-run plan is returned.")
        parser.add_argument("--force-update-existing", action="store_true", help="Update existing matching sample records instead of preserving them.")
        parser.add_argument(
            "--use-blueprint-identity",
            action="store_true",
            help="Use the blueprint's sample institution name instead of the tenant name in generated content.",
        )
        parser.add_argument("--format", choices=["markdown", "json"], default="markdown")

    def handle(self, *args, **options):
        tenant = Tenant.objects.filter(slug=options["tenant"]).first()
        if tenant is None:
            raise CommandError(f"Tenant not found: {options['tenant']}")

        blueprint_key = options.get("blueprint") or recommended_demo_blueprint_key(tenant.institution_type)
        known_keys = {row["key"] for row in demo_blueprint_catalog_payload()}
        if blueprint_key not in known_keys:
            raise CommandError(f"Unknown demo blueprint: {blueprint_key}. Known: {', '.join(sorted(known_keys))}")

        result = apply_demo_blueprint_to_tenant(
            tenant,
            blueprint_key,
            dry_run=not options["apply"],
            force_update_existing=options["force_update_existing"],
            use_tenant_identity=not options["use_blueprint_identity"],
        )
        payload = result.as_dict()
        if options["format"] == "json":
            self.stdout.write(json.dumps(payload, indent=2, default=str))
            return
        self.stdout.write(_render_markdown(payload, get_demo_blueprint(blueprint_key).summary_payload()))


def _render_markdown(result: dict, blueprint_summary: dict) -> str:
    lines = [
        "# Demo Blueprint Apply Report",
        "",
        f"Tenant: `{result['tenant_slug']}`",
        f"Blueprint: `{result['blueprint_key']}` — {blueprint_summary['label']}",
        f"Dry run: `{result['dry_run']}`",
        f"Force update existing: `{result['force_update_existing']}`",
        f"Use tenant identity: `{result['use_tenant_identity']}`",
        f"Public preview: `{result['public_preview_url']}`",
        "",
        "## Counts",
        "",
        "| Area | Created/planned | Updated | Skipped |",
        "| --- | ---: | ---: | ---: |",
    ]
    keys = sorted(set(result["created"]) | set(result["updated"]) | set(result["skipped"]))
    for key in keys:
        lines.append(
            f"| {key} | {result['created'].get(key, 0)} | {result['updated'].get(key, 0)} | {result['skipped'].get(key, 0)} |"
        )
    if result["warnings"]:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in result["warnings"])
    if result["dry_run"]:
        lines.extend(["", "Run again with `--apply` to create editable sample website records."])
    return "\n".join(lines) + "\n"
