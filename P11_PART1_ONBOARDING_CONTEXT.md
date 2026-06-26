# P11 Part 1 — Onboarding, Demo Polish, and Institution Activation Handoff

## Implemented scope

P11 Part 1 adds a production-oriented onboarding handoff layer on top of the existing platform tenant creation and local demo seed flow.

This part keeps the system local-safe and manual-first. It does not introduce public self-service signup, payment-gateway coupling, or automatic production launch.

## Backend changes

### New model

`apps/api/apps/tenants/models.py`

Added `TenantOnboardingProfile` as a one-to-one onboarding/handoff record for every institution tenant.

Tracked fields include:

- onboarding mode: `platform_assisted`, `self_service`, `demo`
- lifecycle status: `draft`, `invited`, `setup_in_progress`, `ready_for_handoff`, `activated`, `blocked`
- requested/contact details
- first master-admin email
- selected wizard/design preset keys
- target launch date
- activation/handoff timestamps
- last readiness snapshot
- support notes

Migration:

- `apps/api/apps/tenants/migrations/0003_onboarding_profile.py`

### New onboarding service

`apps/api/apps/tenants/onboarding.py`

Added services for:

- ensuring/backfilling onboarding profiles
- building tenant handoff payloads
- platform onboarding overview
- applying starter website setup through the existing setup wizard
- lifecycle actions: mark ready, activate, reopen, block

The handoff payload is read-only. It does not create profiles, settings, domains, or checklist snapshots from GET/report calls. It rolls up:

- tenant identity
- onboarding profile
- public preview URL
- domain summary
- read-only website onboarding indicators
- read-only launch-preparation blockers/warnings
- billing summary when available
- explicit handoff steps

### Platform APIs

Added these endpoints in `apps/api/apps/tenants/urls.py` and `views.py`:

```text
GET  /api/v1/platform/tenants/onboarding/
GET  /api/v1/platform/tenants/{tenant_slug}/onboarding/
POST /api/v1/platform/tenants/{tenant_slug}/onboarding/action/
POST /api/v1/platform/tenants/{tenant_slug}/starter-setup/
```

Extended existing platform tenant creation:

```text
POST /api/v1/platform/tenants/onboard/
```

New accepted fields:

- `onboarding_mode`
- `wizard_preset_key`
- `run_setup_wizard`
- `target_launch_date`
- `onboarding_notes`

The response now includes `onboarding_profile` and `handoff`.

### Commands and scripts

Added:

```text
python manage.py p11_onboarding_check
bash infra/scripts/production_p11_onboarding_check.sh
make production-p11-onboarding-check
```

The command supports:

```text
--source-only
--tenant <tenant-slug>
--pretty
--fail-on-blockers
```

### Seed integration

- `seed_demo_local` now creates a demo-mode onboarding profile for the deterministic local demo tenant.
- `seed_platform` backfills onboarding profiles for existing tenants.

## Frontend changes

### Platform admin API client

`apps/web/src/lib/platform-admin.ts`

Added typed functions for:

- onboarding overview
- onboarding detail
- starter setup
- lifecycle actions

### Platform onboarding UI

`apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`

The platform tenant screen now supports:

- onboarding mode selection
- setup wizard preset selection
- optional starter website setup during creation
- handoff notes
- onboarding pipeline overview
- handoff steps per institution
- apply starter setup action
- mark ready / activate / reopen actions

### Dashboard IA

`apps/web/src/lib/product-ux.ts`

Added the advanced dashboard card:

```text
Institution Onboarding
```

## Tests

Added:

```text
apps/api/tests/production_onboarding/test_p11_part1_onboarding_activation.py
```

Covered behaviours:

- platform tenant onboarding creates onboarding profile and handoff payload
- platform handoff detail endpoint works
- lifecycle actions update tenant/profile status
- read-only handoff and overview payloads are available

## Local validation commands

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py migrate --settings=config.settings.test
python manage.py test tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p11_onboarding_check --tenant demo --pretty --settings=config.settings.test
```

Frontend:

```bash
cd apps/web
npx tsc --noEmit
```

## Next recommended slice

P11 Part 2 should add customer-facing onboarding guidance and training assets:

- first-login welcome checklist for tenant admins
- guided help cards per dashboard section
- downloadable institution handoff PDF/HTML summary
- sample content/data import package download
- optional public self-service signup request queue behind `SELF_SERVICE_TENANT_SIGNUP_ENABLED=0/1`
