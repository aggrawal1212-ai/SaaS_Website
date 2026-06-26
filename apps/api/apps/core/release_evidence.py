"""P12 Part 4 release-evidence bundle and sign-off helpers.

The helpers in this module are intentionally read-only with respect to the
application database.  They inspect source-controlled readiness surfaces and
write an explicit evidence bundle only when called by a management command or
release script with an output directory.
"""
from __future__ import annotations

import json
import os
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings


P12_RELEASE_EVIDENCE_REQUIRED_FILES: tuple[str, ...] = (
    "P12_PART4_RELEASE_EVIDENCE_CONTEXT.md",
    "docs/RELEASE_EVIDENCE_BUNDLE_AND_SIGNOFF.md",
    "docs/RELEASE_SIGNOFF_CHECKLIST.md",
    "infra/scripts/production_p12_release_evidence_check.sh",
    "apps/api/apps/core/release_evidence.py",
    "apps/api/apps/core/management/commands/p12_release_evidence_bundle.py",
    "apps/api/apps/core/management/commands/p12_release_confidence_check.py",
    "apps/api/tests/production_release_confidence/test_p12_part4_release_evidence.py",
)

P12_RELEASE_EVIDENCE_DOC_MARKERS: tuple[str, ...] = (
    "Release evidence bundle",
    "Sign-off checklist",
    "rollback",
    "manual evidence",
    "p12_release_evidence_bundle",
)

P12_RELEASE_EVIDENCE_WORKFLOW_MARKERS: tuple[str, ...] = (
    "release-evidence-source-check",
    "p12_release_evidence_bundle",
    "release-evidence-bundle",
    "actions/upload-artifact",
)

P12_RELEASE_EVIDENCE_RELEASE_GATE_MARKERS: tuple[str, ...] = (
    "p12_release_evidence_bundle",
    "release-evidence-bundle",
    "actions/upload-artifact",
)

P12_RELEASE_EVIDENCE_MAKE_TARGETS: tuple[str, ...] = (
    "production-p12-release-evidence-check",
)

SIGNOFF_CHECKLIST: tuple[dict[str, Any], ...] = (
    {
        "key": "source_closeout",
        "title": "Source closeout gates are ready",
        "required": True,
        "evidence": "p12_release_confidence_check --source-only",
    },
    {
        "key": "regression_suites",
        "title": "Critical backend regression suites completed",
        "required": True,
        "evidence": "CI backend-tests and p12_release_confidence_check --suites-only",
    },
    {
        "key": "frontend_build",
        "title": "Frontend typecheck and production build completed",
        "required": True,
        "evidence": "CI frontend-typecheck and frontend-build",
    },
    {
        "key": "browser_e2e",
        "title": "Browser E2E/accessibility smoke evidence attached",
        "required": True,
        "evidence": "Playwright report and test-results artifact",
    },
    {
        "key": "staging_smoke",
        "title": "Seeded staging smoke runner completed against release candidate",
        "required": True,
        "evidence": "artifacts/p12/staging-smoke-handoff.json and Playwright artifacts",
    },
    {
        "key": "security_privacy",
        "title": "Security/privacy closeout reviewed",
        "required": True,
        "evidence": "p10_security_closeout_check and p10_production_closeout_check",
    },
    {
        "key": "deployment_environment",
        "title": "Deployment environment gate reviewed",
        "required": True,
        "evidence": "p11_deployment_check --environment-only and p10_production_closeout_check",
    },
    {
        "key": "backup_restore",
        "title": "Backup and restore rehearsal evidence attached",
        "required": True,
        "evidence": "Manual restore rehearsal notes and timestamp",
    },
    {
        "key": "rollback_plan",
        "title": "Rollback artifact and rollback owner confirmed",
        "required": True,
        "evidence": "release-gate rollback_artifact input and docs/RELEASE_ROLLBACK_RUNBOOK.md",
    },
    {
        "key": "business_acceptance",
        "title": "Business/product acceptance recorded",
        "required": True,
        "evidence": "Release manager and product owner sign-off",
    },
)

RELEASE_COMMANDS: tuple[str, ...] = (
    "python manage.py check --settings=config.settings.test",
    "python manage.py makemigrations --check --dry-run --settings=config.settings.test",
    "python manage.py test tests --settings=config.settings.test -v 2",
    "python manage.py p8_launch_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "python manage.py p10_production_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "python manage.py p11_deployment_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test",
    "bash infra/scripts/local_e2e_smoke.sh",
)


