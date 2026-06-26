# P12 Part 3 — Staging Smoke Data and Local E2E Runner Context

## Scope completed

P12 Part 3 adds the missing execution bridge between the P12 Part 2 browser smoke specs and a repeatable local/staging dataset.

Implemented items:

1. Deterministic staging smoke-data command:
   - `apps/api/apps/core/management/commands/seed_staging_smoke_data.py`
   - Reuses `seed_demo_local` so demo tenant, public routes, dashboard routes, onboarding state, notices, documents, disclosures, and login credentials stay aligned.

2. Read-only smoke metadata helper:
   - `apps/api/apps/core/staging_smoke.py`
   - Provides source readiness checks and a JSON handoff payload for browser E2E runs.

3. Fixture manifest:
   - `apps/api/fixtures/staging_smoke/manifest.json`
   - Documents public routes, authenticated routes, credentials, commands, and artifacts.

4. Local full-stack runner:
   - `infra/scripts/local_e2e_smoke.sh`
   - Starts Django API and Next.js frontend together.
   - Seeds demo smoke data.
   - Runs public and authenticated Playwright smoke tests.
   - Copies `playwright-report` and `test-results` to `artifacts/p12`.

5. Source-only staging smoke check:
   - `infra/scripts/production_p12_staging_smoke_check.sh`
   - `make production-p12-staging-smoke-check`

6. CI artifact capture:
   - Existing browser E2E job now uploads Playwright report and test-results.
   - Optional `staging-smoke-e2e-runner` job runs the local full-stack runner when `RUN_STAGING_SMOKE_E2E=true`.

7. Release-confidence integration:
   - `p12_release_confidence_check --staging-smoke-only`
   - `p12_release_confidence_check --source-only` now covers P12 Parts 1-3.

8. Documentation:
   - `docs/STAGING_SMOKE_DATA_AND_E2E_RUNNER.md`
   - P12 notes appended to browser E2E, regression organization, and release matrix docs.

## Important behavior

The new report/source endpoints are read-only. The only data-writing path is the explicit management command:

```bash
python manage.py seed_staging_smoke_data --settings=config.settings.local_sqlite
```

The local runner also writes local process logs and browser artifacts under `artifacts/p12`.

## Local command sequence

```bash
# Source-only gate
P12_STAGING_SMOKE_SOURCE_ONLY=1 bash infra/scripts/production_p12_staging_smoke_check.sh

# Seed smoke data only
cd apps/api
DJANGO_SETTINGS_MODULE=config.settings.local_sqlite \
python manage.py seed_staging_smoke_data --pretty --output ../../artifacts/p12/staging-smoke-handoff.json

# Full local browser smoke
cd ../..
bash infra/scripts/local_e2e_smoke.sh
```

## Validation performed in sandbox

Sandbox validation is limited to source/static Python checks because Django/Node dependencies are not installed here.

Commands used:

```bash
P12_STAGING_SMOKE_SOURCE_ONLY=1 bash infra/scripts/production_p12_staging_smoke_check.sh
python -m py_compile apps/api/apps/core/staging_smoke.py apps/api/apps/core/management/commands/seed_staging_smoke_data.py apps/api/apps/core/release_confidence.py apps/api/apps/core/management/commands/p12_release_confidence_check.py apps/api/tests/production_release_confidence/test_p12_part3_staging_smoke.py
```

## Next recommended slice

P12 Part 4: final release evidence bundle generator and sign-off checklist, including a single command/script that collects P8-P12 closeout JSON, Playwright artifacts, deployment metadata, and manual approval placeholders into one release bundle.
