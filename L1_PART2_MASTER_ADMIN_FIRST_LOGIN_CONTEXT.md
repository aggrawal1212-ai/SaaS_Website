# L1 Part 2 — Master Admin First Login and Welcome Flow Context

Date: 2026-06-16
Base source: `saas_website_source_20260616_l1_part1_platform_onboarding.zip`
Output source: `saas_website_source_20260616_l1_part2_master_admin_first_login.zip`

## Product scope preserved

This patch stays within the HEI SaaS Website Builder local-first scope. It does not expand ERP modules, full admissions, deployment, provider or production hardening work.

## Goal

Stabilize the institution master-admin first-login experience after platform onboarding:

1. Tenant master admin should land on a website-builder dashboard.
2. Start Website should be the primary first action.
3. `/dashboard/welcome` should load only for users with a valid institution tenant context.
4. Checklist links should point only to tenant-accessible routes.
5. Platform-only screens should remain hidden from tenant users.
6. Platform superuser without tenant context should not access tenant welcome APIs.

## Changes made

### Frontend

- `apps/web/src/components/RouteScopeGuard.tsx`
  - Tightened tenant context fallback: a membership is used only when the user has exactly one active membership.
  - This aligns frontend routing with backend `get_current_tenant()` behavior and avoids silently choosing the first tenant for multi-tenant accounts.

- `apps/web/src/app/dashboard/dashboard-client.tsx`
  - Uses the same one-membership-only tenant fallback.
  - Promotes Start Website as a primary dashboard header action for institution master admins.
  - Changes the first-login checklist banner to show Start Website as the primary call-to-action and Welcome Checklist as secondary.
  - Keeps platform operations separate for platform users without tenant context.

- `apps/web/src/app/dashboard/welcome/page.tsx`
  - Wraps the welcome page in `RouteScopeGuard mode="tenant"` so the page does not call tenant welcome APIs without a tenant context.

- `apps/web/src/app/dashboard/welcome/welcome-client.tsx`
  - Adds Start Website as the first header action.
  - Clarifies that Start Website is the first required action for a new institution.

### Backend

- `apps/api/apps/tenants/onboarding.py`
  - Welcome checklist no longer links tenant users to `/dashboard/platform/billing`.
  - The plan/usage checklist item is now informational and routes to `/dashboard/modules`.
  - Academic directory wording now clarifies that it is basic public website directory content, not full Faculty ERP or Student ERP.
  - Removed a duplicate `title` key from the help-card payload.

- `apps/api/tests/production_onboarding/test_p11_part2_tenant_welcome.py`
  - Added a test to confirm welcome checklist action URLs do not point to `/dashboard/platform/*` routes.
  - Added a test to confirm a platform user without tenant context receives 403 from the tenant welcome endpoint.

### Docs

- `docs/MASTER_ADMIN_USER_FLOW.md`
  - Added L1 Part 2 first-login expectations and manual checks.

- `docs/LOCAL_TESTING_GUIDE.md`
  - Added L1 Part 2 master-admin first-login test path and validation commands.

- `docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md`
  - Recorded L1 Part 2 status, closed items and remaining manual verification.

## Validation performed

Backend:

```bash
cd apps/api
python -m pip install -q -r requirements/local.txt
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_onboarding.test_p11_part2_tenant_welcome --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_onboarding.test_p11_part1_onboarding_activation tests.production_onboarding.test_p11_part2_tenant_welcome tests.production_onboarding.test_p11_part3_activation_requests tests.tenant_isolation.test_tenant_onboarding --settings=config.settings.test -v 2 --keepdb
```

Result:

- System check passed.
- No migrations/model changes detected.
- L1 Part 2 welcome tests passed: 6 tests.
- Targeted onboarding/activation/tenant-isolation tests passed: 17 tests.

Frontend:

```bash
cd apps/web
npm ci
npm run typecheck
```

Result: TypeScript typecheck passed.

## Not performed in sandbox

- Docker Compose run against the user's persistent local PostgreSQL volume.
- Manual browser click-through after patch extraction.
- Full test suite.

## Commands for local verification

From repository root after applying this patch:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Optional demo verification:

```cmd
docker compose run --rm api python manage.py seed_demo_local
docker compose run --rm api python manage.py verify_local_setup --include-demo
```

Manual smoke:

```text
1. Login at http://localhost:3000/auth/login as platform superuser.
2. Open /dashboard and confirm only platform operations are visible.
3. Open /dashboard/platform/tenants and create a new institution/master-admin.
4. Logout.
5. Login as the new master admin.
6. Confirm /dashboard shows Start Website prominently.
7. Open /dashboard/welcome.
8. Confirm the checklist loads.
9. Confirm checklist Open buttons do not route to /dashboard/platform/*.
10. Open /dashboard/website/setup from both dashboard and welcome page.
```

## Next recommended phase

L2 Part 1 — Start Website wizard completion.

Rationale: L1 Part 2 now routes the master admin to Start Website as the primary action. The next likely source of local functional errors is the setup wizard itself: preset loading, form save, generated pages/navigation/homepage sections and public preview after setup.
