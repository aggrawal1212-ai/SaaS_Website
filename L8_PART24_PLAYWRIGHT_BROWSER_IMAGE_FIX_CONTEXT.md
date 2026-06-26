# L8 Part 24 — Playwright Browser Image Fix

## Baseline
Started from: `saas_website_source_20260620_l8_part23_typecheck_e2e_webserver_fix.zip`.

## Local failure addressed
The latest local run showed:
- `docker compose run --rm web npm run typecheck` passed.
- all pre-E2E audits in `e2e:local-acceptance` passed.
- public Playwright suites failed before exercising application pages because the Chromium executable was missing from the web container: `/root/.cache/ms-playwright/chromium_headless_shell-1228/...`.
- Docker web build context was very large because `.next`, reports/results or dependency folders were not ignored.

## Changes made

### Docker/browser hardening
- `apps/web/Dockerfile`
  - switched local web image base to `mcr.microsoft.com/playwright:v1.51.1-noble` so browser binaries and OS dependencies are present after rebuild.
  - changed install step to deterministic `npm ci` using `package-lock.json`.
  - kept Next dev bound to `0.0.0.0` for Docker networking.

### Build context reduction
- `apps/web/.dockerignore`
  - added exclusions for `node_modules`, `.next`, `playwright-report`, `test-results`, logs and transient outputs.

### Audit protection
- `apps/web/scripts/audit-playwright-docker.mjs`
  - verifies the Playwright Docker base image, deterministic `npm ci`, Docker bind host, and build-context exclusions.
- `apps/web/package.json`
  - added `audit:playwright-docker`.
  - added the audit to `e2e:local-acceptance` before browser suites.

### Documentation/scripts
- Updated local command docs/checklists and `infra/scripts/local_start_and_test.ps1` to include the Playwright Docker browser audit and clarify that the Docker web image includes Playwright browsers after rebuild.

## Validation performed in sandbox
From `apps/web`:
- `node scripts/audit-playwright-docker.mjs` → passed.
- `node scripts/audit-local-acceptance-readiness.mjs` → passed.
- `node scripts/audit-content-manager-e2e.mjs` → passed.
- `node scripts/audit-working-page-copy.mjs` → passed.
- `node scripts/audit-dashboard-route-guards.mjs` → passed.
- `node scripts/audit-dashboard-access-metadata.mjs` → passed.
- `node scripts/audit-editor-completion.mjs` → passed.
- `node scripts/audit-content-manager-completion.mjs` → passed.
- `package.json` JSON parse → passed.

## Local rerun command
After applying this patch, rebuild the web image because the Dockerfile base image changed:

```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:playwright-docker
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```

## Expected result
The previous browser executable error should be resolved. If E2E still fails after this, the next output should be a real page/assertion failure rather than a missing browser binary failure.
