# L8 Part 16 — Dashboard Route-Scope Guard Hardening

Date: 2026-06-20
Baseline source: `saas_website_source_20260620_l8_part15_final_public_smoke_handoff.zip`

## Objective

This phase starts the implementation plan created after the detailed page-by-page completion analysis. It fixes a concrete source-backed gap: many dashboard working pages were protected only indirectly by client/API calls, not by a common top-level tenant/platform route-context guard.

## Changes made

- Added `RouteScopeGuard mode="tenant"` to unguarded institution dashboard pages.
- Added `RouteScopeGuard mode="platform"` to the platform pilot walkthrough page.
- Kept `/dashboard` unwrapped because `DashboardClient` already handles platform-vs-institution context.
- Added `apps/web/scripts/audit-dashboard-route-guards.mjs`.
- Added `npm run audit:route-scope`.
- Updated local command docs to include the new audit.
- Added two completion planning documents:
  - `docs/PROJECT_COMPLETION_PAGE_BY_PAGE_ANALYSIS_20260620.md`
  - `docs/PROJECT_COMPLETION_IMPLEMENTATION_GUIDE_20260620.md`

## Dashboard route guard coverage after patch

All dashboard `page.tsx` routes except `/dashboard/page.tsx` now contain `RouteScopeGuard` with the expected mode:

- platform routes: `mode="platform"`
- all other dashboard working routes: `mode="tenant"`

## Validation performed in sandbox

```text
Dashboard route-scope audit passed.
Working-page copy audit passed.
Parsed 158 TS/TSX files successfully.
python compile ok
package valid
```

## Local validation commands

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run e2e:dashboard
```

## Recommended next phase

**L8 Part 17 — Feature-Aware Dashboard and Sub-Admin-Aware Navigation**

Use backend hierarchy feature access and sub-admin profile data to filter dashboard tiles and visible navigation by:

- platform-selected features;
- current user's role;
- current sub-admin assigned areas/pages.
