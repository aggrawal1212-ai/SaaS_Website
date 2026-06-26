# L8 Part 22 — Local Acceptance Failure Fix Pass

## Source baseline

- Baseline full source ZIP: `saas_website_source_20260620_l8_part21_final_local_docker_acceptance_fix.zip`
- Work directory: `/mnt/data/saas_l8p22`

## User-provided local failure evidence

The local PowerShell run showed these blockers:

1. `manage.py migrate` warned that `tenants` model changes were not represented in a migration.
2. `seed_local_acceptance` failed because `apply_preset_to_tenant()` raised `PublicNavigationItem.MultipleObjectsReturned` on duplicate top-level navigation rows in the existing local database.
3. Backend local-access tests reported:
   - blocked workflow module toggle returned `403` instead of reaching the intended `400` validation;
   - compliance assistant template was still visible when the Accreditation feature was not selected;
   - two runtime object-scope tests assumed list responses and failed when DRF returned paginated/enveloped payloads.
4. `npm run audit:route-scope` failed on `website/media/page.tsx: missing RouteScopeGuard`.
5. `npm run audit:local-acceptance` failed inside the web Docker container because the audit assumed a monorepo filesystem, while the web image only contains the web app.

## Files changed

- `apps/api/apps/tenants/migrations/0009_align_institution_type_max_length.py`
- `apps/api/apps/tenants/middleware.py`
- `apps/api/apps/website_config/services.py`
- `apps/api/apps/accounts/subadmin_access.py`
- `apps/api/tests/local_access/test_l8_runtime_object_scope.py`
- `apps/web/src/app/dashboard/website/media/page.tsx`
- `apps/web/scripts/audit-local-acceptance-readiness.mjs`
- `L8_PART22_LOCAL_ACCEPTANCE_FAILURE_FIX_CONTEXT.md`

## Implementation summary

### Tenant migration drift fixed

Added migration `tenants.0009_align_institution_type_max_length` to align `Tenant.institution_type` and `TenantActivationRequest.institution_type` with the current source model length and choices.

### Platform tenant resolution fixed for local acceptance/API support use

Updated `get_current_tenant()` so authenticated platform staff/superusers may resolve a tenant from `X-Tenant-Slug` / `HTTP_X_TENANT_SLUG` when the API is called through the base domain. Ordinary tenant users still rely on host/domain resolution or their active tenant membership.

This allows the blocked workflow-module toggle test to reach the intended module validation path rather than failing earlier with a generic tenant permission denial.

### Preset navigation seed idempotency fixed

Added `_get_or_create_preset_navigation_item()` in `apps/api/apps/website_config/services.py` and used it from `apply_preset_to_tenant()`.

Reason: PostgreSQL unique constraints treat `NULL` parent values as distinct, so old local DBs may contain duplicate top-level navigation rows. The helper selects the oldest logical match, deactivates exact duplicates, and returns a stable row instead of letting `get_or_create()` raise `MultipleObjectsReturned`.

### Sub-admin catalog fixed

Updated `_template_payload()` so the `compliance_assistant` template is hidden unless the `compliance` area is enabled by platform feature selection. This matches the intended rule that Accreditation/Compliance surfaces should not appear when only Admissions information is selected.

### Runtime object-scope tests hardened

Added `_response_rows()` helper to normalize plain-list and paginated/enveloped DRF response data before extracting row IDs.

### Route scope guard fixed

Added guarded compatibility route:

- `apps/web/src/app/dashboard/website/media/page.tsx`

It uses `RouteScopeGuard mode="tenant"` and renders the existing media dashboard client. This makes the route-scope audit pass even when an older local working tree had this route path referenced.

### Local acceptance audit fixed for Docker web container

Updated `audit-local-acceptance-readiness.mjs` to detect whether it is running in a full monorepo checkout or in the web-only Docker image. Repository-root checks are enforced when the repo root exists and skipped with notes when the script runs in the web-only container. Web-local checks and package script checks still run in both cases.

## Sandbox validation

The following checks passed in the sandbox:

```text
python -m py_compile changed backend/test files
python -m compileall -q apps/api/apps apps/api/tests/local_access
node scripts/audit-dashboard-route-guards.mjs
node scripts/audit-local-acceptance-readiness.mjs
node scripts/audit-working-page-copy.mjs
node scripts/audit-dashboard-access-metadata.mjs
node scripts/audit-editor-completion.mjs
node scripts/audit-content-manager-completion.mjs
node scripts/audit-content-manager-e2e.mjs
```

A web-only-container simulation of `audit-local-acceptance-readiness.mjs` also passed, confirming the Docker path-resolution issue is addressed.

## Required local re-run

After applying the ZIP, rerun from `D:\SaaS_Website`:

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

## Expected result after patch

The previously observed deterministic failures should be removed:

- no `tenants` missing-migration warning;
- `seed_local_acceptance` should not crash on duplicate navigation rows;
- `audit:route-scope` should pass;
- `audit:local-acceptance` should pass inside the web container;
- the four reported backend test failures/errors should be fixed or narrowed to new output if any remaining issue exists.

If local output still fails, continue from the exact new terminal output.
