# L8 Part 27 — Institution Membership and Created-Institution Listing Fix

## Trigger
The user reported two local UI issues after L8 Part 26:

1. Institution admin login showed: “No institution dashboard is available for this login.” The screenshot showed `Institution Head · head@example.edu`.
2. Platform superuser onboarding page showed “No institutions loaded” / no created institutions even after creating institutions.

## Root cause addressed

### Institution dashboard access
The local base-domain dashboard relies on tenant resolution through the authenticated user. If the same admin email is reused for multiple created institutions, the user has multiple active tenant memberships. The backend intentionally did not choose one automatically, so `current_tenant` was null. The previous UI presented this as a dead end instead of letting the user choose which institution dashboard to open.

### Created institution listing
The platform onboarding overview endpoint could fail as a whole if one tenant’s handoff/detail generation failed. The frontend also swallowed overview load errors, making the institution list appear empty/unloaded without a useful recovery path.

## Source changes

### Backend
- `apps/api/apps/tenants/middleware.py`
  - Allows `X-Tenant-Slug` tenant resolution for authenticated non-platform users only when they have an active membership in that tenant.
  - Platform staff/superusers retain privileged explicit tenant resolution.
  - Unassigned tenant slugs are ignored for normal users.

- `apps/api/apps/tenants/onboarding.py`
  - Adds `_fallback_onboarding_handoff()`.
  - Makes `platform_onboarding_overview()` resilient per tenant: a broken/incomplete handoff for one tenant no longer blocks the entire created-institutions list.

- `apps/api/tests/local_access/test_l8_institution_membership_selection.py`
  - Adds regression coverage for multi-institution tenant users selecting a current tenant via `X-Tenant-Slug`.
  - Verifies unassigned tenant selection is not allowed for ordinary tenant users.

### Frontend
- `apps/web/src/lib/auth.ts`
  - Adds selected tenant slug local-storage support.
  - Sends `X-Tenant-Slug` for authenticated API requests when the user has selected an institution.
  - Clears selected tenant slug on login/logout.
  - Includes selected tenant slug in current-user cache key.

- `apps/web/src/app/dashboard/dashboard-client.tsx`
  - Replaces the dead-end no-tenant page with an institution chooser when the user has active memberships.
  - Clicking an institution stores the selected tenant slug and reloads `/dashboard`.

- `apps/web/src/lib/platform-admin.ts`
  - Adds `fetchPlatformTenantList()` fallback using `/api/v1/tenants/`.

- `apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`
  - Adds fallback overview construction from the basic tenant list.
  - Does not silently swallow institution list loading errors anymore.
  - Shows a clear empty/recoverable message when no created institutions are available.

- `apps/web/src/lib/api-client.ts`
  - Updates internal comment to reflect server-verified explicit tenant slug selection.

## Validation in sandbox
- Python syntax compile passed for changed backend/test files.
- Full Django tests could not be run in this sandbox because Django is not installed.
- Full frontend typecheck could not be run in this sandbox because node_modules are not present.

## Local commands
```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py test tests.local_access.test_l8_institution_membership_selection --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```

## Manual verification
1. Log in as an institution admin that has more than one institution membership, such as the repeated `head@example.edu` account used during repeated test onboarding.
2. Open `/dashboard`.
3. Expected: the page shows institution choices, not a dead-end “No institution dashboard” card.
4. Click an institution.
5. Expected: dashboard opens with that tenant’s context.
6. Log in as platform superuser and open `/dashboard/platform/tenants`.
7. Expected: created institutions are visible. If full onboarding handoff details fail for a tenant, the tenant still appears with fallback details.
