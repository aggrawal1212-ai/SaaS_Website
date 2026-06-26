# L1 Part 1 — Platform Onboarding Context

Date: 2026-06-16
Base source: `saas_website_source_20260616_l0_part2_local_setup_reliability.zip`
Patch focus: local platform-superuser to institution master-admin onboarding.

## Scope completed

1. Strengthened platform onboarding API validation:
   - normalizes and validates institution slugs before creation;
   - rejects duplicate normalized slugs;
   - rejects use of platform superuser/support email as the first institution master-admin email;
   - fails clearly if platform seed data is missing instead of creating a master admin without the `TENANT_ADMIN` role.

2. Confirmed explicit creation flow creates required tenant defaults:
   - `Tenant`;
   - `TenantSettings`;
   - `TenantTheme`;
   - tenant module rows;
   - `WebsiteConfig` and preset data;
   - first master-admin `User`;
   - active `TenantUserMembership`;
   - `TENANT_ADMIN` membership role assignment;
   - automatic local platform subdomain fallback.

3. Improved handoff payload and markdown export:
   - absolute login URL using `FRONTEND_BASE_URL`;
   - absolute master-admin dashboard URL;
   - absolute welcome checklist URL;
   - absolute public preview URL;
   - API URLs for handoff markdown and starter data package using `API_PUBLIC_URL`;
   - master-admin first-login instructions;
   - explicit password safety note: passwords are not returned in handoff payloads or markdown exports.

4. Improved platform onboarding UI:
   - success state now shows master-admin email, login URL, dashboard URL, public preview URL, handoff status and password handoff note;
   - onboarding pipeline cards now show login/welcome references;
   - frontend API errors now show DRF field validation details instead of only generic 400 status messages.

5. Added stronger tests for:
   - master-admin membership and `TENANT_ADMIN` role assignment;
   - explicit tenant defaults from onboarding;
   - local subdomain fallback creation;
   - handoff URL correctness;
   - password not being returned;
   - platform email rejection for tenant master admin;
   - normalized slug duplicate rejection;
   - read-only handoff detail/export not creating onboarding/settings/theme records.

## Files changed

- `apps/api/apps/tenants/onboarding.py`
- `apps/api/apps/tenants/serializers.py`
- `apps/api/tests/production_onboarding/test_p11_part1_onboarding_activation.py`
- `apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`
- `apps/web/src/lib/api-client.ts`
- `apps/web/src/lib/platform-admin.ts`
- `docs/LOCAL_TESTING_GUIDE.md`
- `docs/MASTER_ADMIN_USER_FLOW.md`

## Validation performed

Backend:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_onboarding.test_p11_part1_onboarding_activation tests.production_onboarding.test_p11_part2_tenant_welcome tests.production_onboarding.test_p11_part3_activation_requests tests.tenant_isolation.test_tenant_onboarding --settings=config.settings.test -v 2 --keepdb
```

Result:

- system check passed;
- no model/migration changes detected;
- 15 targeted onboarding/welcome/activation/tenant-isolation tests passed.

Frontend:

```bash
cd apps/web
npm ci
npm run typecheck
```

Result: TypeScript typecheck passed.

## Local commands for user

Apply the changed-files ZIP over the current L0 Part 2 project, then run:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Optional demo refresh:

```cmd
docker compose run --rm api python manage.py seed_demo_local
docker compose run --rm api python manage.py verify_local_setup --include-demo
```

Manual smoke:

1. Login at `http://localhost:3000/auth/login` as platform superuser.
2. Open `/dashboard/platform/tenants`.
3. Create a new institution using a unique slug and a master-admin email different from the platform superuser email.
4. Confirm the success panel shows login URL, dashboard URL, public preview URL and handoff status.
5. Download handoff markdown and starter package from the onboarding pipeline card.
6. Sign out and login as the new institution master admin.
7. Confirm `/dashboard` shows tenant website-builder cards, not platform-only operations.

## Notes for next phase

Next phase: `L1 Part 2 — Master admin first login and welcome flow`.

Focus areas:

- verify login as newly created master admin using fresh onboarding output;
- verify `/dashboard/welcome` and checklist links;
- ensure Start Website is primary call-to-action;
- ensure no platform-only cards appear for tenant master admin;
- add/repair frontend route checks for first-login package.