def repository_root() -> Path:
    """Return repository root from apps/api/apps/core/release_evidence.py."""
    return Path(__file__).resolve().parents[4]


def release_evidence_source_status(root: Path | None = None) -> dict[str, Any]:
    root = root or repository_root()
    missing_files = [path for path in P12_RELEASE_EVIDENCE_REQUIRED_FILES if not (root / path).exists()]
    docs_status = _keyword_status(
        root / "docs/RELEASE_EVIDENCE_BUNDLE_AND_SIGNOFF.md",
        P12_RELEASE_EVIDENCE_DOC_MARKERS,
        label="release evidence documentation",
    )
    checklist_status = _keyword_status(
        root / "docs/RELEASE_SIGNOFF_CHECKLIST.md",
        tuple(item["key"] for item in SIGNOFF_CHECKLIST),
        label="release sign-off checklist",
    )
    script_status = _keyword_status(
        root / "infra/scripts/production_p12_release_evidence_check.sh",
        ("p12_release_evidence_bundle", "P12_RELEASE_EVIDENCE_GENERATE_BUNDLE", "release-evidence"),
        label="release evidence script",
    )
    make_status = _keyword_status(root / "Makefile", P12_RELEASE_EVIDENCE_MAKE_TARGETS, label="Makefile")
    ci_status = _keyword_status(
        root / ".github/workflows/ci.yml",
        P12_RELEASE_EVIDENCE_WORKFLOW_MARKERS,
        label="CI workflow release evidence markers",
    )
    release_gate_status = _keyword_status(
        root / ".github/workflows/release-gate.yml",
        P12_RELEASE_EVIDENCE_RELEASE_GATE_MARKERS,
        label="release-gate workflow release evidence markers",
    )
    blockers = [f"Missing required P12 release-evidence source file: {path}" for path in missing_files]
    for status in (docs_status, checklist_status, script_status, make_status, ci_status, release_gate_status):
        blockers.extend(status.get("blockers") or [])
    return {
        "part": "P12 Part 4",
        "ready": not blockers,
        "status": "ready" if not blockers else "blocked",
        "required_files": list(P12_RELEASE_EVIDENCE_REQUIRED_FILES),
        "missing_files": missing_files,
        "docs": docs_status,
        "checklist": checklist_status,
        "script": script_status,
        "makefile": make_status,
        "ci_workflow": ci_status,
        "release_gate_workflow": release_gate_status,
        "blockers": blockers,
    }


def release_metadata(*, release_id: str = "", artifact_tag: str = "", environment: str = "") -> dict[str, Any]:
    release_id = release_id or os.environ.get("DEPLOYMENT_RELEASE_ID") or os.environ.get("RELEASE_ID") or "local-release"
    artifact_tag = artifact_tag or os.environ.get("DEPLOYMENT_ARTIFACT_TAG") or os.environ.get("GITHUB_SHA") or "not-set"
    environment = environment or os.environ.get("DEPLOYMENT_ENVIRONMENT") or getattr(settings, "DEPLOYMENT_ENVIRONMENT", "local")
    return {
        "release_id": release_id,
        "artifact_tag": artifact_tag,
        "rollback_reference": os.environ.get("DEPLOYMENT_ROLLBACK_REFERENCE", ""),
        "environment": environment,
        "deployment_provider": os.environ.get("DEPLOYMENT_PROVIDER", getattr(settings, "DEPLOYMENT_PROVIDER", "")),
        "deployment_region": os.environ.get("DEPLOYMENT_REGION", getattr(settings, "DEPLOYMENT_REGION", "")),
        "git_sha": os.environ.get("GITHUB_SHA", ""),
        "git_ref": os.environ.get("GITHUB_REF", ""),
        "generated_at": datetime.now(UTC).isoformat(),
    }


