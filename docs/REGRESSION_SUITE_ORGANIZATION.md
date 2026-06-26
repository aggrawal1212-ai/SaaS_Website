# Regression Suite Organization

This document defines how the SaaS platform regression suite is grouped for release confidence. It complements `docs/RELEASE_CONFIDENCE_TEST_MATRIX.md` and is checked by `p12_release_confidence_check`.

## Principles

Keep suites risk-based, not only folder-based. A release manager should be able to answer: which product risk is protected by this command, which tests must run, and whether remaining evidence is automated or manual.

Each suite should be stable enough for CI. Long-running, provider-specific, or destructive checks should be separated into staging-only scripts with explicit approval.

## Suite groups

### 1. Core service confidence

Packages:

```text
tests.local_qa
tests.local_mvp
```

Purpose: basic source and read-only QA command confidence.

### 2. Tenant isolation and RBAC

Packages:

```text
tests.tenant_isolation
tests.rbac
tests.accounts_rbac
```

Purpose: tenant boundaries, user-role management and sub-admin permission safety.

### 3. Public rendering, SEO, launch and search

Packages:

```text
tests.public_site
tests.search
tests.production_public_rendering
tests.production_launch
```

Purpose: public website routes, domain-aware SEO URLs, launch centre readiness and public search.

### 4. Import/export and academic master data

Packages:

```text
tests.academic_master
tests.production_import_export
```

Purpose: structured HEI data import, preview, validation and export confidence.

### 5. Compliance, documents and media lifecycle

Packages:

```text
tests.production_compliance_engine
tests.compliance_review
tests.disclosures
tests.documents
tests.production_media_lifecycle
```

Purpose: statutory disclosures, evidence freshness, document governance, upload hardening and media lifecycle.

### 6. Operations, billing, observability, support, security and privacy

Packages:

```text
tests.production_billing
tests.production_observability
tests.production_security
```

Purpose: plan limits, tenant health, alert/error lifecycle, support access records, security/privacy controls, CSP reports and production hardening.

### 7. Onboarding and deployment

Packages:

```text
tests.production_onboarding
tests.production_deployment
```

Purpose: onboarding handoff, tenant welcome flows, activation requests, deployment scaffolding and CI/CD source gates.

### 8. Frontend type/build gate

Commands:

```bash
cd apps/web
npm ci
npm run typecheck
npm run build
```

Purpose: verify Next.js route/component build confidence. P12 Part 1 does not introduce browser automation; that should be the next layer.

### 9. Phase closeout gates

Commands:

```bash
cd apps/api
python manage.py p8_launch_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p10_production_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p11_deployment_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Purpose: verify that production-readiness scaffolding remains source-controlled.

## CI expectations

The GitHub Actions CI workflow must keep the following marker jobs or steps:

```text
backend-system-check
backend-migration-check
backend-tests
frontend-typecheck
frontend-build
source-closeout-gates
release-confidence-matrix
```

The release-gate workflow must keep staging-first/manual-approval behaviour from P11 and should run P12 source/suite checks before promotion.

## Evidence discipline

Do not mark a release ready because a local machine passed a subset of tests. Record the commands, environment, commit SHA, release ID, and any manual evidence links in the release ticket. Manual checks should be converted to automated checks when they repeat often or block a release more than once.


## Browser E2E suite

`browser_e2e_accessibility_smoke` is the browser-facing suite for release confidence. It contains Playwright smoke specs for public pages, activation intake, tenant-admin welcome/dashboard pages, and platform operation pages. The source-only gate is always safe to run in CI; actual browser execution is opt-in for staging/release environments.

Source gate:

```bash
P12_E2E_SOURCE_ONLY=1 bash infra/scripts/production_p12_browser_e2e_check.sh
```

Browser gate:

```bash
cd apps/web
npm run e2e:public
```

## P12 Part 3 staging smoke suite

The staging smoke suite is source-gated by `python manage.py p12_release_confidence_check --staging-smoke-only` and can be executed locally with `bash infra/scripts/local_e2e_smoke.sh`. CI uploads Playwright reports and test-results artifacts when browser smoke execution is enabled.

## P12 Part 4 release evidence suite

The release evidence source gate validates the final artifact generation layer.

Commands:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --evidence-only --pretty --fail-on-blockers --settings=config.settings.test
```

Generated artifact command:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --pretty --settings=config.settings.test
```

Purpose: verify that release evidence, sign-off checklist, rollback reference capture, CI artifact upload, and release-gate bundle generation remain source-controlled.
