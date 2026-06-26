# Release Confidence Test Matrix

This document is the P12 Part 1 release-confidence gate for the HEI SaaS platform. It converts the earlier phase closeouts into a test matrix that a release manager can execute before staging or production approval.

The matrix is intentionally source-controlled. The command `python manage.py p12_release_confidence_check` verifies that the suites, critical end-to-end scenarios, closeout commands and non-functional gates remain visible and organised.

## Release confidence rule

A release is not ready only because unit tests pass. Release confidence requires four layers:

1. regression suites mapped to platform risk areas;
2. critical end-to-end scenarios mapped to automated or manual evidence;
3. source closeout gates for P8/P9/P10/P11/P12;
4. manual non-functional evidence for accessibility, performance, browser/mobile behaviour and backup restore.

Local development may run the command without `--strict`. Staging and production approval should use strict mode after evidence is available.

## Regression suite matrix

| Suite key | Layer | Critical | Command |
| --- | --- | --- | --- |
| `unit_core_services` | Unit/service | Yes | `python manage.py test tests.local_qa tests.local_mvp --settings=config.settings.test -v 2` |
| `tenant_isolation_rbac` | API/security | Yes | `python manage.py test tests.tenant_isolation tests.rbac tests.accounts_rbac --settings=config.settings.test -v 2` |
| `public_rendering_search` | API/public | Yes | `python manage.py test tests.public_site tests.search tests.production_public_rendering tests.production_launch --settings=config.settings.test -v 2` |
| `import_export_master_data` | API/import | Yes | `python manage.py test tests.academic_master tests.production_import_export --settings=config.settings.test -v 2` |
| `compliance_media_governance` | API/governance | Yes | `python manage.py test tests.production_compliance_engine tests.compliance_review tests.disclosures tests.documents tests.production_media_lifecycle --settings=config.settings.test -v 2` |
| `billing_observability_security` | API/operations | Yes | `python manage.py test tests.production_billing tests.production_observability tests.production_security --settings=config.settings.test -v 2` |
| `onboarding_deployment` | API/release | Yes | `python manage.py test tests.production_onboarding tests.production_deployment --settings=config.settings.test -v 2` |
| `frontend_typecheck_build` | Frontend | Yes | `cd apps/web && npm ci && npm run typecheck && npm run build` |
| `closeout_commands` | Release gate | Yes | P8/P9/P10/P11/P12 source-closeout commands listed in `docs/REGRESSION_SUITE_ORGANIZATION.md` |

## Critical end-to-end scenario matrix

These scenarios are the minimum release-manager journey. P12 Part 1 maps them to existing test packages; the next P12 slice should convert the highest-value flows into browser automation.

| ID | Scenario | Current evidence mapping | Release status |
| --- | --- | --- | --- |
| E2E-01 | Super Admin creates institution | `tests.production_onboarding`, `tests.tenant_isolation` | Mapped |
| E2E-02 | Master Admin logs in | `tests.production_auth`, `tests.accounts_rbac` | Mapped |
| E2E-03 | Master Admin runs setup wizard | `tests.website_config`, `tests.production_onboarding` | Mapped |
| E2E-04 | Master Admin uploads master data | `tests.academic_master`, `tests.production_import_export` | Mapped |
| E2E-05 | Department pages are generated | `tests.academic_master`, `tests.public_site` | Mapped |
| E2E-06 | Branding is configured | `tests.website_config` | Mapped |
| E2E-07 | Homepage sections are edited | `tests.website_config`, `tests.public_site` | Mapped |
| E2E-08 | Media is uploaded | `tests.documents`, `tests.production_media_lifecycle` | Mapped |
| E2E-09 | Navigation/footer are configured | `tests.website_config` | Mapped |
| E2E-10 | Sub-admin is created and assigned one page | `tests.accounts_rbac`, `tests.production_auth` | Mapped |
| E2E-11 | Sub-admin edits only assigned page | `tests.production_auth`, `tests.accounts_rbac` | Mapped |
| E2E-12 | Master Admin publishes page | `tests.website_config`, `tests.public_site` | Mapped |
| E2E-13 | Launch Centre opens public site | `tests.production_launch`, `tests.website_config` | Mapped |
| E2E-14 | Public visitor searches website | `tests.search`, `tests.production_observability` | Mapped |

## Non-functional gates

### Accessibility gate

Before production approval, manually check the public homepage, a disclosure page, the tenant dashboard, the activation-request form and mobile navigation. Record browser, viewport and issue notes in the release ticket. The current P12 command reports this as manual-required evidence.

### Security gate

Run the P10 security closeout and dependency-scan record gate:

```bash
cd apps/api
python manage.py p10_security_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p10_production_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

### Performance gate

For staging, capture public homepage load, dashboard load, search response and document download timings. This is manual evidence in P12 Part 1 and can later be automated with a browser/load-testing tool.

### Browser and mobile gate

At minimum, test Chromium desktop, mobile viewport, and one non-Chromium browser before production onboarding. Record any rendering defects and whether they block launch.

### Backup restore gate

Before first real production onboarding, perform a restore rehearsal from the selected database backup/PITR mechanism. The release must record the backup timestamp, restore target, restore duration and verification result.

## Commands

Source-only gate:

```bash
cd apps/api
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Regression organisation gate:

```bash
cd apps/api
python manage.py p12_release_confidence_check --suites-only --pretty --fail-on-blockers --settings=config.settings.test
```

Full local release-confidence report:

```bash
cd apps/api
python manage.py p12_release_confidence_check --pretty --settings=config.settings.test
```

Strict staging/production report after manual evidence is available:

```bash
cd apps/api
python manage.py p12_release_confidence_check --strict --pretty --fail-on-blockers --settings=config.settings.production
```


## Browser E2E and accessibility smoke checks

P12 Part 2 introduces Playwright smoke specs under `apps/web/e2e/` and a dedicated guide in `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md`. The public smoke suite should run against every staging release candidate. Authenticated dashboard/platform smoke should run when credentials are available in CI/release secrets.

Required commands:

```bash
P12_E2E_SOURCE_ONLY=1 bash infra/scripts/production_p12_browser_e2e_check.sh
cd apps/web && npm run e2e:public
cd apps/web && E2E_ADMIN_EMAIL=<email> E2E_ADMIN_PASSWORD=<password> npm run e2e:dashboard
```

## P12 Part 3 seeded staging smoke evidence

Before release promotion, run the deterministic staging smoke workflow against the `demo` tenant or a staging tenant with equivalent data. Preserve `artifacts/p12/staging-smoke-handoff.json`, `apps/web/playwright-report`, and `apps/web/test-results` as release evidence.

## P12 Part 4 release evidence and sign-off

The final P12 release gate is the release evidence bundle. It aggregates the source closeout, regression matrix, browser E2E expectations, staging smoke handoff, manual gates, rollback reference, and sign-off checklist into a generated artifact.

Source gate:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --evidence-only --pretty --fail-on-blockers --settings=config.settings.test
```

Bundle generation:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle \
  --release-id <release-id> \
  --artifact-tag <immutable-artifact-tag> \
  --environment staging \
  --pretty \
  --settings=config.settings.test
```

The bundle must be attached to the release record together with Playwright artifacts, staging-smoke artifacts, and manual evidence notes.
