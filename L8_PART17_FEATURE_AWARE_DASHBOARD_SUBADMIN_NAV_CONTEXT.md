# L8 Part 17 — Feature-Aware Dashboard and Sub-Admin-Aware Navigation

Date: 2026-06-20  
Baseline source: `saas_website_source_20260620_l8_part16_dashboard_route_scope_guard.zip`  
Output source: `saas_website_source_20260620_l8_part17_feature_aware_dashboard_subadmin_nav.zip`

## Goal

Make the tenant dashboard and dashboard route access match:

1. the institution feature set selected by the platform superuser; and
2. the signed-in user's assigned sub-admin scope.

This phase keeps the project within the SaaS Website Builder scope. It does not add ERP workflows, applicant workflows, payment workflows, LMS, hostel, library transaction, placement, alumni, grievance or inventory modules.

## What changed

### Backend current-user context

Updated `apps/api/apps/accounts/views.py` so `/api/v1/auth/me/` now includes:

- `feature_access`: the hierarchy-aware selected feature/surface payload from `hierarchy_feature_access_payload()`;
- `subadmin_scope`: the runtime no-code sub-admin scope payload from `subadmin_runtime_scope_payload()`.

This lets the frontend use backend-owned feature and sub-admin scope data instead of hardcoding assumptions.

### Backend tests

Updated `apps/api/tests/local_access/test_l8_subadmin_feature_aware_access.py` with coverage that verifies:

- `/api/v1/auth/me/` exposes selected feature access for dashboard filtering;
- `/api/v1/auth/me/` exposes assigned sub-admin area keys and assigned page IDs for a scoped sub-admin.

### Frontend access metadata

Updated these files:

- `apps/web/src/lib/auth.ts`
- `apps/web/src/lib/permissions.ts`
- `apps/web/src/lib/product-ux.ts`
- `apps/web/src/lib/dashboard-access.ts`

New frontend access logic includes:

- permission checks: any/all permission matching;
- feature-surface checks such as `admissions_information` and `accreditation_disclosures`;
- object-scoped sub-admin checks using assigned area keys;
- a central route-rule catalog for tenant dashboard working routes.

### Tenant dashboard filtering

Updated `apps/web/src/app/dashboard/dashboard-client.tsx` so tenant dashboard cards are filtered by:

- required role permissions;
- selected platform feature surfaces;
- assigned sub-admin area keys;
- whether a route is administrator-only.

This prevents sub-admins from seeing broad admin tiles such as Start Website, Sub-admins, activity log, advanced users and site settings.

### Route guard hardening

Updated `apps/web/src/components/RouteScopeGuard.tsx` so guarded tenant routes now check central route access rules after confirming tenant context. Manual visits to out-of-scope dashboard routes now show a clean assigned-access message instead of relying on backend errors alone.

### Source audit

Added `apps/web/scripts/audit-dashboard-access-metadata.mjs` and package script:

```powershell
docker compose run --rm web npm run audit:dashboard-access
```

The audit verifies that tenant dashboard route pages have a matching access rule and ordinary dashboard cards include permission/feature metadata.

### Command docs

Updated:

- `LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`

Both now mention the dashboard access metadata audit.

## Validation performed in sandbox

The following source-level checks were run successfully:

```text
python3 -m py_compile apps/api/apps/accounts/views.py apps/api/tests/local_access/test_l8_subadmin_feature_aware_access.py
node --check apps/web/scripts/audit-dashboard-access-metadata.mjs
node --check apps/web/scripts/audit-dashboard-route-guards.mjs
node --check apps/web/scripts/audit-working-page-copy.mjs
cd apps/web && node scripts/audit-dashboard-route-guards.mjs
cd apps/web && node scripts/audit-dashboard-access-metadata.mjs
cd apps/web && node scripts/audit-working-page-copy.mjs
package.json valid
```

Result:

```text
Dashboard route-scope audit passed.
Dashboard access metadata audit passed.
Working-page copy audit passed.
```

## Validation not run in sandbox

Full Django tests, Docker, TypeScript typecheck and Playwright browser tests could not be executed in this sandbox because Django, node modules, Docker runtime and browser binaries are not available here. Run them locally through Docker.

## Local test commands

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
docker compose run --rm web npm run e2e:dashboard
```

## Next recommended phase

L8 Part 18 — Core Website Editor Completion.

Focus on editor-level correctness and polish for:

- setup wizard;
- branding;
- homepage sections;
- structured pages;
- navigation/footer;
- public content;
- documents/media;
- gallery;
- disclosures;
- admissions information.

Priority checks for that phase:

- consistent form validation;
- human-readable backend error display;
- destructive action confirmation;
- save buttons disabled during submission;
- public preview links after publish/update;
- consistent loading/empty/success/error states.
