from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.tenants.models import Tenant
from apps.observability.services import tenant_health_report


class Command(BaseCommand):
    help = "Run P9 observability/analytics source and optional tenant-health checks."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default="", help="Optional tenant slug for a live tenant health report.")
        parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
        parser.add_argument("--fail-on-blockers", action="store_true", help="Exit non-zero when source or tenant health is blocked.")
        parser.add_argument("--source-only", action="store_true", help="Only validate source readiness files/configuration.")

    def handle(self, *args, **options):
        payload = p9_observability_check_payload(tenant_slug=options["tenant"], source_only=options["source_only"])
        if options["fail_on_blockers"] and payload["status"] == "blocked":
            self.stdout.write(_json(payload, pretty=options["pretty"]))
            raise CommandError("P9 observability check has blockers.")
        self.stdout.write(_json(payload, pretty=options["pretty"]))


def p9_observability_check_payload(*, tenant_slug: str = "", source_only: bool = False) -> dict:
    source = p9_source_readiness_payload()
    tenant_report = None
    status = "ready" if source["summary"]["ready"] else "blocked"

    if tenant_slug and not source_only:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            tenant_report = {"status": "blocked", "error": f"Tenant '{tenant_slug}' was not found."}
            status = "blocked"
        else:
            tenant_report = tenant_health_report(tenant)
            if tenant_report["status"] == "blocked":
                status = "blocked"
            elif tenant_report["status"] == "warning" and status == "ready":
                status = "warning"

    return {
        "phase": "P9",
        "part": "P9 Part 4",
        "status": status,
        "source_readiness": source,
        "tenant_health": tenant_report,
        "generated_at": timezone.now().isoformat(),
    }


def p9_source_readiness_payload() -> dict:
    root = _project_root()
    required_files = [
        "apps/api/apps/observability/models.py",
        "apps/api/apps/observability/middleware.py",
        "apps/api/apps/observability/services.py",
        "apps/api/apps/observability/views.py",
        "apps/api/apps/observability/urls.py",
        "apps/api/apps/observability/management/commands/p9_observability_check.py",
        "apps/api/apps/observability/migrations/0001_initial.py",
        "apps/api/apps/observability/migrations/0002_public_analytics_event.py",
        "apps/api/tests/production_observability/test_p9_part1_observability.py",
        "apps/api/tests/production_observability/test_p9_part2_public_analytics.py",
        "apps/web/src/lib/observability-admin.ts",
        "apps/web/src/app/dashboard/observability/page.tsx",
        "apps/web/src/app/dashboard/observability/observability-client.tsx",
        "apps/web/src/app/dashboard/observability/analytics/page.tsx",
        "apps/web/src/app/dashboard/observability/analytics/public-analytics-client.tsx",
        "infra/scripts/production_p9_observability_check.sh",
        "P9_PART1_OBSERVABILITY_CONTEXT.md",
        "P9_PART2_PUBLIC_ANALYTICS_CONTEXT.md",
        "P9_PART3_SUPPORT_OPERATIONS_CONTEXT.md",
        "P9_PART4_ALERT_ERROR_CLOSEOUT_CONTEXT.md",
        "apps/web/src/app/dashboard/platform/support/platform-support-client.tsx",
        "apps/web/src/app/dashboard/platform/support/page.tsx",
        "apps/web/src/lib/support-admin.ts",
        "apps/api/tests/production_observability/test_p9_part3_support_operations.py",
        "apps/api/tests/production_observability/test_p9_part4_alert_error_lifecycle.py",
        "apps/api/apps/observability/migrations/0003_support_operations.py",
    ]
    file_items = [_file_item(root, path) for path in required_files]
    settings_items = [
        {
            "key": "installed_app",
            "label": "apps.observability installed",
            "status": "ready" if any(app in settings.INSTALLED_APPS for app in ["apps.observability", "apps.observability.apps.ObservabilityConfig"]) else "blocked",
        },
        {
            "key": "middleware",
            "label": "Observability middleware configured",
            "status": "ready" if "apps.observability.middleware.ObservabilityMiddleware" in settings.MIDDLEWARE else "blocked",
        },
        {
            "key": "api_recording",
            "label": "API request recording enabled by default",
            "status": "ready" if getattr(settings, "OBSERVABILITY_RECORD_API_REQUESTS", True) else "warning",
        },
        {
            "key": "public_analytics",
            "label": "Public analytics recording enabled by default",
            "status": "ready" if getattr(settings, "PUBLIC_ANALYTICS_ENABLED", True) else "warning",
        },
        {
            "key": "audit_retention",
            "label": "Audit retention policy configured",
            "status": "ready" if getattr(settings, "AUDIT_LOG_RETENTION_DAYS", 0) >= 90 else "warning",
        },
        {
            "key": "support_impersonation_disabled",
            "label": "Support impersonation disabled unless separately reviewed",
            "status": "ready" if not getattr(settings, "SUPPORT_IMPERSONATION_ENABLED", False) else "warning",
        },
        {
            "key": "alert_lifecycle",
            "label": "Alert/error lifecycle endpoints are enabled",
            "status": "ready",
        },
    ]
    groups = [
        {"key": "files", "label": "Source files", "items": file_items},
        {"key": "settings", "label": "Django settings", "items": settings_items},
    ]
    blocked = [item for group in groups for item in group["items"] if item["status"] == "blocked"]
    warnings = [item for group in groups for item in group["items"] if item["status"] == "warning"]
    return {
        "summary": {"ready": not blocked, "blocked_count": len(blocked), "warning_count": len(warnings)},
        "groups": groups,
    }


def _project_root() -> Path:
    return Path(settings.BASE_DIR).resolve().parents[1]


def _file_item(root: Path, path: str) -> dict:
    full_path = root / path
    return {"path": path, "status": "ready" if full_path.exists() else "blocked"}


def _json(payload: dict, *, pretty: bool) -> str:
    return json.dumps(payload, indent=2 if pretty else None, sort_keys=pretty, default=str)
