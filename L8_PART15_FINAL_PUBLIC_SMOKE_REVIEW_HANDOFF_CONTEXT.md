# L8 Part 15 — Final Public Smoke Review and Handoff Packaging

Date: 2026-06-20
Project: SaaS Website Builder for Indian HEIs
Source baseline: `saas_website_source_20260620_l8_part14_public_mobile_responsive_accessibility.zip`
Output source: `saas_website_source_20260620_l8_part15_final_public_smoke_handoff.zip`

## Scope

This phase closes the L8 public-facing polish sequence with a final browser-smoke layer and local handoff documentation. The work remains local-first and website-builder-only.

No ERP modules were added. Admissions remains public-information-only. No applicant accounts, payment, merit list, counselling, exam ERP, student ERP, faculty ERP, LMS, hostel, library transaction, placement, alumni, grievance or inventory workflow was introduced.

## Changes made

### 1. Final public Playwright smoke spec

Added:

- `apps/web/e2e/public-final-smoke.spec.ts`

The spec checks representative public routes for:

- public pages listing and published page detail rendering;
- disclosure listing and disclosure detail rendering;
- basic accessibility smoke through the existing helper;
- clean 404 behavior for unknown public routes;
- clean 404 behavior for a missing structured public page.

### 2. Final public E2E script

Updated:

- `apps/web/package.json`

Added:

```json
"e2e:public-final": "playwright test --config=playwright.config.ts e2e/public-site.smoke.spec.ts e2e/institution-type-sample-sites.smoke.spec.ts e2e/public-final-smoke.spec.ts"
```

This groups the existing public-site smoke suite, institution-type sample-site suite and new final public detail/404 smoke spec.

### 3. Local test helper update

Updated:

- `infra/scripts/local_start_and_test.ps1`

The helper now runs:

- frontend typecheck;
- working-page copy audit;
- final public E2E smoke;
- dashboard E2E smoke, unless `-SkipE2E` is passed.

### 4. Documentation updates

Updated:

- `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`

Added:

- `docs/L8_FINAL_PUBLIC_SMOKE_REVIEW_AND_HANDOFF.md`

The final handoff document records the local final acceptance sequence, final public smoke command, manual public review checklist and current L8 handoff state.

## Validation performed in sandbox

The sandbox does not include project `node_modules`, so Docker-based `npm run typecheck` and browser execution must be run locally. Source-level validation was performed:

```text
node scripts/audit-working-page-copy.mjs
Working-page copy audit passed.
```

```text
Parsed 169 TS/TSX files successfully.
```

```text
python3 -m json.tool apps/web/package.json
package.json valid
```

## Local validation commands

Run from Windows PowerShell after extracting the full source ZIP into `D:\SaaS_Website`:

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run e2e:public-final
docker compose run --rm web npm run e2e:dashboard
docker compose ps
```

One-command local helper:

```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\local_start_and_test.ps1
```

Faster helper without browser E2E:

```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\local_start_and_test.ps1 -SkipE2E
```

## Changed files

- `apps/web/e2e/public-final-smoke.spec.ts`
- `apps/web/package.json`
- `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md`
- `docs/L8_FINAL_PUBLIC_SMOKE_REVIEW_AND_HANDOFF.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `infra/scripts/local_start_and_test.ps1`
- `L8_PART15_FINAL_PUBLIC_SMOKE_REVIEW_HANDOFF_CONTEXT.md`

## Next recommended work

Do a local browser review using the provided commands. After browser feedback, the next likely phase should be selected from observed issues rather than expanding scope blindly. Sensible options are:

- dashboard CRUD polish pass;
- deeper sample content refinement;
- platform/institution admin workflow walkthrough corrections;
- final pilot-demo preparation.
