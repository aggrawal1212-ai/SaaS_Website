# P12 Part 3 — Staging smoke data and local E2E runner

This file defines the deterministic browser-smoke workflow for local and staging release checks.

## Scope

P12 Part 3 adds a repeatable smoke dataset and a runner that starts the Django API and Next.js frontend together, then executes the Playwright public and authenticated smoke specifications created in P12 Part 2.

The implementation intentionally reuses `seed_local_acceptance`. It does not maintain a separate second fixture loader. This prevents the browser smoke tests from drifting away from the data already used by local QA and demo onboarding.

## Smoke dataset

Default tenant:

```text
demo
```

Default local/staging smoke credentials:

```text
Platform admin: platform-admin@example.com / Demo@12345
Tenant admin: demo-admin@example.com / Demo@12345
```

Generate or refresh the dataset manually:

```bash
cd apps/api
DJANGO_SETTINGS_MODULE=config.settings.local_sqlite \
python manage.py seed_staging_smoke_data --pretty --output ../../artifacts/p12/staging-smoke-handoff.json
```

The command calls `seed_local_acceptance` unless `--skip-seed` is supplied. It then writes a JSON handoff payload containing routes, credentials, environment variables, and model counts.

## Local full-stack browser smoke

From repository root:

```bash
bash infra/scripts/local_e2e_smoke.sh
```

The runner performs these steps:

1. Runs Django checks and migrations using `config.settings.local_sqlite` by default.
2. Seeds the deterministic demo smoke dataset.
3. Starts Django on `http://127.0.0.1:8000`.
4. Starts Next.js on `http://127.0.0.1:3000`.
5. Runs public Playwright smoke tests.
6. Runs authenticated dashboard/platform smoke tests using the platform-admin credentials.
7. Copies Playwright artifacts into `artifacts/p12/`.

Useful flags:

```bash
P12_E2E_NPM_CI=1 bash infra/scripts/local_e2e_smoke.sh
P12_INSTALL_PLAYWRIGHT_BROWSERS=1 bash infra/scripts/local_e2e_smoke.sh
P12_E2E_SKIP_AUTHENTICATED=1 bash infra/scripts/local_e2e_smoke.sh
P12_E2E_ARTIFACT_DIR=/tmp/p12-artifacts bash infra/scripts/local_e2e_smoke.sh
```

## CI artifact capture

The optional `browser-e2e-smoke` workflow uploads:

```text
apps/web/playwright-report
apps/web/test-results
```

The optional `staging-smoke-e2e-runner` workflow uploads:

```text
artifacts/p12
apps/web/playwright-report
apps/web/test-results
```

Both jobs are opt-in because browser execution and dependency installation can be slow. Source readiness remains mandatory through the P12 release-confidence checks.

## Source-only checks

From repository root:

```bash
P12_STAGING_SMOKE_SOURCE_ONLY=1 bash infra/scripts/production_p12_staging_smoke_check.sh
```

From `apps/api`:

```bash
python manage.py p12_release_confidence_check --staging-smoke-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

## Production warning

The demo credentials and local SQLite runner are only for local/staging smoke checks. They must not be enabled as production users for a real institution.

## Release evidence bundle handoff

After running the seeded staging smoke runner, generate the final release evidence bundle:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --pretty --settings=config.settings.test
```

Attach `artifacts/p12/release-evidence/` to the release record together with `artifacts/p12/staging-smoke-handoff.json`, Playwright reports, and manual sign-off evidence.
