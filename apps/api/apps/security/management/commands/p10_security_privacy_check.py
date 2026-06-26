import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.security.services import configuration_security_report, dependency_scan_summary, platform_security_privacy_overview, seed_privacy_purposes, seed_security_controls, security_closeout_report, tenant_security_privacy_overview
from apps.tenants.models import Tenant


P10_PART = "P10 Part 3"


def p10_security_source_readiness_payload():
    root = Path(settings.BASE_DIR).resolve().parents[1]
    required_files = [
        "P10_PART2_SECURITY_PRIVACY_CONTEXT.md",
        "P10_PART3_SECURITY_CLOSEOUT_CONTEXT.md",
        "apps/api/apps/security/models.py",
        "apps/api/apps/security/middleware.py",
        "apps/api/apps/security/services.py",
        "apps/api/apps/security/views.py",
        "apps/api/apps/security/migrations/0001_initial.py",
        "apps/api/apps/security/migrations/0002_csp_dependency_scans.py",
        "apps/api/apps/security/management/commands/p10_security_privacy_check.py",
        "apps/api/apps/security/management/commands/p10_security_closeout_check.py",
        "apps/api/tests/production_security/test_p10_part2_security_privacy.py",
        "apps/api/tests/production_security/test_p10_part3_security_closeout.py",
        "apps/web/src/lib/security-admin.ts",
        "apps/web/src/app/dashboard/platform/security/platform-security-client.tsx",
        "infra/scripts/production_p10_security_privacy_check.sh",
        "infra/scripts/production_p10_security_closeout_check.sh",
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


def p10_security_privacy_check_payload(*, tenant_slug=None, source_only=False, seed=False):
    source = p10_security_source_readiness_payload()
    payload = {"part": P10_PART, "source": source, "configuration": configuration_security_report(), "dependency_scans": dependency_scan_summary(limit=5)}
    if source_only:
        return payload
    if seed:
        payload["seeded_platform_controls"] = len(seed_security_controls())
    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            raise CommandError(f"Tenant not found: {tenant_slug}")
        if seed:
            payload["seeded_tenant_controls"] = len(seed_security_controls(tenant=tenant))
            payload["seeded_privacy_purposes"] = len(seed_privacy_purposes(tenant=tenant))
        payload["tenant_security"] = tenant_security_privacy_overview(tenant=tenant)
        payload["security_closeout"] = security_closeout_report(tenant=tenant)
    else:
        payload["platform_security"] = platform_security_privacy_overview(limit=250)
        payload["security_closeout"] = security_closeout_report()
    return payload


class Command(BaseCommand):
    help = "Run P10 Part 3 security/privacy closeout checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", dest="tenant_slug", default="")
        parser.add_argument("--source-only", action="store_true")
        parser.add_argument("--seed", action="store_true")
        parser.add_argument("--pretty", action="store_true")
        parser.add_argument("--fail-on-blockers", action="store_true")

    def handle(self, *args, **options):
        payload = p10_security_privacy_check_payload(
            tenant_slug=options.get("tenant_slug") or None,
            source_only=options["source_only"],
            seed=options["seed"],
        )
        self.stdout.write(json.dumps(payload, indent=2 if options["pretty"] else None, sort_keys=True))
        source_ready = payload["source"]["summary"]["ready"]
        config_blockers = bool(payload.get("configuration", {}).get("blockers"))
        tenant_payload = payload.get("tenant_security")
        tenant_blockers = bool(tenant_payload and tenant_payload.get("blockers"))
        closeout_blockers = bool(payload.get("security_closeout", {}).get("blockers"))
        if options["fail_on_blockers"] and (not source_ready or config_blockers or tenant_blockers or closeout_blockers):
            raise CommandError("P10 security/privacy check has blockers.")
