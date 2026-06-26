from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.tenants.models import Tenant
from apps.tenants.onboarding import build_tenant_onboarding_handoff, platform_activation_request_overview, platform_onboarding_overview


REQUIRED_SOURCE_FILES = [
    "P11_PART1_ONBOARDING_CONTEXT.md",
    "P11_PART2_TENANT_WELCOME_CONTEXT.md",
    "P11_PART3_ACTIVATION_REQUEST_CONTEXT.md",
    "apps/api/apps/tenants/onboarding.py",
    "apps/api/apps/tenants/models.py",
    "apps/api/apps/tenants/serializers.py",
    "apps/api/apps/tenants/views.py",
    "apps/api/apps/tenants/urls.py",
    "apps/api/apps/tenants/migrations/0003_onboarding_profile.py",
    "apps/api/apps/tenants/migrations/0004_activation_request.py",
    "apps/api/apps/tenants/management/commands/p11_onboarding_check.py",
    "apps/api/tests/production_onboarding/test_p11_part1_onboarding_activation.py",
    "apps/api/tests/production_onboarding/test_p11_part2_tenant_welcome.py",
    "apps/api/tests/production_onboarding/test_p11_part3_activation_requests.py",
    "apps/web/src/lib/platform-admin.ts",
    "apps/web/src/lib/onboarding.ts",
    "apps/web/src/lib/activation-request.ts",
    "apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx",
    "apps/web/src/app/dashboard/welcome/page.tsx",
    "apps/web/src/app/dashboard/welcome/welcome-client.tsx",
    "apps/web/src/app/dashboard/dashboard-client.tsx",
    "apps/web/src/app/activation-request/page.tsx",
    "apps/web/src/app/activation-request/activation-request-client.tsx",
]


class Command(BaseCommand):
    help = "Run P11 onboarding/handoff source and tenant-readiness checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", help="Tenant slug for a tenant-specific onboarding handoff report.")
        parser.add_argument("--source-only", action="store_true", help="Only check expected source files.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero when blockers are present.")

    def handle(self, *args, **options):
        payload = {"phase": "P11 Part 3", "source": _source_readiness()}
        blockers = list(payload["source"].get("blockers", []))
        if not options["source_only"]:
            tenant_slug = options.get("tenant")
            if tenant_slug:
                tenant = Tenant.objects.filter(slug=tenant_slug).first()
                if tenant is None:
                    raise CommandError(f"Tenant '{tenant_slug}' was not found.")
                handoff = build_tenant_onboarding_handoff(tenant)
                payload["tenant_handoff"] = handoff
                if handoff.get("handoff_status") == "blocked":
                    blockers.append("Tenant onboarding handoff is blocked.")
                if handoff.get("launch", {}).get("blockers"):
                    blockers.extend(handoff["launch"]["blockers"])
            else:
                payload["platform_onboarding"] = platform_onboarding_overview(limit=100)
                payload["activation_requests"] = platform_activation_request_overview(limit=100)
        payload["status"] = "blocked" if blockers else "ready"
        payload["blockers"] = blockers
        self.stdout.write(json.dumps(payload, indent=2 if options["pretty"] else None, default=str))
        if blockers and options["fail_on_blockers"]:
            raise CommandError("P11 onboarding check has blockers.")


def _source_readiness():
    root = Path(__file__).resolve().parents[6]
    missing = [path for path in REQUIRED_SOURCE_FILES if not (root / path).exists()]
    return {
        "status": "ready" if not missing else "blocked",
        "required_files": REQUIRED_SOURCE_FILES,
        "missing_files": missing,
        "blockers": [f"Missing required source file: {path}" for path in missing],
    }
