# L8 Part 29 — Public E2E Seed, Typecheck and Migration Fix

## Source baseline
- Started from `saas_website_source_20260621_l8_part28_platform_listing_logout_speed.zip`.

## User terminal failures addressed
- `tenants` app still had model changes without a migration.
- TypeScript failed in `platform-tenant-onboarding-client.tsx` because `needs_setup` appeared twice in one object literal.
- TypeScript failed in `platform-admin.ts` because the tenant list fallback accepted `{ results: Tenant[] }` but `listResults()` expects either an array or a complete `PaginatedResponse<T>`.
- Public E2E ran without guaranteed institution-type sample tenants and produced many `/sample-...` 500/404 failures.
- Public E2E had false timeouts caused by `networkidle` waits in Next dev mode.
- Public header links were hidden behind the mobile menu in the mobile project, but the smoke tests require core visitor links to be directly visible.
- Public accessibility smoke found unlabeled form controls on listing pages.

## Files changed
- `apps/api/apps/tenants/migrations/0010_tenantactivationrequest_access_code_fields.py`
- `apps/api/apps/core/management/commands/seed_local_acceptance.py`
- `apps/api/scripts/local_api_entrypoint.sh`
- `docker-compose.yml`
- `apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`
- `apps/web/src/lib/platform-admin.ts`
- `apps/web/src/components/public-site/PublicSiteHeader.tsx`
- `apps/web/src/app/[tenantSlug]/contact/page.tsx`
- `apps/web/src/app/[tenantSlug]/disclosures/page.tsx`
- `apps/web/src/app/[tenantSlug]/documents/page.tsx`
- `apps/web/src/app/[tenantSlug]/notices/page.tsx`
- `apps/web/src/app/[tenantSlug]/search/page.tsx`
- `apps/web/src/app/[tenantSlug]/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/page.tsx`
- `apps/web/e2e/helpers/navigation.ts`
- `apps/web/e2e/public-final-smoke.spec.ts`
- `LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `README.md`

## Implementation details
1. Added tenants migration `0010_tenantactivationrequest_access_code_fields.py` for `TenantActivationRequest.selected_feature_codes`, `login_access_code_required`, and `login_access_code_hash`.
2. Fixed the duplicate `needs_setup` object key in platform onboarding fallback summary.
3. Updated platform tenant list typing to use `PaginatedResponse<Tenant>`.
4. Extended `seed_local_acceptance` to prepare all institution-type sample sites using `prepare_institution_type_sample_sites(apply=True)`.
5. Added local Docker API auto-seeding guard through `LOCAL_AUTO_SEED_ACCEPTANCE=1`, set by default in `docker-compose.yml` for the `api` service.
6. Made public navigation core links visible on all viewport sizes while retaining the mobile menu.
7. Added labels/ARIA labels for public listing page hidden/select controls.
8. Changed Playwright navigation helper from `networkidle` to `domcontentloaded` to avoid false timeouts in Next dev mode.
9. Changed public unknown tenant/page handling to `notFound()` so missing public routes produce clean 404 behavior.

## Sandbox validation
- `npm run typecheck` passed in `apps/web`.
- Frontend audits passed:
  - `audit:working-copy`
  - `audit:route-scope`
  - `audit:dashboard-access`
  - `audit:editor-completion`
  - `audit:content-manager-completion`
  - `audit:content-manager-e2e`
  - `audit:local-acceptance`
  - `audit:playwright-docker`
- Backend Python compile passed.
- `python manage.py makemigrations tenants --dry-run --check` reported no tenant model changes after the new migration. It emitted only a database connection warning because the sandbox has no local Postgres running.

## Local validation commands
```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py seed_local_acceptance
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:playwright-docker
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```

## Notes for next chat/part
- If E2E still fails, the next output should now reveal real page-specific defects after sample tenants are guaranteed.
- Continue to avoid adding progress/checklist/dev copy to operational pages.
