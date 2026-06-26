# P12 Part 2 Context — Browser E2E Scaffolding and Accessibility Smoke Checks

## Source baseline

This part starts from `saas_website_source_20260616_p12_part1_release_confidence.zip`, after P12 Part 1 release-confidence matrix and regression-suite organization.

## Implemented in this part

P12 Part 2 adds browser-level release-confidence scaffolding without making normal local/backend checks depend on browser binaries.

### Frontend Playwright scaffolding

Added:

- `apps/web/playwright.config.ts`
- `apps/web/e2e/helpers/accessibility-smoke.ts`
- `apps/web/e2e/helpers/navigation.ts`
- `apps/web/e2e/public-site.smoke.spec.ts`
- `apps/web/e2e/onboarding.smoke.spec.ts`
- `apps/web/e2e/dashboard-authenticated.smoke.spec.ts`
- `apps/web/e2e/platform-admin.smoke.spec.ts`

The tests cover:

1. Root marketing page.
2. Public tenant homepage.
3. Notices, documents, disclosures and search routes.
4. Public activation request page.
5. Tenant dashboard and welcome checklist after login.
6. Platform tenant/security/billing/support pages after login.

Authenticated tests skip unless `E2E_ADMIN_EMAIL` and `E2E_ADMIN_PASSWORD` are provided.

### Accessibility smoke helper

The helper is dependency-free and checks:

- visible `<h1>`
- named links
- named buttons
- image `alt` attributes
- labelled form controls or at least placeholder/ARIA fallback

This is not a full WCAG audit. It is a release smoke guard.

### Frontend scripts

Added scripts to `apps/web/package.json`:

- `e2e`
- `e2e:install`
- `e2e:public`
- `e2e:dashboard`

No package-lock dependency changes were introduced. The scripts use pinned `npx --yes @playwright/test@1.49.1` to avoid breaking `npm ci` in the current dependency set.

`apps/web/tsconfig.json` now excludes Playwright config/spec files from Next.js typecheck so `npm run typecheck` remains focused on application code.

### CI and release-gate integration

Updated:

- `.github/workflows/ci.yml`
- `.github/workflows/release-gate.yml`

Default CI now includes a `browser-e2e-source-check` job. Real browser execution is opt-in through `RUN_BROWSER_E2E=true`.

### Release-confidence integration

Updated:

- `apps/api/apps/core/release_confidence.py`
- `apps/api/apps/core/management/commands/p12_release_confidence_check.py`

Added:

- `browser_e2e_source_status()`
- `browser_e2e_matrix_status()`
- `--browser-e2e-only` command flag

P12 source-only release checks now include Part 2 browser source scaffolding.

### Docs and scripts

Added:

- `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md`
- `infra/scripts/production_p12_browser_e2e_check.sh`
- Makefile target `production-p12-browser-e2e-check`

Updated release-confidence docs to reference browser E2E evidence.

## Validation done in sandbox

```bash
python -m py_compile \
  apps/api/apps/core/release_confidence.py \
  apps/api/apps/core/management/commands/p12_release_confidence_check.py \
  apps/api/tests/production_release_confidence/test_p12_part2_browser_e2e.py

python -m compileall -q apps/api/apps/core apps/api/tests/production_release_confidence
P12_E2E_SOURCE_ONLY=1 bash infra/scripts/production_p12_browser_e2e_check.sh
```

Frontend/browser execution was not run in the sandbox because Playwright/browser dependencies are not installed here.

## Recommended local validation

Backend/source gate:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py test tests.production_release_confidence.test_p12_part2_browser_e2e --settings=config.settings.test -v 2 --keepdb
python manage.py p12_release_confidence_check --browser-e2e-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Frontend/browser gate:

```bash
cd apps/web
npm ci
npm run typecheck
npm run build
npm run e2e:install
npm run e2e:public
```

Authenticated gate:

```bash
cd apps/web
E2E_BASE_URL=http://127.0.0.1:3000 \
E2E_PUBLIC_TENANT_SLUG=demo \
E2E_ADMIN_EMAIL=<admin-email> \
E2E_ADMIN_PASSWORD=<admin-password> \
npm run e2e:dashboard
```

## Next suggested slice

P12 Part 3 should add seeded staging smoke-data fixtures and a local E2E runner that starts API + web together, then records Playwright HTML reports as CI artifacts.
