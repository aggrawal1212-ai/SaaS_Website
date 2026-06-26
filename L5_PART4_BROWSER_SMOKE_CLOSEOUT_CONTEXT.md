# L5 Part 4 — Browser Smoke Closeout Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l5_part3_local_acceptance_hardening.zip`
Latest completed phase before this patch: L5 Part 3 — Local acceptance hardening

## Scope of this patch

This is a local-first browser smoke hardening slice for the HEI SaaS Website Builder. It does not resume deployment/provider/P13 work. It does not expand ERP modules. Admissions remain informational only.

## Fixes completed

1. Tightened the shared Playwright `gotoAndAssert` helper.
   - Before this patch, the helper only failed when a route returned HTTP 5xx.
   - That allowed intended public routes returning 404 to pass browser smoke.
   - The helper now requires HTTP 2xx/3xx for intended routes.

2. Added `requestAndAssert` for machine-readable public routes.
   - This allows `robots.txt` and `sitemap.xml` to be checked without applying HTML accessibility assertions to text/XML responses.

3. Expanded the focused public-site smoke test.
   - Covers demo homepage, page index, About page, admissions shortcut, notices, documents, gallery, contact, disclosures, public search, invalid search filter fallback, robots and sitemap.
   - Verifies core public header links resolve under the active tenant slug.

4. Added a focused npm script and made Playwright a project dev dependency.
   - `npm run e2e:public-site` runs only `e2e/public-site.smoke.spec.ts`.
   - Existing broader scripts remain intact.
   - E2E scripts now use the local `playwright` binary instead of transient `npx`, so `playwright.config.ts` can resolve `@playwright/test` reliably after `npm ci`.

5. Updated local acceptance/testing docs.

## Changed files

```text
L5_PART4_BROWSER_SMOKE_CLOSEOUT_CONTEXT.md
apps/web/e2e/helpers/navigation.ts
apps/web/e2e/public-site.smoke.spec.ts
apps/web/package.json
apps/web/package-lock.json
docs/LOCAL_ACCEPTANCE_CHECKLIST.md
docs/LOCAL_TESTING_GUIDE.md
```

## Validation performed in sandbox

Passed:

```text
cd apps/web && npm run typecheck
cd apps/web && npm run e2e:public-site -- --list
python -m compileall apps config tests
```

Not run in sandbox:

```text
Actual Playwright browser execution against running Docker services
Django manage.py check/makemigrations/test
Docker-based smoke checks
```

Reason: Docker is unavailable inside this sandbox. Run the local Docker commands below on Windows.

## Exact local commands to run

From `D:\SaaS_Website` after extracting the latest full source ZIP:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py seed_demo_local
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose run --rm api python manage.py smoke_local --fail-fast
docker compose up -d --build api web
docker compose ps
```

Targeted backend/frontend checks:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Focused browser smoke:

```cmd
docker compose run --rm web npm run e2e:public-site
```

If browser binaries are missing, install Chromium once and rerun:

```cmd
docker compose run --rm web npm run e2e:install
docker compose run --rm web npm run e2e:public-site
```

Manual route checks remain the same as L5 Part 3. The new browser smoke should now fail if any intended public route quietly returns `404`.

## Next recommended step

Run the stricter public browser smoke locally. If it passes along with backend checks and manual institution onboarding, the local website-builder journey is ready for user review. Keep production/deployment/provider work paused unless the user explicitly resumes it.
