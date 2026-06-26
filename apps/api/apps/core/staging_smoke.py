"""P12 Part 3 staging smoke-data and local E2E runner readiness helpers."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.conf import settings


P12_STAGING_SMOKE_REQUIRED_FILES: tuple[str, ...] = (
    "P12_PART3_STAGING_SMOKE_CONTEXT.md",
    "docs/STAGING_SMOKE_DATA_AND_E2E_RUNNER.md",
    "infra/scripts/local_e2e_smoke.sh",
    "infra/scripts/production_p12_staging_smoke_check.sh",
    "apps/api/apps/core/staging_smoke.py",
    "apps/api/apps/core/management/commands/seed_staging_smoke_data.py",
    "apps/api/apps/core/management/commands/p12_release_confidence_check.py",
    "apps/api/fixtures/staging_smoke/manifest.json",
    "apps/api/fixtures/staging_smoke/README.md",
    "apps/api/tests/production_release_confidence/test_p12_part3_staging_smoke.py",
)

P12_STAGING_SMOKE_SCRIPT_MARKERS: tuple[str, ...] = (
    "seed_staging_smoke_data",
    "E2E_SKIP_WEB_SERVER=1",
    "E2E_PUBLIC_TENANT_SLUG",
    "playwright-report",
    "test-results",
)

P12_STAGING_SMOKE_CI_MARKERS: tuple[str, ...] = (
    "browser-e2e-smoke",
    "actions/upload-artifact",
    "playwright-report",
    "test-results",
    "production_p12_staging_smoke_check",
)

P12_STAGING_SMOKE_MAKE_TARGETS: tuple[str, ...] = (
    "production-p12-staging-smoke-check",
    "local-e2e-smoke",
)


def repository_root() -> Path:
    """Return repository root from apps/api/apps/core/staging_smoke.py."""
    return Path(__file__).resolve().parents[4]


def staging_smoke_source_status(root: Path | None = None) -> dict[str, Any]:
    root = root or repository_root()
    missing_files = [path for path in P12_STAGING_SMOKE_REQUIRED_FILES if not (root / path).exists()]
    script_status = _keyword_status(
        root / "infra/scripts/local_e2e_smoke.sh",
        P12_STAGING_SMOKE_SCRIPT_MARKERS,
        label="local E2E smoke runner",
    )
    ci_status = _keyword_status(
        root / ".github/workflows/ci.yml",
        P12_STAGING_SMOKE_CI_MARKERS,
        label="CI workflow staging smoke markers",
    )
    make_status = _keyword_status(
        root / "Makefile",
        P12_STAGING_SMOKE_MAKE_TARGETS,
        label="Makefile staging smoke targets",
    )
    manifest_status = _manifest_status(root / "apps/api/fixtures/staging_smoke/manifest.json")
    blockers = [f"Missing required P12 staging-smoke source file: {path}" for path in missing_files]
    blockers.extend(script_status["blockers"])
    blockers.extend(ci_status["blockers"])
    blockers.extend(make_status["blockers"])
    blockers.extend(manifest_status["blockers"])
    return {
        "part": "P12 Part 3",
        "ready": not blockers,
        "status": "ready" if not blockers else "blocked",
        "required_files": list(P12_STAGING_SMOKE_REQUIRED_FILES),
        "missing_files": missing_files,
        "runner_script": script_status,
        "ci_workflow": ci_status,
        "makefile": make_status,
        "manifest": manifest_status,
        "blockers": blockers,
    }


def staging_smoke_dataset_payload(*, tenant_slug: str = "demo", include_counts: bool = True) -> dict[str, Any]:
    """Return deterministic smoke-run metadata for local/staging E2E execution.

    This helper is read-only.  The seed command calls the existing deterministic
    local acceptance seeder first, then uses this payload as a handoff contract for the
    browser runner and CI logs.
    """
    payload: dict[str, Any] = {
        "part": "P12 Part 3",
        "dataset": "staging_smoke_demo",
        "tenant_slug": tenant_slug,
        "public_base_path": f"/{tenant_slug}",
        "api_base_url": getattr(settings, "API_PUBLIC_URL", "http://localhost:8000"),
        "web_base_url": getattr(settings, "FRONTEND_URL", "http://localhost:3000"),
        "credentials": {
            "platform_admin_email": "platform-admin@example.com",
            "platform_admin_password": "Demo@12345",
            "tenant_admin_email": "demo-admin@example.com",
            "tenant_admin_password": "Demo@12345",
            "disclosure_officer_email": "disclosure-officer@example.com",
            "disclosure_approver_email": "disclosure-approver@example.com",
        },
        "recommended_environment": {
            "E2E_PUBLIC_TENANT_SLUG": tenant_slug,
            "E2E_ADMIN_EMAIL": "platform-admin@example.com",
            "E2E_ADMIN_PASSWORD": "Demo@12345",
            "E2E_TENANT_ADMIN_EMAIL": "demo-admin@example.com",
            "E2E_TENANT_ADMIN_PASSWORD": "Demo@12345",
            "E2E_BASE_URL": "http://127.0.0.1:3000",
            "NEXT_PUBLIC_API_URL": "http://127.0.0.1:8000",
            "INTERNAL_API_URL": "http://127.0.0.1:8000",
        },
        "public_smoke_routes": [
            f"/{tenant_slug}",
            f"/{tenant_slug}/notices",
            f"/{tenant_slug}/documents",
            f"/{tenant_slug}/disclosures",
            f"/{tenant_slug}/search?q=admission",
            "/activation-request",
        ],
        "authenticated_smoke_routes": [
            "/dashboard",
            "/dashboard/welcome",
            "/dashboard/platform/tenants",
            "/dashboard/platform/security",
            "/dashboard/platform/billing",
            "/dashboard/platform/support",
        ],
        "notes": [
            "The dataset is created through seed_local_acceptance to avoid diverging fixture paths and to include both platform and tenant-admin E2E users.",
            "The command is explicit and may write a JSON handoff only when --output is provided.",
            "Read-only release-confidence checks never seed or mutate data.",
        ],
    }
    if include_counts:
        payload["counts"] = _dataset_counts(tenant_slug)
    return payload


def _dataset_counts(tenant_slug: str) -> dict[str, int | bool]:
    try:
        from apps.academics.models import Department, Program
        from apps.disclosures.models import TenantDisclosureItem
        from apps.documents.models import FileAsset
        from apps.public_site.models import ContactDirectoryEntry, Notice, PublicPage
        from apps.tenants.models import Tenant, TenantDomain, TenantOnboardingProfile
    except Exception:
        return {"available": False}

    try:
        tenant = Tenant.objects.get(slug=tenant_slug)
    except Tenant.DoesNotExist:
        return {"available": False, "tenant_exists": False}

    return {
        "available": True,
        "tenant_exists": True,
        "departments": Department.objects.filter(tenant=tenant).count(),
        "programmes": Program.objects.filter(tenant=tenant).count(),
        "public_pages": PublicPage.objects.filter(tenant=tenant).count(),
        "notices": Notice.objects.filter(tenant=tenant).count(),
        "documents": FileAsset.objects.filter(tenant=tenant).count(),
        "disclosures": TenantDisclosureItem.objects.filter(tenant=tenant).count(),
        "contact_entries": ContactDirectoryEntry.objects.filter(tenant=tenant).count(),
        "domains": TenantDomain.objects.filter(tenant=tenant).count(),
        "onboarding_profiles": TenantOnboardingProfile.objects.filter(tenant=tenant).count(),
    }


def _manifest_status(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "ready": False, "blockers": [f"Missing staging smoke manifest: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"path": str(path), "ready": False, "blockers": [f"Invalid staging smoke manifest JSON: {exc}"]}
    required_keys = ("dataset", "tenant_slug", "seed_command", "browser_commands", "public_routes", "authenticated_routes")
    missing = [key for key in required_keys if key not in data]
    return {
        "path": str(path),
        "ready": not missing,
        "required_keys": list(required_keys),
        "missing_keys": missing,
        "dataset": data.get("dataset"),
        "blockers": [f"Staging smoke manifest missing required key: {key}" for key in missing],
    }


def _keyword_status(path: Path, required_keywords: tuple[str, ...], *, label: str) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "ready": False, "missing_keywords": list(required_keywords), "blockers": [f"Missing {label}: {path}"]}
    text = path.read_text(encoding="utf-8")
    missing = [keyword for keyword in required_keywords if keyword not in text]
    return {
        "path": str(path),
        "ready": not missing,
        "required_keywords": list(required_keywords),
        "missing_keywords": missing,
        "blockers": [f"{label} is missing required marker: {keyword}" for keyword in missing],
    }
