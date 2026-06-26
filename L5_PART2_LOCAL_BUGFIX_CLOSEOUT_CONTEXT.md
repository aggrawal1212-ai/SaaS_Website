# L5 Part 2 — Local Bug-Fix Closeout Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l5_part1_local_public_site_smoke.zip`
Latest completed phase before this patch: L5 Part 1 — Public website final local smoke

## Scope of this patch

This patch is a local-first closeout pass for the HEI SaaS Website Builder public website flow.

It does not resume deployment/provider/P13 work. It does not expand ERP modules. Admissions remain informational only.

## Fixes completed

1. Local frontend base URL fallback corrected from `http://localhost:3001` to `http://localhost:3000` in backend defaults and helper fallbacks.
   - This affects local sitemap/robots canonical URLs and email/invitation links when `.env` is missing or incomplete.
   - `.env.example` already used port 3000; this patch makes code fallbacks match it.

2. Public header essential-route normalization hardened.
   - Contact, Admissions, UGC Disclosures, Notices, Documents, Gallery and Search now normalize to the current tenant slug for internal/stale local routes.
   - This handles old local records such as `#contact`, `/contact`, `/{oldSlug}/contact`, `/pages/admissions`, or `/{oldSlug}/pages/admissions` without mutating data from a public GET render.
   - External URLs are preserved.

3. Public search page now sanitizes stale/invalid `source_type` query parameters before calling the API.
   - Invalid values fall back to `all` instead of causing a visitor-facing 400/500 page.
   - Backend API validation remains strict.

4. Public homepage unavailable helper now shows Docker-first local recovery commands instead of older direct `local_sqlite` commands.

5. Dashboard site-settings navigation helper now recommends `/demo/contact` instead of `#contact`.

6. Local testing and master-admin flow docs updated with L5 Part 2 closeout checks.

7. Existing public rendering test expectations updated to the corrected local default port 3000.

## Changed files

```text
L5_PART2_LOCAL_BUGFIX_CLOSEOUT_CONTEXT.md
apps/api/apps/accounts/serializers.py
apps/api/apps/public_site/public_urls.py
apps/api/apps/public_site/seo.py
apps/api/config/settings/base.py
apps/api/tests/production_public_rendering/test_public_rendering_audit.py
apps/web/src/app/[tenantSlug]/page.tsx
apps/web/src/app/[tenantSlug]/search/page.tsx
apps/web/src/app/dashboard/site-settings/site-settings-client.tsx
apps/web/src/components/public-site/PublicSiteHeader.tsx
docs/LOCAL_TESTING_GUIDE.md
docs/MASTER_ADMIN_USER_FLOW.md
```

## Validation performed in sandbox

Passed:

```text
python -m compileall for changed backend/test Python files
DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py check
DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py makemigrations --check --dry-run
cd apps/web && npm ci --prefer-offline --no-audit --no-fund
cd apps/web && npm run typecheck
```

Not completed in sandbox:

```text
DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py test tests.public_site.test_l5_public_site_smoke -v 1
```

The targeted Django test command was attempted, but the sandbox timed out during test database creation/migration before executing the tests. This needs to be run locally with Docker/PostgreSQL as listed below.

## Exact local commands to run

From `D:\SaaS_Website` after extracting the latest full source ZIP:

```cmd
copy .env.example .env
```

If `.env` already exists and your local setup is working, do not overwrite it unless you intentionally want to reset local settings.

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

Targeted validation:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Direct browser/curl checks:

```cmd
curl http://localhost:3000/demo/sitemap.xml
curl http://localhost:3000/demo/robots.txt
curl "http://localhost:3000/demo/search?q=Demo&source_type=invalid"
```

Expected local results:

- sitemap contains `http://localhost:3000/demo` URLs, not port 3001;
- robots points to `http://localhost:3000/demo/sitemap.xml`;
- invalid public search filter renders normally and falls back to all source types;
- public header Contact opens `/demo/contact`;
- public header Admissions opens `/demo/admissions`;
- no public GET endpoint mutates data.

## Next recommended phase

L5 Part 3 should only be started after local Docker checks pass. Its purpose should be a final local acceptance report and any tiny bug fixes found by manual QA. Deployment/provider/P13 work should remain paused until the user confirms the local website-builder journey is stable.
