# L8 Part 28 — Platform Listing, Logout Visibility, and Local Speed Fix

## User-reported issues

1. Platform superuser page `/dashboard/platform/tenants` still shows: `Could not load created institutions. Retry after refreshing the page.`
2. Logout button is not consistently visible from dashboard sub-pages.
3. Local website/dashboard loading is slow and should be smoother.

## Source-backed fixes implemented

### 1. Created-institution list resilience

Changed `apps/web/src/lib/platform-admin.ts`:
- `fetchPlatformTenantList()` now normalizes both plain-list and paginated DRF responses using `listResults()`.
- This fixes fallback list rendering when `/api/v1/tenants/` returns `{ count, next, previous, results }` instead of a raw array.

Changed `apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`:
- `loadOverview()` now loads created institutions and activation requests independently.
- If activation requests fail, created institutions can still render.
- If detailed onboarding overview fails, the page falls back to the basic tenant list.
- Removed user-facing blocked behaviour caused by a secondary endpoint failure.

### 2. Visible logout from dashboard pages

Added `apps/web/src/components/DashboardActionDock.tsx`:
- Persistent floating actions: Dashboard, Continue website, Logout.
- Logout clears auth tokens and redirects to `/auth/login`.

Changed `apps/web/src/app/dashboard/layout.tsx`:
- Uses the new client-side dock instead of static links.
- Adds bottom padding so the dock does not cover lower form controls.

### 3. Local speed/smoothness hardening

Changed `apps/web/src/lib/auth.ts`:
- Increased current-user cache window from 30 seconds to 120 seconds to reduce repeated `/auth/me/` calls while navigating dashboard pages.

Changed `apps/web/src/lib/api-client.ts` and `docker-compose.yml`:
- Added `NEXT_PUBLIC_API_URL=auto` behavior.
- Host/manual browser runs resolve API to `http://localhost:8000`.
- Docker E2E/browser runs served from `http://web:3000` resolve API to `http://api:8000`.
- This avoids broken client-side API calls during Docker E2E while preserving normal local browser access.

Changed `apps/web/Dockerfile`:
- Uses Next.js Turbo dev mode via `npm run dev -- --turbo --hostname 0.0.0.0`.

Changed `docker-compose.yml`:
- Added `NEXT_TELEMETRY_DISABLED=1`.

### 4. Documentation

Updated:
- `README.md`
- `LOCAL_POWERSHELL_COMMANDS.md`

## Validation performed in sandbox

Passed:
- `node scripts/audit-working-page-copy.mjs`
- `node scripts/audit-dashboard-route-guards.mjs`
- `node scripts/audit-dashboard-access-metadata.mjs`
- `node scripts/audit-editor-completion.mjs`
- `node scripts/audit-content-manager-completion.mjs`
- `node scripts/audit-content-manager-e2e.mjs`
- `node scripts/audit-local-acceptance-readiness.mjs`
- `node scripts/audit-playwright-docker.mjs`
- basic TS/TSX syntax-balance check for changed frontend files
- `package.json` JSON validation
- `docker-compose.yml` auto API URL presence check

Full Docker typecheck and browser E2E must still be run locally.

## Local commands to run

```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:playwright-docker
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```

## Manual checks

```powershell
Start-Process "http://localhost:3000/dashboard/platform/tenants"
Start-Process "http://localhost:3000/dashboard"
```

Expected:
- Platform page should show created institutions, or a partial-warning while still showing the basic tenant rows.
- Dashboard sub-pages should show Dashboard, Continue website and Logout buttons.
- Local navigation should feel smoother after initial page compilation.
