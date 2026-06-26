import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.payments.services import platform_billing_overview, seed_subscription_plans, tenant_billing_overview
from apps.tenants.models import Tenant


P10_PART = "P10 Part 1"


def p10_source_readiness_payload():
    root = Path(settings.BASE_DIR).resolve().parents[1]
    required_files = [
        "P10_PART1_BILLING_CONTEXT.md",
        "apps/api/apps/payments/subscription_catalog.py",
        "apps/api/apps/payments/migrations/0002_subscription_billing.py",
        "apps/api/apps/payments/management/commands/p10_billing_check.py",
        "apps/api/tests/production_billing/test_p10_part1_billing_foundation.py",
        "apps/web/src/lib/billing-admin.ts",
        "apps/web/src/app/dashboard/platform/billing/platform-billing-client.tsx",
    ]
    items = []
    missing = []
    for rel_path in required_files:
        exists = (root / rel_path).exists()
        items.append({"path": rel_path, "exists": exists})
        if not exists:
            missing.append(rel_path)
    return {
        "part": P10_PART,
        "summary": {"ready": not missing, "missing_count": len(missing)},
        "groups": [{"key": "files", "items": items}],
        "missing": missing,
    }


def p10_billing_check_payload(*, tenant_slug=None, source_only=False, seed_plans=False):
    source = p10_source_readiness_payload()
    payload = {"part": P10_PART, "source": source}
    if source_only:
        return payload
    if seed_plans:
        payload["seeded_plans"] = len(seed_subscription_plans())
    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            raise CommandError(f"Tenant not found: {tenant_slug}")
        payload["tenant_billing"] = tenant_billing_overview(tenant)
    else:
        payload["platform_billing"] = platform_billing_overview(limit=250)
    return payload


class Command(BaseCommand):
    help = "Run P10 Part 1 billing/subscription source and tenant readiness checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="")
        parser.add_argument("--source-only", action="store_true")
        parser.add_argument("--seed-plans", action="store_true")
        parser.add_argument("--pretty", action="store_true")
        parser.add_argument("--fail-on-blockers", action="store_true")

    def handle(self, *args, **options):
        payload = p10_billing_check_payload(
            tenant_slug=options.get("tenant_slug") or None,
            source_only=options["source_only"],
            seed_plans=options["seed_plans"],
        )
        self.stdout.write(json.dumps(payload, indent=2 if options["pretty"] else None, sort_keys=True))
        source_ready = payload["source"]["summary"]["ready"]
        has_blockers = False
        tenant_payload = payload.get("tenant_billing")
        if tenant_payload:
            has_blockers = bool(tenant_payload.get("blockers"))
        if options["fail_on_blockers"] and (not source_ready or has_blockers):
            raise CommandError("P10 billing check has blockers.")
