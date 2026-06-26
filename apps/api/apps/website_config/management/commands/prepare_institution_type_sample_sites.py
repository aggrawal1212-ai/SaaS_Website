from __future__ import annotations

import json

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.website_config.sample_sites import prepare_institution_type_sample_sites, sample_site_slugs


class Command(BaseCommand):
    help = "Prepare deterministic local sample websites for every supported institution type. Dry-run unless --apply is supplied."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Create/update tenants and apply their complete sample website blueprints.")
        parser.add_argument("--force-update-existing", action="store_true", help="Update existing sample content rather than skipping it.")
        parser.add_argument(
            "--only",
            action="append",
            default=[],
            help="Limit to an institution type, sample slug or blueprint key. Can be supplied more than once.",
        )
        parser.add_argument("--format", choices=["text", "json"], default="text")
        parser.add_argument("--skip-seed-platform", action="store_true", help="Do not run seed_platform first.")

    def handle(self, *args, **options):
        if not options["skip_seed_platform"]:
            call_command("seed_platform", verbosity=0)
        try:
            results = prepare_institution_type_sample_sites(
                apply=options["apply"],
                force_update_existing=options["force_update_existing"],
                only_types=options["only"],
            )
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        payload = [item.as_dict() for item in results]
        if options["format"] == "json":
            self.stdout.write(json.dumps({"applied": options["apply"], "sample_sites": payload}, indent=2, sort_keys=True))
            return

        mode = "APPLY" if options["apply"] else "DRY RUN"
        self.stdout.write(f"Institution-type sample site preparation: {mode}")
        self.stdout.write("")
        for item in results:
            status = "created" if item.created_tenant else "updated" if item.updated_tenant else "planned"
            created_counts = (item.blueprint_result or {}).get("created", {})
            pages = created_counts.get("pages", 0) if isinstance(created_counts, dict) else 0
            self.stdout.write(f"- {item.slug} ({item.institution_type}) — {status}; blueprint={item.blueprint_key}; pages={pages}; public={item.public_path}")
        self.stdout.write("")
        self.stdout.write("E2E_SAMPLE_TENANT_SLUGS=" + ",".join([item.slug for item in results] or sample_site_slugs()))
        if not options["apply"]:
            self.stdout.write(self.style.WARNING("Dry-run only. Re-run with --apply to create/update the local sample tenants."))
        else:
            self.stdout.write(self.style.SUCCESS("Institution-type sample websites prepared."))
