from django.core.management.base import BaseCommand, CommandError

from apps.website_config.demo_blueprints import demo_blueprint_catalog_payload, validate_demo_blueprint_catalog


class Command(BaseCommand):
    help = "List and validate L6 demo website blueprints without writing tenant data."

    def add_arguments(self, parser):
        parser.add_argument("--validate", action="store_true", help="Fail if any blueprint catalog validation problem is found.")

    def handle(self, *args, **options):
        problems = validate_demo_blueprint_catalog()
        if options.get("validate") and problems:
            for problem in problems:
                self.stderr.write(problem)
            raise CommandError(f"Demo blueprint catalog validation failed with {len(problems)} problem(s).")

        self.stdout.write("L6 demo website blueprints")
        for row in demo_blueprint_catalog_payload():
            counts = row["counts"]
            self.stdout.write(
                f"- {row['key']} ({row['institution_type']}): "
                f"{counts['pages']} pages, {counts['notices']} notices, "
                f"{counts['documents']} documents, {counts['gallery_albums']} albums, "
                f"{counts['contact_entries']} contacts, {counts['disclosure_examples']} disclosures"
            )

        if problems:
            self.stdout.write(self.style.WARNING(f"Validation warnings: {len(problems)}"))
            for problem in problems:
                self.stdout.write(self.style.WARNING(f"  - {problem}"))
        else:
            self.stdout.write(self.style.SUCCESS("Blueprint catalog validation passed."))
