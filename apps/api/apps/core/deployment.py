"""Deployment architecture and CI/CD readiness helpers.

P11 Part 4 keeps deployment scaffolding source-controlled and provider-neutral.
The checks in this module are intentionally dependency-light so they can run in
local workstations, CI and staging before any specific cloud SDK is installed.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from django.conf import settings


P11_DEPLOYMENT_REQUIRED_FILES: tuple[str, ...] = (
    "P11_PART4_DEPLOYMENT_CICD_CONTEXT.md",
    "docs/DEPLOYMENT_ARCHITECTURE_AND_CICD.md",
    "docs/RELEASE_ROLLBACK_RUNBOOK.md",
    ".github/workflows/ci.yml",
    ".github/workflows/release-gate.yml",
    "infra/scripts/production_p11_deployment_check.sh",
    "infra/deploy/env.production.example",
    "infra/deploy/docker-compose.production.yml",
    "infra/deploy/cloud-run/api.service.yaml",
    "infra/deploy/cloud-run/worker.service.yaml",
    "infra/deploy/cloud-run/web.service.yaml",
    "infra/deploy/render/render.yaml",
    "apps/api/Dockerfile.production",
    "apps/api/scripts/production_api_entrypoint.sh",
    "apps/web/Dockerfile.production",
    "apps/web/next.config.ts",
    "apps/api/apps/core/deployment.py",
    "apps/api/apps/core/management/commands/p11_deployment_check.py",
    "apps/api/tests/production_deployment/test_p11_part4_deployment_scaffolding.py",
)

REQUIRED_CI_STEPS: tuple[str, ...] = (
    "backend-system-check",
    "backend-migration-check",
    "backend-tests",
    "frontend-typecheck",
    "frontend-build",
    "source-closeout-gates",
)

REQUIRED_RELEASE_GATES: tuple[str, ...] = (
    "manual-approval",
    "staging-before-production",
    "environment-closeout",
    "rollback-artifact",
)

PROVIDER_MANIFESTS: tuple[dict[str, str], ...] = (
    {"provider": "container-compose", "path": "infra/deploy/docker-compose.production.yml", "purpose": "single-VM or production-like container rehearsal"},
    {"provider": "google-cloud-run", "path": "infra/deploy/cloud-run/api.service.yaml", "purpose": "Django API service template"},
    {"provider": "google-cloud-run", "path": "infra/deploy/cloud-run/worker.service.yaml", "purpose": "Celery worker service template"},
    {"provider": "google-cloud-run", "path": "infra/deploy/cloud-run/web.service.yaml", "purpose": "Next.js web service template"},
    {"provider": "render", "path": "infra/deploy/render/render.yaml", "purpose": "managed web/worker/Redis/PostgreSQL blueprint"},
)


def repository_root() -> Path:
    """Return repository root from apps/api/apps/core/deployment.py."""
    return Path(__file__).resolve().parents[4]


def deployment_source_status(root: Path | None = None) -> dict[str, Any]:
    root = root or repository_root()
    missing = [path for path in P11_DEPLOYMENT_REQUIRED_FILES if not (root / path).exists()]
    ci_payload = _workflow_keyword_status(root / ".github/workflows/ci.yml", REQUIRED_CI_STEPS)
    gate_payload = _workflow_keyword_status(root / ".github/workflows/release-gate.yml", REQUIRED_RELEASE_GATES)
    provider_payload = [
        {
            **manifest,
            "exists": (root / manifest["path"]).exists(),
        }
        for manifest in PROVIDER_MANIFESTS
    ]
    blockers = [f"Missing required P11 deployment source file: {path}" for path in missing]
    blockers.extend(ci_payload["blockers"])
    blockers.extend(gate_payload["blockers"])
    blockers.extend(f"Missing provider manifest: {item['path']}" for item in provider_payload if not item["exists"])
    return {
        "part": "P11 Part 4",
        "ready": not blockers,
        "status": "ready" if not blockers else "blocked",
        "required_files": list(P11_DEPLOYMENT_REQUIRED_FILES),
        "missing_files": missing,
        "ci_workflow": ci_payload,
        "release_gate_workflow": gate_payload,
        "provider_manifests": provider_payload,
        "blockers": blockers,
    }


def deployment_environment_status(*, strict: bool | None = None) -> dict[str, Any]:
    """Report deployment-specific environment readiness.

    This complements P10 production hardening. P10 validates security posture;
    this P11 check validates deployability, release metadata and service URLs.
    """
    strict = bool(getattr(settings, "PRODUCTION_READINESS_STRICT", False) if strict is None else strict)
    env_name = getattr(settings, "DEPLOYMENT_ENVIRONMENT", "local")
    values = {
        "deployment_environment": env_name,
        "deployment_release_id": getattr(settings, "DEPLOYMENT_RELEASE_ID", ""),
        "deployment_provider": getattr(settings, "DEPLOYMENT_PROVIDER", "local"),
        "deployment_region": getattr(settings, "DEPLOYMENT_REGION", ""),
        "deployment_artifact_tag": getattr(settings, "DEPLOYMENT_ARTIFACT_TAG", ""),
        "frontend_base_url": getattr(settings, "FRONTEND_BASE_URL", ""),
        "api_public_url": getattr(settings, "API_PUBLIC_URL", ""),
        "worker_process_enabled": getattr(settings, "DEPLOYMENT_WORKER_PROCESS_ENABLED", False),
        "release_gate_manual_approval_required": getattr(settings, "DEPLOYMENT_MANUAL_APPROVAL_REQUIRED", True),
        "rollback_reference": getattr(settings, "DEPLOYMENT_ROLLBACK_REFERENCE", ""),
    }
    checks = [
        _check("provider_declared", "Deployment provider is declared", bool(values["deployment_provider"] and values["deployment_provider"] != "local"), "high"),
        _check("region_declared", "Deployment region is declared", bool(values["deployment_region"]), "medium"),
        _check("release_id_declared", "Release identifier is declared", bool(values["deployment_release_id"]), "medium"),
        _check("artifact_tag_declared", "Container/image artifact tag is declared", bool(values["deployment_artifact_tag"]), "medium"),
        _check("api_public_url_https", "API public URL uses HTTPS", str(values["api_public_url"]).startswith("https://"), "high"),
        _check("frontend_url_https", "Frontend base URL uses HTTPS", str(values["frontend_base_url"]).startswith("https://"), "high"),
        _check("worker_process_enabled", "Background worker process is enabled", bool(values["worker_process_enabled"]), "high"),
        _check("manual_approval_required", "Manual production approval is required", bool(values["release_gate_manual_approval_required"]), "high"),
        _check("rollback_reference_declared", "Rollback reference is declared", bool(values["rollback_reference"]), "medium"),
    ]
    warnings = [item["message"] for item in checks if item["status"] != "passed"]
    blockers = [item["message"] for item in checks if strict and item["status"] != "passed" and item["severity"] in {"high", "critical"}]
    return {
        "part": "P11 Part 4",
        "environment": env_name,
        "strict": strict,
        "values": values,
        "checks": checks,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "warnings": warnings,
        "blockers": blockers,
    }


def deployment_closeout_report(*, strict: bool | None = None) -> dict[str, Any]:
    source = deployment_source_status()
    environment = deployment_environment_status(strict=strict)
    blockers = list(source.get("blockers") or []) + list(environment.get("blockers") or [])
    warnings = list(environment.get("warnings") or [])
    return {
        "phase": "P11",
        "part": "P11 Part 4",
        "title": "Deployment provider manifests and CI/CD pipeline scaffolding",
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "source": source,
        "environment": environment,
        "blockers": blockers,
        "warnings": warnings,
        "next_actions": [
            "Populate provider secrets in the hosting platform or GitHub environments; do not commit real secrets.",
            "Run CI on a clean branch before merging deployment changes.",
            "Deploy staging first, run P8/P9/P10/P11 closeout commands, then promote manually to production.",
            "Record the rollback image tag and database backup/PITR timestamp before production approval.",
        ],
    }


def _workflow_keyword_status(path: Path, required_keywords: tuple[str, ...]) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "ready": False, "missing_keywords": list(required_keywords), "blockers": [f"Missing workflow: {path.name}"]}
    text = path.read_text(encoding="utf-8")
    missing = [keyword for keyword in required_keywords if keyword not in text]
    return {
        "path": str(path),
        "ready": not missing,
        "required_keywords": list(required_keywords),
        "missing_keywords": missing,
        "blockers": [f"Workflow {path.name} is missing required marker: {keyword}" for keyword in missing],
    }


def _check(key: str, message: str, passed: bool, severity: str) -> dict[str, Any]:
    return {
        "key": key,
        "message": message,
        "severity": severity,
        "status": "passed" if passed else "warning",
    }
