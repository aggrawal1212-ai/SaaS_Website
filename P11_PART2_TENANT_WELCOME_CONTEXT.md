# P11 Part 2 — First-login Welcome, Handoff Export, Help Cards, and Starter Data Package

## Scope completed

This slice extends the P11 onboarding/handoff foundation with tenant-admin-facing first-login tools and platform handoff exports.

Implemented items:

1. Read-only tenant welcome package:
   - first-login checklist
   - progress and required-progress scoring
   - tenant-admin help cards
   - starter-data package manifest
   - existing handoff summary included for context

2. Explicit checklist snapshot action:
   - `POST /api/v1/onboarding/welcome/snapshot/`
   - saves `TenantOnboardingProfile.checklist_snapshot`
   - updates `last_checklist_at`
   - audit logs `tenant.onboarding_welcome_snapshot_saved`

3. Handoff summary export:
   - tenant endpoint: `GET /api/v1/onboarding/handoff-summary/export/`
   - platform endpoint: `GET /api/v1/platform/tenants/{tenant_slug}/onboarding/export/`
   - supports markdown default and JSON via `?format=json`

4. Starter-data package download:
   - tenant endpoint: `GET /api/v1/onboarding/starter-data-package/`
   - platform endpoint: `GET /api/v1/platform/tenants/{tenant_slug}/starter-data-package/`
   - generates an in-memory ZIP without writing temporary files
   - includes README, manifest, CSV starter files and starter page JSON

5. Frontend additions:
   - new `/dashboard/welcome` tenant-admin page
   - welcome checklist card on the main dashboard
   - platform tenant onboarding cards now include handoff MD and starter ZIP download actions
   - `apps/web/src/lib/onboarding.ts` centralizes typed onboarding APIs and authenticated downloads

## Read/write rule

Read endpoints remain read-only:

- `GET /api/v1/onboarding/welcome/`
- `GET /api/v1/onboarding/handoff-summary/export/`
- `GET /api/v1/onboarding/starter-data-package/`
- platform export/download endpoints

The only new write endpoint is the explicit snapshot action:

- `POST /api/v1/onboarding/welcome/snapshot/`

This may create the tenant onboarding profile if it is missing because the user explicitly requested a saved handoff checklist snapshot.

## Changed files

```text
P11_PART2_TENANT_WELCOME_CONTEXT.md

apps/api/apps/tenants/onboarding.py
apps/api/apps/tenants/views.py
apps/api/apps/tenants/urls.py
apps/api/apps/tenants/management/commands/p11_onboarding_check.py
apps/api/tests/production_onboarding/test_p11_part2_tenant_welcome.py

apps/web/src/lib/onboarding.ts
apps/web/src/lib/product-ux.ts
apps/web/src/app/dashboard/dashboard-client.tsx
apps/web/src/app/dashboard/welcome/page.tsx
apps/web/src/app/dashboard/welcome/welcome-client.tsx
apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx
```

## Validation completed in sandbox

```bash
python -m py_compile \
  apps/api/apps/tenants/onboarding.py \
  apps/api/apps/tenants/views.py \
  apps/api/apps/tenants/urls.py \
  apps/api/apps/tenants/management/commands/p11_onboarding_check.py \
  apps/api/tests/production_onboarding/test_p11_part2_tenant_welcome.py
```

This passed.

Full Django tests could not run in the sandbox because Django is not installed here.

## Recommended local validation

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py test tests.production_onboarding.test_p11_part2_tenant_welcome --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_onboarding --settings=config.settings.test -v 2 --keepdb
python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Frontend:

```bash
cd apps/web
npx tsc --noEmit
```

## Next recommended slice

P11 Part 3 — Deployment-provider-specific manifests or self-service activation request intake, depending on the selected hosting stack and business workflow.
