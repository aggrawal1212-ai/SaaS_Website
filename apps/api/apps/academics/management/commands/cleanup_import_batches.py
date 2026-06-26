from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.academics.import_retention import ImportBatchCleanupPolicy, cleanup_preview_import_batches


class Command(BaseCommand):
    help = "Clean old master-data import batch reports with a dry-run default."

    def add_arguments(self, parser):
        parser.add_argument("--older-than-days", type=int, default=30, help="Select batches older than this many days. Default: 30.")
        parser.add_argument("--tenant-slug", default="", help="Limit cleanup to one institution slug.")
        parser.add_argument("--mode", choices=["preview", "import", "all"], default="preview", help="Batch mode to consider. Default: preview.")
        parser.add_argument("--status", choices=["completed", "failed", "all"], default="all", help="Batch status to consider. Default: all.")
        parser.add_argument("--include-committed", action="store_true", help="Allow committed import batches to be selected. Not recommended for routine cleanup.")
        parser.add_argument("--delete", action="store_true", help="Actually delete selected batches. Without this flag the command is a dry run.")
        parser.add_argument("--json", action="store_true", help="Print the result payload as JSON.")

    def handle(self, *args, **options):
        if options["older_than_days"] < 0:
            raise CommandError("--older-than-days must be zero or greater.")
        policy = ImportBatchCleanupPolicy(
            older_than_days=options["older_than_days"],
            mode=options["mode"],
            status=options["status"],
            tenant_slug=options["tenant_slug"],
            include_committed=options["include_committed"],
        )
        result = cleanup_preview_import_batches(policy, execute=options["delete"])
        if options["json"]:
            self.stdout.write(json.dumps(result, indent=2, sort_keys=True))
            return
        verb = "Deleted" if options["delete"] else "Dry run selected"
        self.stdout.write(f"{verb} {result['selected_count']} old import batch(es); deleted={result['deleted_count']}.")
        self.stdout.write(f"Cutoff: {result['cutoff']}")
        if not options["delete"]:
            self.stdout.write("No records were deleted. Re-run with --delete to execute the cleanup.")
