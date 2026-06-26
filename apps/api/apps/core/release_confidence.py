"""Release confidence matrix and regression-suite readiness helpers.

P12 Part 1 organises the existing production hardening work into a release
confidence surface.  The module is deliberately dependency-light: it scans
source-controlled files, test packages and workflow markers, but does not run
long test suites itself.  CI/local scripts remain responsible for executing the
actual commands listed in the matrix.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings

from apps.core.release_evidence import release_evidence_source_status
from apps.core.staging_smoke import staging_smoke_source_status


P12_RELEASE_CONFIDENCE_REQUIRED_FILES: tuple[str, ...] = (
    "P12_PART1_RELEASE_CONFIDENCE_CONTEXT.md",
    "docs/RELEASE_CONFIDENCE_TEST_MATRIX.md",
    "docs/REGRESSION_SUITE_ORGANIZATION.md",
    "infra/scripts/production_p12_release_confidence_check.sh",
    "apps/api/apps/core/release_confidence.py",
    "apps/api/apps/core/management/commands/p12_release_confidence_check.py",
    "apps/api/tests/production_release_confidence/__init__.py",
    "apps/api/tests/production_release_confidence/test_p12_part1_release_confidence.py",
)

P12_BROWSER_E2E_REQUIRED_FILES: tuple[str, ...] = (
    "P12_PART2_BROWSER_E2E_CONTEXT.md",
    "docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md",
    "infra/scripts/production_p12_browser_e2e_check.sh",
    "apps/web/playwright.config.ts",
    "apps/web/e2e/helpers/accessibility-smoke.ts",
    "apps/web/e2e/helpers/navigation.ts",
    "apps/web/e2e/public-site.smoke.spec.ts",
    "apps/web/e2e/onboarding.smoke.spec.ts",
    "apps/web/e2e/dashboard-authenticated.smoke.spec.ts",
    "apps/web/e2e/platform-admin.smoke.spec.ts",
    "apps/api/tests/production_release_confidence/test_p12_part2_browser_e2e.py",
)

P12_REQUIRED_WORKFLOW_MARKERS: tuple[str, ...] = (
    "release-confidence-matrix",
    "p12_release_confidence_check",
    "browser-e2e-source-check",
    "production_p12_browser_e2e_check",
    "production_p12_staging_smoke_check",
    "production_p12_release_evidence_check",
    "p12_release_evidence_bundle",
)

P12_REQUIRED_MAKE_TARGETS: tuple[str, ...] = (
    "production-p12-release-confidence-check",
    "production-p12-browser-e2e-check",
    "production-p12-staging-smoke-check",
    "production-p12-release-evidence-check",
)

REGRESSION_SUITES: tuple[dict[str, Any], ...] = (
    {
        "key": "unit_core_services",
        "title": "Core unit/service tests",
        "layer": "unit",
        "critical": True,
        "test_packages": ["tests.local_qa", "tests.local_mvp"],
        "commands": ["python manage.py test tests.local_qa tests.local_mvp --settings=config.settings.test -v 2"],
    },
    {
        "key": "tenant_isolation_rbac",
        "title": "Tenant isolation, RBAC and account boundaries",
        "layer": "api",
        "critical": True,
        "test_packages": ["tests.tenant_isolation", "tests.rbac", "tests.accounts_rbac"],
        "commands": ["python manage.py test tests.tenant_isolation tests.rbac tests.accounts_rbac --settings=config.settings.test -v 2"],
    },
    {
        "key": "public_rendering_search",
        "title": "Public site rendering, SEO, search and disclosures",
        "layer": "api",
        "critical": True,
        "test_packages": ["tests.public_site", "tests.search", "tests.production_public_rendering", "tests.production_launch"],
        "commands": ["python manage.py test tests.public_site tests.search tests.production_public_rendering tests.production_launch --settings=config.settings.test -v 2"],
    },
    {
        "key": "import_export_master_data",
        "title": "Master-data import/export and preview validation",
        "layer": "api",
        "critical": True,
        "test_packages": ["tests.academic_master", "tests.production_import_export"],
        "commands": ["python manage.py test tests.academic_master tests.production_import_export --settings=config.settings.test -v 2"],
    },
    {
        "key": "compliance_media_governance",
        "title": "Compliance, disclosures, media governance and lifecycle",
        "layer": "api",
        "critical": True,
        "test_packages": ["tests.production_compliance_engine", "tests.compliance_review", "tests.disclosures", "tests.documents", "tests.production_media_lifecycle"],
        "commands": ["python manage.py test tests.production_compliance_engine tests.compliance_review tests.disclosures tests.documents tests.production_media_lifecycle --settings=config.settings.test -v 2"],
    },
    {
        "key": "billing_observability_security",
        "title": "Billing, observability, support, security and privacy",
        "layer": "api",
        "critical": True,
        "test_packages": ["tests.production_billing", "tests.production_observability", "tests.production_security"],
        "commands": ["python manage.py test tests.production_billing tests.production_observability tests.production_security --settings=config.settings.test -v 2"],
    },
    {
        "key": "onboarding_deployment",
        "title": "Onboarding, activation requests and deployment scaffolding",
        "layer": "api",
        "critical": True,
        "test_packages": ["tests.production_onboarding", "tests.production_deployment"],
        "commands": ["python manage.py test tests.production_onboarding tests.production_deployment --settings=config.settings.test -v 2"],
    },
    {
        "key": "frontend_typecheck_build",
        "title": "Frontend route/component confidence",
        "layer": "frontend",
        "critical": True,
        "test_packages": [],
        "commands": ["cd apps/web && npm ci && npm run typecheck && npm run build"],
        "source_markers": ["apps/web/package.json", "apps/web/src/app/dashboard/welcome/page.tsx", "apps/web/src/app/dashboard/platform/security/page.tsx"],
    },
    {
        "key": "browser_e2e_accessibility_smoke",
        "title": "Browser E2E and accessibility smoke checks",
        "layer": "browser-e2e",
        "critical": True,
        "test_packages": [],
        "commands": [
            "cd apps/web && npm ci && npm run build",
            "cd apps/web && npm run e2e:public",
            "cd apps/web && E2E_ADMIN_EMAIL=<email> E2E_ADMIN_PASSWORD=<password> npm run e2e:dashboard",
        ],
        "source_markers": [
            "apps/web/playwright.config.ts",
            "apps/web/e2e/public-site.smoke.spec.ts",
            "apps/web/e2e/onboarding.smoke.spec.ts",
            "apps/web/e2e/dashboard-authenticated.smoke.spec.ts",
            "apps/web/e2e/platform-admin.smoke.spec.ts",
        ],
    },
    {
        "key": "closeout_commands",
        "title": "Phase closeout commands",
        "layer": "release-gate",
        "critical": True,
        "test_packages": [],
        "commands": [
            "python manage.py p8_launch_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
            "python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
            "python manage.py p10_production_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
            "python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
            "python manage.py p11_deployment_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
            "python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test",
            "python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test",
        ],
        "source_markers": [
            "apps/api/apps/website_config/management/commands/p8_launch_closeout_check.py",
            "apps/api/apps/observability/management/commands/p9_observability_check.py",
            "apps/api/apps/security/management/commands/p10_production_closeout_check.py",
            "apps/api/apps/tenants/management/commands/p11_onboarding_check.py",
            "apps/api/apps/core/management/commands/p11_deployment_check.py",
            "apps/api/apps/core/management/commands/p12_release_confidence_check.py",
            "apps/api/apps/core/management/commands/p12_release_evidence_bundle.py",
        ],
    },
)

E2E_SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "E2E-01", "title": "Super Admin creates institution", "critical": True, "coverage": ["tests.production_onboarding", "tests.tenant_isolation"]},
    {"id": "E2E-02", "title": "Master Admin logs in", "critical": True, "coverage": ["tests.production_auth", "tests.accounts_rbac"]},
    {"id": "E2E-03", "title": "Master Admin runs setup wizard", "critical": True, "coverage": ["tests.website_config", "tests.production_onboarding"]},
    {"id": "E2E-04", "title": "Master Admin uploads master data", "critical": True, "coverage": ["tests.academic_master", "tests.production_import_export"]},
    {"id": "E2E-05", "title": "Department pages are generated", "critical": True, "coverage": ["tests.academic_master", "tests.public_site"]},
    {"id": "E2E-06", "title": "Branding is configured", "critical": True, "coverage": ["tests.website_config"]},
    {"id": "E2E-07", "title": "Homepage sections are edited", "critical": True, "coverage": ["tests.website_config", "tests.public_site"]},
    {"id": "E2E-08", "title": "Media is uploaded", "critical": True, "coverage": ["tests.documents", "tests.production_media_lifecycle"]},
    {"id": "E2E-09", "title": "Navigation/footer are configured", "critical": True, "coverage": ["tests.website_config"]},
    {"id": "E2E-10", "title": "Sub-admin is created and assigned one page", "critical": True, "coverage": ["tests.accounts_rbac", "tests.production_auth"]},
    {"id": "E2E-11", "title": "Sub-admin edits only assigned page", "critical": True, "coverage": ["tests.production_auth", "tests.accounts_rbac"]},
    {"id": "E2E-12", "title": "Master Admin publishes page", "critical": True, "coverage": ["tests.website_config", "tests.public_site"]},
    {"id": "E2E-13", "title": "Launch Centre opens public site", "critical": True, "coverage": ["tests.production_launch", "tests.website_config"]},
    {"id": "E2E-14", "title": "Public visitor searches website", "critical": True, "coverage": ["tests.search", "tests.production_observability"]},
)

NON_FUNCTIONAL_GATES: tuple[dict[str, Any], ...] = (
    {
        "key": "accessibility_manual_check",
        "title": "Accessibility smoke pass for public home, dashboard, forms and mobile nav",
        "critical": True,
        "evidence": "docs/RELEASE_CONFIDENCE_TEST_MATRIX.md#non-functional-gates",
        "automation_status": "manual-scripted",
    },
    {
        "key": "security_closeout",
        "title": "Security/privacy/dependency closeout",
        "critical": True,
        "commands": ["python manage.py p10_security_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test"],
        "automation_status": "automated-source-gate",
    },
    {
        "key": "performance_smoke",
        "title": "Homepage, document download and dashboard smoke performance pass",
        "critical": False,
        "evidence": "docs/RELEASE_CONFIDENCE_TEST_MATRIX.md#non-functional-gates",
        "automation_status": "manual-scripted",
    },
    {
        "key": "backup_restore_rehearsal",
        "title": "Backup restore rehearsal before first production onboarding",
        "critical": True,
        "evidence": "docs/RELEASE_CONFIDENCE_TEST_MATRIX.md#backup-restore-gate",
        "automation_status": "manual-required-before-production",
    },
)


def repository_root() -> Path:
    """Return repository root from apps/api/apps/core/release_confidence.py."""
    return Path(__file__).resolve().parents[4]


def release_confidence_source_status(root: Path | None = None) -> dict[str, Any]:
    root = root or repository_root()
    missing_files = [path for path in P12_RELEASE_CONFIDENCE_REQUIRED_FILES if not (root / path).exists()]
    make_status = _keyword_status(root / "Makefile", P12_REQUIRED_MAKE_TARGETS, label="Makefile")
    ci_status = _keyword_status(root / ".github/workflows/ci.yml", P12_REQUIRED_WORKFLOW_MARKERS, label="CI workflow")
    docs_status = _keyword_status(
        root / "docs/RELEASE_CONFIDENCE_TEST_MATRIX.md",
        tuple(item["id"] for item in E2E_SCENARIOS),
        label="release confidence matrix",
    )
    blockers = [f"Missing required P12 source file: {path}" for path in missing_files]
    blockers.extend(make_status["blockers"])
    blockers.extend(ci_status["blockers"])
    blockers.extend(docs_status["blockers"])
    return {
        "part": "P12 Part 1",
        "ready": not blockers,
        "status": "ready" if not blockers else "blocked",
        "required_files": list(P12_RELEASE_CONFIDENCE_REQUIRED_FILES),
        "missing_files": missing_files,
        "makefile": make_status,
        "ci_workflow": ci_status,
        "matrix_document": docs_status,
        "blockers": blockers,
    }


def regression_suite_status(root: Path | None = None) -> dict[str, Any]:
    root = root or repository_root()
    suites = []
    blockers = []
    warnings = []
    for suite in REGRESSION_SUITES:
        package_statuses = [_test_package_status(root, package) for package in suite.get("test_packages", [])]
        marker_statuses = [_source_marker_status(root, marker) for marker in suite.get("source_markers", [])]
        missing_packages = [item["package"] for item in package_statuses if not item["exists"]]
        empty_packages = [item["package"] for item in package_statuses if item["exists"] and item["test_file_count"] == 0]
        missing_markers = [item["path"] for item in marker_statuses if not item["exists"]]
        suite_blockers = []
        if suite.get("critical"):
            suite_blockers.extend(f"{suite['key']}: missing test package {package}" for package in missing_packages)
            suite_blockers.extend(f"{suite['key']}: test package has no test files {package}" for package in empty_packages)
            suite_blockers.extend(f"{suite['key']}: missing source marker {marker}" for marker in missing_markers)
        else:
            warnings.extend(f"{suite['key']}: missing optional test package {package}" for package in missing_packages)
            warnings.extend(f"{suite['key']}: missing optional source marker {marker}" for marker in missing_markers)
        blockers.extend(suite_blockers)
        suites.append({
            **suite,
            "package_statuses": package_statuses,
            "source_marker_statuses": marker_statuses,
            "missing_packages": missing_packages,
            "empty_packages": empty_packages,
            "missing_source_markers": missing_markers,
            "status": "blocked" if suite_blockers else "ready",
        })
    return {
        "part": "P12 Part 1",
        "suites": suites,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "blockers": blockers,
        "warnings": warnings,
        "summary": {
            "suite_count": len(suites),
            "critical_suite_count": sum(1 for suite in REGRESSION_SUITES if suite.get("critical")),
            "blocked_suite_count": sum(1 for suite in suites if suite["status"] == "blocked"),
        },
    }


def e2e_matrix_status(root: Path | None = None, *, strict: bool | None = None) -> dict[str, Any]:
    root = root or repository_root()
    strict = bool(getattr(settings, "RELEASE_CONFIDENCE_STRICT", False) if strict is None else strict)
    scenarios = []
    warnings = []
    blockers = []
    for scenario in E2E_SCENARIOS:
        coverage = [_test_package_status(root, package) for package in scenario.get("coverage", [])]
        available_coverage = [item for item in coverage if item["exists"] and item["test_file_count"] > 0]
        missing = [item["package"] for item in coverage if not item["exists"] or item["test_file_count"] == 0]
        automation_status = "mapped-to-existing-tests" if available_coverage else "unmapped"
        scenario_warning = ""
        if missing:
            scenario_warning = f"{scenario['id']} has partial coverage gaps: {', '.join(missing)}"
            warnings.append(scenario_warning)
        if scenario.get("critical") and strict and not available_coverage:
            blockers.append(f"Critical E2E scenario has no mapped automated coverage: {scenario['id']} {scenario['title']}")
        scenarios.append({
            **scenario,
            "coverage_status": coverage,
            "automation_status": automation_status,
            "missing_or_empty_coverage": missing,
            "warning": scenario_warning,
        })
    return {
        "part": "P12 Part 1",
        "strict": strict,
        "scenarios": scenarios,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "blockers": blockers,
        "warnings": warnings,
        "summary": {
            "scenario_count": len(scenarios),
            "critical_scenario_count": sum(1 for item in scenarios if item.get("critical")),
            "mapped_scenario_count": sum(1 for item in scenarios if item["automation_status"] == "mapped-to-existing-tests"),
        },
    }


def non_functional_gate_status(*, strict: bool | None = None) -> dict[str, Any]:
    strict = bool(getattr(settings, "RELEASE_CONFIDENCE_STRICT", False) if strict is None else strict)
    gates = []
    warnings = []
    blockers = []
    for gate in NON_FUNCTIONAL_GATES:
        gate_status = "manual-required" if str(gate.get("automation_status", "")).startswith("manual") else "ready"
        message = f"{gate['title']} requires release-manager evidence before production approval."
        if gate_status == "manual-required":
            warnings.append(message)
            if strict and gate.get("critical"):
                blockers.append(message)
        gates.append({**gate, "status": gate_status, "message": message if gate_status == "manual-required" else ""})
    return {
        "part": "P12 Part 1",
        "strict": strict,
        "gates": gates,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "warnings": warnings,
        "blockers": blockers,
    }


def browser_e2e_source_status(root: Path | None = None) -> dict[str, Any]:
    root = root or repository_root()
    missing_files = [path for path in P12_BROWSER_E2E_REQUIRED_FILES if not (root / path).exists()]
    package_status = _keyword_status(
        root / "apps/web/package.json",
        ("\"e2e\"", "@playwright/test", "e2e:public", "e2e:dashboard"),
        label="frontend package scripts",
    )
    tsconfig_status = _keyword_status(
        root / "apps/web/tsconfig.json",
        ("e2e", "playwright.config.ts"),
        label="frontend TypeScript excludes",
    )
    ci_status = _keyword_status(
        root / ".github/workflows/ci.yml",
        ("browser-e2e-source-check", "browser-e2e-smoke", "P12_E2E_PUBLIC_ONLY"),
        label="CI workflow browser E2E markers",
    )
    blockers = [f"Missing required P12 browser E2E source file: {path}" for path in missing_files]
    blockers.extend(package_status["blockers"])
    blockers.extend(tsconfig_status["blockers"])
    blockers.extend(ci_status["blockers"])
    return {
        "part": "P12 Part 2",
        "ready": not blockers,
        "status": "ready" if not blockers else "blocked",
        "required_files": list(P12_BROWSER_E2E_REQUIRED_FILES),
        "missing_files": missing_files,
        "package_scripts": package_status,
        "tsconfig": tsconfig_status,
        "ci_workflow": ci_status,
        "blockers": blockers,
    }


def browser_e2e_matrix_status(root: Path | None = None, *, strict: bool | None = None) -> dict[str, Any]:
    root = root or repository_root()
    strict = bool(getattr(settings, "RELEASE_CONFIDENCE_STRICT", False) if strict is None else strict)
    specs = [
        {"key": "public_site", "path": "apps/web/e2e/public-site.smoke.spec.ts", "critical": True, "auth_required": False},
        {"key": "activation_request", "path": "apps/web/e2e/onboarding.smoke.spec.ts", "critical": True, "auth_required": False},
        {"key": "dashboard_authenticated", "path": "apps/web/e2e/dashboard-authenticated.smoke.spec.ts", "critical": True, "auth_required": True},
        {"key": "platform_admin", "path": "apps/web/e2e/platform-admin.smoke.spec.ts", "critical": True, "auth_required": True},
    ]
    warnings = []
    blockers = []
    items = []
    for spec in specs:
        exists = (root / spec["path"]).exists()
        if not exists:
            message = f"Missing browser E2E spec: {spec['path']}"
            blockers.append(message)
        if spec["auth_required"]:
            warnings.append(f"{spec['key']} requires E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD in the execution environment.")
        items.append({**spec, "exists": exists, "status": "ready" if exists else "blocked"})
    if strict:
        # In strict production mode, authenticated browser evidence must be supplied by the CI/release environment.
        warnings.append("Strict browser E2E gate requires release evidence from an authenticated platform/admin smoke run.")
    return {
        "part": "P12 Part 2",
        "strict": strict,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "specs": items,
        "summary": {
            "spec_count": len(items),
            "critical_spec_count": sum(1 for item in items if item.get("critical")),
            "auth_required_count": sum(1 for item in items if item.get("auth_required")),
        },
        "blockers": blockers,
        "warnings": warnings,
    }


def release_confidence_report(*, strict: bool | None = None, source_only: bool = False) -> dict[str, Any]:
    source = release_confidence_source_status()
    browser_source = browser_e2e_source_status()
    staging_source = staging_smoke_source_status()
    evidence_source = release_evidence_source_status()
    if source_only:
        blockers = (
            list(source["blockers"])
            + list(browser_source["blockers"])
            + list(staging_source["blockers"])
            + list(evidence_source["blockers"])
        )
        return {
            "phase": "P12",
            "part": "P12 Parts 1-4",
            "status": "blocked" if blockers else "ready",
            "source": source,
            "browser_e2e_source": browser_source,
            "staging_smoke_source": staging_source,
            "release_evidence_source": evidence_source,
            "blockers": blockers,
            "warnings": [],
        }
    strict = bool(getattr(settings, "RELEASE_CONFIDENCE_STRICT", False) if strict is None else strict)
    suites = regression_suite_status()
    e2e = e2e_matrix_status(strict=strict)
    non_functional = non_functional_gate_status(strict=strict)
    browser = browser_e2e_matrix_status(strict=strict)
    blockers = (
        list(source.get("blockers") or [])
        + list(browser_source.get("blockers") or [])
        + list(staging_source.get("blockers") or [])
        + list(evidence_source.get("blockers") or [])
        + list(suites.get("blockers") or [])
        + list(e2e.get("blockers") or [])
        + list(non_functional.get("blockers") or [])
        + list(browser.get("blockers") or [])
    )
    warnings = list(suites.get("warnings") or []) + list(e2e.get("warnings") or []) + list(non_functional.get("warnings") or []) + list(browser.get("warnings") or [])
    return {
        "phase": "P12",
        "part": "P12 Parts 1-4",
        "title": "Release confidence matrix with browser E2E, staging smoke and final evidence bundle",
        "strict": strict,
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "source": source,
        "browser_e2e_source": browser_source,
        "staging_smoke_source": staging_source,
        "release_evidence_source": evidence_source,
        "regression_suites": suites,
        "e2e_matrix": e2e,
        "non_functional_gates": non_functional,
        "browser_e2e": browser,
        "blockers": blockers,
        "warnings": warnings,
        "next_actions": [
            "Run the regression suites listed in docs/REGRESSION_SUITE_ORGANIZATION.md before release tagging.",
            "Run infra/scripts/local_e2e_smoke.sh against the deterministic demo dataset before release promotion.",
            "Generate the release evidence bundle with p12_release_evidence_bundle and attach it to the release record.",
            "Upload Playwright HTML reports and test-results artifacts from CI for release-manager evidence.",
            "Record manual evidence for accessibility, performance, browser/mobile and backup-restore gates before production onboarding.",
            "Keep P8/P9/P10/P11/P12 source-closeout commands in CI and add tenant-specific release checks before a real launch.",
        ],
    }


def _test_package_status(root: Path, package: str) -> dict[str, Any]:
    relative = Path("apps/api") / Path(package.replace(".", "/"))
    path = root / relative
    test_files = sorted(str(item.relative_to(root)) for item in path.glob("test*.py")) if path.exists() else []
    return {
        "package": package,
        "path": str(relative),
        "exists": path.exists(),
        "test_file_count": len(test_files),
        "test_files": test_files,
    }


def _source_marker_status(root: Path, marker: str) -> dict[str, Any]:
    return {"path": marker, "exists": (root / marker).exists()}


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
