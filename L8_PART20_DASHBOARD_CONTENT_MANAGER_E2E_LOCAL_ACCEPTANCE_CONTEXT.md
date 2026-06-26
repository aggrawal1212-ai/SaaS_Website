# L8 Part 20 — Dashboard Content-Manager E2E Coverage and Local Acceptance Hardening

Date: 2026-06-20  
Source base: `saas_website_source_20260620_l8_part19_content_manager_editor_completion.zip`  
Phase output: `saas_website_source_20260620_l8_part20_content_manager_e2e_local_acceptance.zip`

## Purpose

This phase continues the project-completion implementation guide after L8 Part 19. The goal was not to add new SaaS/ERP features. The goal was to harden local acceptance around the already-completed content-manager/editor surfaces so that local testing catches broken authenticated editor routes before review.

## Scope implemented

### 1. Authenticated tenant-admin content-manager E2E coverage

Added a new Playwright smoke spec:

- `apps/web/e2e/content-manager-dashboard.smoke.spec.ts`

The spec logs in with a tenant-admin credential set and verifies the core content-manager route matrix:

- `/dashboard/website`
- `/dashboard/website/branding`
- `/dashboard/website/homepage`
- `/dashboard/website/homepage/sections`
- `/dashboard/website/pages`
- `/dashboard/website/navigation`
- `/dashboard/public-content`
- `/dashboard/documents`
- `/dashboard/gallery`
- `/dashboard/disclosures`
- `/dashboard/admissions`

For each route it checks:

- route returns a successful HTTP response;
- an expected heading is visible;
- expected editor/content-manager text is present;
- assigned-access denial copy is not shown;
- internal implementation copy such as Docker/local testing/handoff copy is not shown;
- the existing basic accessibility helper passes.

### 2. Tenant-admin E2E credential helper

Updated:

- `apps/web/e2e/helpers/navigation.ts`

Added:

- `E2E_TENANT_ADMIN_EMAIL`
- `E2E_TENANT_ADMIN_PASSWORD`
- `loginWithCredentials(...)`
- `loginAsTenantAdminIfProvided(...)`

The tenant-admin credentials fall back to `E2E_ADMIN_EMAIL` and `E2E_ADMIN_PASSWORD` for compatibility, but a real tenant admin account is preferred for the content-manager suite.

### 3. New npm scripts

Updated:

- `apps/web/package.json`

Added:

```bash
npm run e2e:content-manager
npm run e2e:local-acceptance
npm run audit:content-manager-e2e
```

`e2e:local-acceptance` runs public-final, authenticated dashboard and content-manager suites together.

### 4. Source-only audit for content-manager E2E coverage

Added:

- `apps/web/scripts/audit-content-manager-e2e.mjs`

This audit verifies that the content-manager route matrix, tenant-admin credential helper and package scripts are present. It is intentionally source-only so it can run in the sandbox and in local preflight without browser binaries.

### 5. Local acceptance command hardening

Updated:

- `infra/scripts/local_start_and_test.ps1`
- `LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md`

The PowerShell helper now runs:

```powershell
docker compose run --rm web npm run audit:content-manager-e2e
```

and, unless `-SkipE2E` is used:

```powershell
docker compose run --rm web npm run e2e:content-manager
```

## Explicitly not changed

- No backend model changes.
- No migrations.
- No business-rule changes.
- No hierarchy logic changes.
- No access-code logic changes.
- No public rendering contract changes.
- No ERP/admission workflow expansion.

## Sandbox validation performed

From `apps/web`:

```bash
node scripts/audit-content-manager-e2e.mjs
node scripts/audit-content-manager-completion.mjs
node scripts/audit-editor-completion.mjs
node scripts/audit-dashboard-access-metadata.mjs
node scripts/audit-dashboard-route-guards.mjs
node scripts/audit-working-page-copy.mjs
node --check scripts/audit-content-manager-e2e.mjs
```

Results:

```text
Content manager E2E audit passed.
Content manager completion audit passed.
Editor completion audit passed.
Dashboard access metadata audit passed.
Dashboard route-scope audit passed.
Working-page copy audit passed.
package.json valid
Changed TS parse check passed.
```

Full Docker `npm run typecheck` and actual Playwright browser execution were not run in the sandbox because it does not include project `node_modules`, Docker runtime or browser binaries.

## Local validation commands

Run from Windows PowerShell:

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run audit:editor-completion
docker compose run --rm web npm run audit:content-manager-completion
docker compose run --rm web npm run audit:content-manager-e2e
docker compose run --rm web npm run e2e:dashboard
docker compose run --rm web npm run e2e:content-manager
```

If Playwright browsers are missing:

```powershell
docker compose run --rm web npm run e2e:install
```

## Recommended next phase

L8 Part 21 — Final Local Docker Acceptance Fix Pass.

This should not blindly add more features. It should be driven by the actual local output of:

```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\local_start_and_test.ps1
```

or the explicit command sequence above. Fix any failing migration, typecheck, backend test or Playwright output first.
