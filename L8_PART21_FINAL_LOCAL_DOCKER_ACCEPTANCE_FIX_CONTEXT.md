# L8 Part 21 — Final Local Docker Acceptance Fix Pass

Date: 2026-06-20
Project: SaaS_Website
Baseline source ZIP: `saas_website_source_20260620_l8_part20_content_manager_e2e_local_acceptance.zip`

## Objective

Harden the final local Docker acceptance path so the documented authenticated E2E commands do not silently skip critical checks because required platform-admin and tenant-admin credentials are missing.

This phase does not add ERP features, admission workflow, deployment/provider work, or production-setting changes. It only strengthens local acceptance data, E2E defaults, scripts, docs, and source-level checks.

## Source-backed issue found

L8 Part 20 added authenticated dashboard and content-manager E2E coverage, but the local command sequence still primarily used `seed_platform` / `seed_demo_local` and did not guarantee both account types needed by the E2E matrix:

- platform staff/superuser for `/dashboard/platform/*` smoke tests;
- tenant admin for `/dashboard/website`, content-manager and editor route matrix.

Also, `docker compose run --rm web npm run e2e:*` did not provide deterministic E2E credential environment defaults to the web container.

## Implemented changes

### Backend

Added:

- `apps/api/apps/core/management/commands/seed_local_acceptance.py`

This idempotent local-only command:

- calls `seed_demo_local`;
- guarantees demo tenant `demo` exists;
- creates/resets `platform-admin@example.com / Demo@12345`;
- marks the platform user active, staff, platform staff and superuser;
- creates/resets `demo-admin@example.com / Demo@12345`;
- guarantees demo tenant admin membership and `TENANT_ADMIN` role;
- disables demo tenant login access-code requirement for local acceptance;
- prints exact PowerShell E2E variables for manual override.

Updated:

- `apps/api/apps/core/management/commands/seed_staging_smoke_data.py`
- `apps/api/apps/core/staging_smoke.py`
- `apps/api/apps/core/management/commands/smoke_local.py`
- `apps/api/apps/core/management/commands/local_mvp_report.py`
- `apps/api/apps/core/management/commands/verify_local_setup.py`

The local/staging smoke metadata now separates platform-admin and tenant-admin credentials instead of using the tenant admin for platform smoke tests.

Added backend test:

- `apps/api/tests/local_access/test_l8_local_acceptance_seed.py`

It verifies deterministic local acceptance users, roles, passwords and staging-smoke E2E environment payload.

### Frontend / E2E

Updated:

- `apps/web/e2e/helpers/navigation.ts`

Default E2E credentials are now local-acceptance defaults:

- platform: `platform-admin@example.com / Demo@12345`
- tenant admin: `demo-admin@example.com / Demo@12345`

Updated:

- `apps/web/package.json`

Added:

- `npm run audit:local-acceptance`
- hardened `npm run e2e:local-acceptance` so it runs all source audits before the public, dashboard and content-manager E2E suites.

Added:

- `apps/web/scripts/audit-local-acceptance-readiness.mjs`

This audit checks that:

- `seed_local_acceptance.py` exists;
- Docker Compose carries default E2E credentials;
- local command docs mention `seed_local_acceptance` and `e2e:local-acceptance`;
- Playwright navigation helper has deterministic local tenant-admin defaults;
- `package.json` has local-acceptance audit and final E2E script wiring.

### Docker / local scripts

Updated:

- `docker-compose.yml`
- `.env.example`
- `Makefile`
- `infra/scripts/local_setup.sh`
- `infra/scripts/local_backend_smoke.sh`
- `infra/scripts/local_full_qa.sh`
- `infra/scripts/local_e2e_smoke.sh`

Docker web container now receives default local E2E variables. Local setup/smoke scripts use `seed_local_acceptance` for deterministic data. The local E2E smoke runner now exports separate platform and tenant-admin credentials and includes content-manager E2E after dashboard E2E.

### Documentation

Updated:

- `README.md`
- `LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md`
- `docs/LOCAL_ACCEPTANCE_CHECKLIST.md`
- `docs/LOCAL_TESTING_GUIDE.md`
- `docs/STAGING_SMOKE_DATA_AND_E2E_RUNNER.md`

Documentation now directs local users to run `seed_local_acceptance` and uses the deterministic local E2E accounts consistently.

## Validation performed in sandbox

Commands/checks run successfully:

```text
Working-page copy audit passed.
Dashboard route-scope audit passed.
Dashboard access metadata audit passed.
Editor completion audit passed.
Content manager completion audit passed.
Content manager E2E audit passed.
Local acceptance readiness audit passed.
package.json valid
Parsed 169 TS/TSX files successfully.
MJS syntax ok
python compile ok
```

Full Docker, Django test execution and Playwright browser execution were not run in this sandbox because Docker/runtime dependencies and browser binaries are unavailable here.

## Local validation commands

Run from `D:\SaaS_Website` after applying the L8 Part 21 source ZIP:

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py seed_local_acceptance
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose run --rm api python manage.py test tests.local_access.test_l8_local_acceptance_seed tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run audit:editor-completion
docker compose run --rm web npm run audit:content-manager-completion
docker compose run --rm web npm run audit:content-manager-e2e
docker compose run --rm web npm run audit:local-acceptance
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```

## Next recommended phase

L8 Part 22 should be driven by the actual local command output. If all acceptance commands pass, the next work should be final manual browser walkthrough and UX fixes only. If any command fails, fix those exact failures first rather than expanding scope.