def release_evidence_payload(*, strict: bool = False, release_id: str = "", artifact_tag: str = "", environment: str = "") -> dict[str, Any]:
    """Build a read-only release evidence payload for reviewers and CI."""
    from apps.core.release_confidence import release_confidence_report

    metadata = release_metadata(release_id=release_id, artifact_tag=artifact_tag, environment=environment)
    source = release_evidence_source_status()
    confidence = release_confidence_report(strict=strict)
    blockers = list(source.get("blockers") or []) + list(confidence.get("blockers") or [])
    warnings = list(confidence.get("warnings") or [])
    checklist = [dict(item, status="pending_manual_signoff" if item.get("required") else "optional") for item in SIGNOFF_CHECKLIST]
    return {
        "phase": "P12",
        "part": "P12 Part 4",
        "title": "Final release evidence bundle and sign-off checklist",
        "strict": bool(strict),
        "metadata": metadata,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "source": source,
        "release_confidence": confidence,
        "signoff_checklist": checklist,
        "release_commands": list(RELEASE_COMMANDS),
        "blockers": blockers,
        "warnings": warnings,
        "manual_evidence_required": [item for item in checklist if item.get("required")],
    }


def build_release_evidence_bundle(
    *,
    output_dir: Path | str | None = None,
    strict: bool = False,
    release_id: str = "",
    artifact_tag: str = "",
    environment: str = "",
    create_zip: bool = True,
) -> dict[str, Any]:
    """Write JSON/Markdown release evidence files and optionally zip them.

    The function performs no database writes.  File writes are limited to the
    explicit output directory supplied by the caller.
    """
    root = repository_root()
    output = Path(output_dir) if output_dir else root / "artifacts" / "p12" / "release-evidence"
    output.mkdir(parents=True, exist_ok=True)
    payload = release_evidence_payload(strict=strict, release_id=release_id, artifact_tag=artifact_tag, environment=environment)
    release_key = _safe_slug(payload["metadata"]["release_id"] or "local-release")

    evidence_json = output / "release-evidence.json"
    manifest_json = output / "release-evidence-manifest.json"
    signoff_md = output / "release-signoff-checklist.md"
    commands_md = output / "release-commands.md"

    evidence_json.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    signoff_md.write_text(_render_signoff_markdown(payload), encoding="utf-8")
    commands_md.write_text(_render_commands_markdown(payload), encoding="utf-8")

    manifest = {
        "phase": "P12",
        "part": "P12 Part 4",
        "release_id": payload["metadata"]["release_id"],
        "status": payload["status"],
        "files": [evidence_json.name, signoff_md.name, commands_md.name],
        "generated_at": payload["metadata"]["generated_at"],
    }
    zip_path = None
    if create_zip:
        zip_path = output / f"release-evidence-{release_key}.zip"
        manifest["files"].append(zip_path.name)
    manifest_json.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if create_zip and zip_path is not None:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in (evidence_json, signoff_md, commands_md, manifest_json):
                archive.write(path, arcname=path.name)

    return {
        "phase": "P12",
        "part": "P12 Part 4",
        "status": payload["status"],
        "output_dir": str(output),
        "release_id": payload["metadata"]["release_id"],
        "files": {
            "evidence_json": str(evidence_json),
            "signoff_markdown": str(signoff_md),
            "commands_markdown": str(commands_md),
            "manifest_json": str(manifest_json),
            "zip": str(zip_path) if zip_path else "",
        },
        "blockers": payload["blockers"],
        "warnings": payload["warnings"],
    }


def _render_signoff_markdown(payload: dict[str, Any]) -> str:
    metadata = payload["metadata"]
    lines = [
        "# Release sign-off checklist",
        "",
        f"Release ID: `{metadata['release_id']}`",
        f"Environment: `{metadata['environment']}`",
        f"Artifact tag: `{metadata['artifact_tag']}`",
        f"Generated at: `{metadata['generated_at']}`",
        "",
        "Every required item below must be checked by the release manager before production promotion.",
        "",
    ]
    for item in payload["signoff_checklist"]:
        required = "required" if item.get("required") else "optional"
        lines.extend([
            f"- [ ] **{item['title']}** (`{item['key']}`, {required})",
            f"  - Evidence: {item['evidence']}",
        ])
    lines.extend([
        "",
        "## Approvals",
        "",
        "- [ ] Release manager approval:",
        "- [ ] Product/business owner approval:",
        "- [ ] Technical owner approval:",
        "- [ ] Rollback owner approval:",
        "",
    ])
    return "\n".join(lines)


def _render_commands_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Release evidence commands",
        "",
        "Run or verify the following commands/artifacts for the release candidate.",
        "",
    ]
    for command in payload["release_commands"]:
        lines.extend(["```bash", command, "```", ""])
    return "\n".join(lines)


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


def _safe_slug(value: str) -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in value.strip())
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "local-release"
