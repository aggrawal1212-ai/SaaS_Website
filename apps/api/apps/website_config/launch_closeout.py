"""P8 launch/domain/SEO/public-operations closeout checks.

This module is read-only and deterministic. It combines repository/source checks
with optional tenant data checks so local developers, CI, and staging operators
can decide whether Phase P8 is complete enough to proceed to observability and
post-launch operations.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from django.conf import settings
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone

from apps.tenants.domain_management import ensure_subdomain_fallback
from apps.tenants.models import Tenant, TenantDomain

EXPECTED_P8_CONTEXT_DOCS = [
    "P8_PART1_DOMAIN_LAUNCH_CONTEXT.md",
    "P8_PART2_PUBLIC_URLS_SEO_CONTEXT.md",
    "P8_PART3_PUBLIC_OPERATIONS_CONTEXT.md",
    "P8_PART4_LAUNCH_CLOSEOUT_CONTEXT.md",
]

EXPECTED_BACKEND_FILES = [
    "apps/api/apps/tenants/domain_management.py",
    "apps/api/apps/tenants/migrations/0002_domain_launch_fields.py",
    "apps/api/apps/public_site/public_urls.py",
    "apps/api/apps/public_site/seo.py",
    "apps/api/apps/website_config/launch_closeout.py",
    "apps/api/apps/website_config/services.py",
    "apps/api/apps/website_config/views.py",
    "apps/api/apps/website_config/urls.py",
]

EXPECTED_FRONTEND_FILES = [
    "apps/web/src/middleware.ts",
    "apps/web/src/lib/public-site.ts",
    "apps/web/src/lib/public-metadata.ts",
    "apps/web/src/lib/public-seo-files.ts",
    "apps/web/src/lib/site-settings.ts",
    "apps/web/src/lib/website-admin.ts",
    "apps/web/src/app/dashboard/site-settings/site-settings-client.tsx",
    "apps/web/src/app/dashboard/website/launch/launch-center-client.tsx",
    "apps/web/src/app/[tenantSlug]/robots.txt/route.ts",
    "apps/web/src/app/[tenantSlug]/sitemap.xml/route.ts",
]

EXPECTED_TEST_FILES = [
    "apps/api/tests/tenant_isolation/test_domain_management.py",
    "apps/api/tests/production_launch/test_p8_part2_public_urls.py",
    "apps/api/tests/production_launch/test_p8_part3_public_operations.py",
    "apps/api/tests/production_launch/test_p8_part4_launch_closeout.py",
]

EXPECTED_COMMAND_FILES = [
    "apps/api/apps/website_config/management/commands/p8_launch_closeout_check.py",
]

EXPECTED_SCRIPT_FILES = [
    "infra/scripts/production_p8_launch_check.sh",
]

EXPECTED_ENDPOINT_NAMES = [
    "tenant-domains",
    "tenant-domain-detail",
    "tenant-domain-verify",
    "public-resolve-host",
    "public-robots-txt",
    "public-sitemap-xml",
    "website-launch-center",
    "website-launch-action",
    "website-public-operations",
]

EXPECTED_SETTINGS = [
    "PLATFORM_BASE_DOMAIN",
    "FRONTEND_BASE_URL",
    "DOMAIN_CNAME_TARGET",
    "DOMAIN_TXT_RECORD_PREFIX",
    "DOMAIN_VERIFICATION_ALLOW_OBSERVED_VALUES",
    "DOMAIN_SSL_PROVIDER",
]


class P8CloseoutTenantError(RuntimeError):
    """Raised when a requested tenant cannot be resolved for closeout checks."""


def p8_launch_closeout_payload(
    *,
    tenant: Tenant | None = None,
    include_tenants: bool = True,
    tenant_queryset: Iterable[Tenant] | None = None,
) -> dict[str, Any]:
    """Return the complete P8 closeout payload.

    ``tenant`` limits the report to one institution. Without a tenant, active
    tenants are checked by default so the command is useful as a CI/staging gate.
    The source/repository portion is always checked.
    """

    generated_at = timezone.now()
    source = p8_source_readiness_payload()
    tenant_reports: list[dict[str, Any]] = []
    if tenant is not None:
        tenant_reports = [p8_tenant_launch_report(tenant)]
    elif include_tenants:
        tenants = tenant_queryset if tenant_queryset is not None else Tenant.objects.filter(status=Tenant.Status.ACTIVE).order_by("slug")
        tenant_reports = [p8_tenant_launch_report(row) for row in tenants]

    blockers: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    blockers.extend(_source_blockers(source))
    warnings.extend(_source_warnings(source))

    for report in tenant_reports:
        tenant_slug = report.get("tenant", {}).get("slug", "")
        for row in report.get("blockers", []):
            blockers.append({"key": f"tenant:{tenant_slug}:{row.get('key')}", "label": row.get("title") or row.get("label") or row.get("detail") or "Tenant launch blocker", "tenant": tenant_slug, "action_url": row.get("action_url", "")})
        for row in report.get("warnings", []):
            warnings.append({"key": f"tenant:{tenant_slug}:{row.get('key')}", "label": row.get("title") or row.get("label") or row.get("detail") or "Tenant launch warning", "tenant": tenant_slug, "action_url": row.get("action_url", "")})

    status = "ready"
    if blockers:
        status = "blocked"
    elif warnings:
        status = "warning"

    tenant_blocked = sum(1 for report in tenant_reports if report.get("status") == "blocked")
    tenant_warning = sum(1 for report in tenant_reports if report.get("status") == "warning")
    return {
        "phase": "P8",
        "part": "P8 Part 4",
        "generated_at": generated_at.isoformat(),
        "tenant": tenant.slug if tenant else None,
        "status": status,
        "summary": {
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
            "source_ready": source.get("summary", {}).get("ready", False),
            "tenant_count": len(tenant_reports),
            "tenant_ready_count": sum(1 for report in tenant_reports if report.get("status") == "ready"),
            "tenant_warning_count": tenant_warning,
            "tenant_blocked_count": tenant_blocked,
        },
        "blockers": blockers,
        "warnings": warnings,
        "source_readiness": source,
        "tenant_reports": tenant_reports,
        "recommended_commands": _recommended_commands(tenant_slug=tenant.slug if tenant else None),
    }


def p8_tenant_launch_report(tenant: Tenant) -> dict[str, Any]:
    """Return the tenant-specific P8 launch gate without mutating launch state."""

    from apps.public_site.seo import public_seo_status
    from apps.website_config.services import public_operations_readiness, website_launch_center_payload

    ensure_subdomain_fallback(tenant)
    launch_center = website_launch_center_payload(tenant)
    operations = public_operations_readiness(tenant)
    seo = public_seo_status(tenant)
    domains = list(TenantDomain.objects.filter(tenant=tenant).order_by("-is_primary", "domain_type", "domain"))
    domain_rows = [_domain_row(domain) for domain in domains]

    next_actions = list(launch_center.get("next_actions") or [])
    blockers = [item for item in next_actions if item.get("severity") == "critical"]
    warnings = [item for item in next_actions if item.get("severity") != "critical"]

    primary_domain = next((domain for domain in domains if domain.is_primary), None)
    if not primary_domain:
        blockers.append({
            "key": "domain-primary-missing",
            "title": "No primary launch domain is selected",
            "detail": "Each tenant needs either the automatic subdomain or a verified custom domain as primary.",
            "action_url": "/dashboard/site-settings",
            "severity": "critical",
        })
    elif primary_domain.verification_status != TenantDomain.VerificationStatus.VERIFIED:
        blockers.append({
            "key": "domain-primary-unverified",
            "title": "Primary launch domain is not verified",
            "detail": f"{primary_domain.domain} is {primary_domain.verification_status}.",
            "action_url": "/dashboard/site-settings",
            "severity": "critical",
        })

    if not seo.get("robots_available"):
        blockers.append({
            "key": "seo-robots-unavailable",
            "title": "robots.txt is unavailable",
            "detail": "The public robots.txt route must be available before launch.",
            "action_url": "/dashboard/website/launch",
            "severity": "critical",
        })
    if not seo.get("sitemap_available"):
        blockers.append({
            "key": "seo-sitemap-unavailable",
            "title": "sitemap.xml is unavailable",
            "detail": "The public sitemap.xml route must be available before launch.",
            "action_url": "/dashboard/website/launch",
            "severity": "critical",
        })

    status = "ready"
    if blockers:
        status = "blocked"
    elif warnings:
        status = "warning"

    return {
        "tenant": {
            "id": str(tenant.id),
            "slug": tenant.slug,
            "name": tenant.name,
            "status": tenant.status,
        },
        "status": status,
        "score": launch_center.get("score", 0),
        "summary": {
            "critical_open": len(blockers),
            "warnings_open": len(warnings),
            "launch_center_status": launch_center.get("status"),
            "launch_center_score": launch_center.get("score"),
            "public_operations_status": operations.get("status"),
            "public_operations_score": operations.get("score"),
            "domain_count": len(domains),
            "verified_custom_domain_count": sum(1 for domain in domains if domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN and domain.verification_status == TenantDomain.VerificationStatus.VERIFIED),
        },
        "blockers": blockers,
        "warnings": warnings[:12],
        "public_status": launch_center.get("public_status"),
        "domains": domain_rows,
        "seo": {
            "status": seo.get("status"),
            "robots_available": seo.get("robots_available"),
            "sitemap_available": seo.get("sitemap_available"),
            "public_urls": seo.get("public_urls"),
            "seo_files": seo.get("seo_files"),
        },
        "public_operations": {
            "status": operations.get("status"),
            "score": operations.get("score"),
            "summary": operations.get("summary"),
        },
        "launch_center": {
            "status": launch_center.get("status"),
            "score": launch_center.get("score"),
            "summary": launch_center.get("summary"),
            "launch_actions": launch_center.get("launch_actions"),
        },
        "checked_at": timezone.now().isoformat(),
    }


def p8_source_readiness_payload() -> dict[str, Any]:
    """Check that P8 source-code surfaces and local gate artifacts exist."""

    project_root = _project_root()
    groups = [
        _file_group("context", "P8 context handoff files", project_root, EXPECTED_P8_CONTEXT_DOCS, severity="warning"),
        _file_group("backend", "Backend launch/domain/SEO/public-ops files", project_root, EXPECTED_BACKEND_FILES, severity="blocker"),
        _file_group("frontend", "Frontend domain-aware public routing and launch UI", project_root, EXPECTED_FRONTEND_FILES, severity="warning"),
        _file_group("tests", "P8 launch regression tests", project_root, EXPECTED_TEST_FILES, severity="warning"),
        _file_group("commands", "Closeout management command", project_root, EXPECTED_COMMAND_FILES, severity="blocker"),
        _file_group("scripts", "Local/CI launch check script", project_root, EXPECTED_SCRIPT_FILES, severity="warning"),
        _endpoint_group(),
        _settings_group(),
    ]
    total = sum(len(group["items"]) for group in groups)
    ready = sum(1 for group in groups for item in group["items"] if item["status"] == "ready")
    missing_blockers = [item for group in groups for item in group["items"] if item["status"] != "ready" and item.get("severity") == "blocker"]
    missing_warnings = [item for group in groups for item in group["items"] if item["status"] != "ready" and item.get("severity") != "blocker"]
    return {
        "project_root": str(project_root),
        "summary": {
            "ready": not missing_blockers,
            "ready_items": ready,
            "total_items": total,
            "missing_blockers": len(missing_blockers),
            "missing_warnings": len(missing_warnings),
        },
        "groups": groups,
    }


def _domain_row(domain: TenantDomain) -> dict[str, Any]:
    return {
        "id": str(domain.id),
        "domain": domain.domain,
        "domain_type": domain.domain_type,
        "is_primary": domain.is_primary,
        "verification_status": domain.verification_status,
        "ssl_status": domain.ssl_status,
        "redirect_mode": domain.redirect_mode,
        "is_https_enforced": domain.is_https_enforced,
        "verified_at": domain.verified_at.isoformat() if domain.verified_at else None,
        "last_checked_at": domain.last_checked_at.isoformat() if domain.last_checked_at else None,
    }


def _source_blockers(source: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for group in source.get("groups", []):
        for item in group.get("items", []):
            if item.get("status") != "ready" and item.get("severity") == "blocker":
                rows.append({
                    "key": f"source:{group.get('key')}:{item.get('key')}",
                    "label": item.get("label") or item.get("path") or item.get("detail") or "Missing P8 source blocker",
                    "path": item.get("path", ""),
                })
    return rows


def _source_warnings(source: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for group in source.get("groups", []):
        for item in group.get("items", []):
            if item.get("status") != "ready" and item.get("severity") != "blocker":
                rows.append({
                    "key": f"source:{group.get('key')}:{item.get('key')}",
                    "label": item.get("label") or item.get("path") or item.get("detail") or "Missing P8 source warning",
                    "path": item.get("path", ""),
                })
    return rows


def _file_group(key: str, label: str, root: Path, files: list[str], *, severity: str) -> dict[str, Any]:
    items = []
    for relative in files:
        exists = (root / relative).exists()
        items.append({
            "key": relative.replace("/", ":"),
            "label": relative,
            "path": relative,
            "status": "ready" if exists else "missing",
            "severity": severity,
        })
    return {
        "key": key,
        "label": label,
        "summary": {
            "ready": sum(1 for item in items if item["status"] == "ready"),
            "total": len(items),
            "missing": sum(1 for item in items if item["status"] != "ready"),
        },
        "items": items,
    }


def _endpoint_group() -> dict[str, Any]:
    available = {row.get("name") for row in _walk_patterns(get_resolver().url_patterns)}
    items = []
    for name in EXPECTED_ENDPOINT_NAMES:
        items.append({
            "key": name,
            "label": name,
            "status": "ready" if name in available else "missing",
            "severity": "blocker",
        })
    return {
        "key": "endpoints",
        "label": "P8 API endpoints",
        "summary": {
            "ready": sum(1 for item in items if item["status"] == "ready"),
            "total": len(items),
            "missing": sum(1 for item in items if item["status"] != "ready"),
        },
        "items": items,
    }


def _settings_group() -> dict[str, Any]:
    items = []
    for name in EXPECTED_SETTINGS:
        value = getattr(settings, name, None)
        items.append({
            "key": name,
            "label": name,
            "status": "ready" if value is not None and value != "" else "missing",
            "severity": "blocker" if name in {"PLATFORM_BASE_DOMAIN", "FRONTEND_BASE_URL"} else "warning",
            "configured": value is not None and value != "",
        })
    return {
        "key": "settings",
        "label": "P8 launch/domain settings",
        "summary": {
            "ready": sum(1 for item in items if item["status"] == "ready"),
            "total": len(items),
            "missing": sum(1 for item in items if item["status"] != "ready"),
        },
        "items": items,
    }


def _walk_patterns(patterns: Iterable[Any], prefix: str = "") -> Iterable[dict[str, Any]]:
    for entry in patterns:
        current = f"{prefix}{entry.pattern}"
        if isinstance(entry, URLResolver):
            yield from _walk_patterns(entry.url_patterns, current)
            continue
        if not isinstance(entry, URLPattern):
            continue
        yield {"route": "/" + current.strip("/"), "name": entry.name}


def _project_root() -> Path:
    return Path(settings.BASE_DIR).resolve().parents[1]


def _recommended_commands(*, tenant_slug: str | None = None) -> list[str]:
    settings_module = "config.settings.test"
    base = [
        f"cd apps/api && python manage.py check --settings={settings_module}",
        f"cd apps/api && python manage.py makemigrations --check --dry-run --settings={settings_module}",
        f"cd apps/api && python manage.py test tests.production_launch tests.tenant_isolation.test_domain_management --settings={settings_module} -v 2 --keepdb",
        "cd apps/web && npx tsc --noEmit",
        "bash infra/scripts/production_p8_launch_check.sh",
    ]
    if tenant_slug:
        base.append(f"cd apps/api && python manage.py p8_launch_closeout_check --tenant {tenant_slug} --pretty --fail-on-blockers --settings={settings_module}")
    else:
        base.append(f"cd apps/api && python manage.py p8_launch_closeout_check --pretty --fail-on-blockers --settings={settings_module}")
    return base
