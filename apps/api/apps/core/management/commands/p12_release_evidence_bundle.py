from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.core.release_evidence import (
    build_release_evidence_bundle,
    release_evidence_payload,
    release_evidence_source_status,
)


class Command(BaseCommand):
    help = "Generate or validate the P12 release evidence bundle and sign-off checklist."

    def add_arguments(self, parser):
        parser.add_argument("--source-only", action="store_true", help="Only validate release-evidence source files and CI markers.")
        parser.add_argument("--payload-only", action="store_true", help="Print the release evidence JSON payload without writing files.")
        parser.add_argument("--output-dir", default="", help="Directory where release evidence files should be written.")
        parser.add_argument("--release-id", default="", help="Release identifier to record in the evidence bundle.")
        parser.add_argument("--artifact-tag", default="", help="Immutable backend/frontend artifact tag.")
        parser.add_argument("--environment", default="", help="Target environment label.")
        parser.add_argument("--no-zip", action="store_true", help="Write evidence files without creating the ZIP archive.")
        parser.add_argument("--strict", action="store_true", help="Treat strict/manual critical release gates as blockers in the payload.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero when blockers are present.")

    def handle(self, *args, **options):
        if options.get("source_only"):
            payload = release_evidence_source_status()
        elif options.get("payload_only"):
            payload = release_evidence_payload(
                strict=options.get("strict"),
                release_id=options.get("release_id") or "",
                artifact_tag=options.get("artifact_tag") or "",
                environment=options.get("environment") or "",
            )
        else:
            output_dir = Path(options["output_dir"]) if options.get("output_dir") else None
            payload = build_release_evidence_bundle(
                output_dir=output_dir,
                strict=options.get("strict"),
                release_id=options.get("release_id") or "",
                artifact_tag=options.get("artifact_tag") or "",
                environment=options.get("environment") or "",
                create_zip=not options.get("no_zip"),
            )

        body = json.dumps(payload, indent=2 if options.get("pretty") else None, sort_keys=True, default=str)
        self.stdout.write(body)

        if payload.get("blockers") and options.get("fail_on_blockers"):
            raise CommandError("P12 release evidence check has blockers.")
