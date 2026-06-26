# L5 Part 3 — Local Acceptance Hardening Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l5_part2_local_bugfix_closeout.zip`
Latest completed phase before this patch: L5 Part 2 — Local bug-fix closeout

## Scope of this patch

This is a final local-first acceptance hardening slice for the HEI SaaS Website Builder.

It does not resume deployment/provider/P13 work. It does not expand ERP modules. Admissions remain informational only.

## Fixes completed

1. Added a shared frontend helper `normalizePublicHref` for tenant public routes.
   - Preserves external URLs, `mailto:`, `tel:` and anchors.
   - Prefixes known public routes such as `pages/about`, `/pages/about`, `contact`, `/contact`, `admissions`, `/admissions`, `documents`, `gallery`, `notices`, `search`, `robots.txt` and `sitemap.xml` with the current tenant slug.
   - Normalizes stale tenant-prefixed route values such as `/old-demo/pages/about` to the active slug on render without mutating data from GET requests.

2. Public header navigation now uses the shared route normalizer after essential-route handling.
   - This further reduces visitor-facing 404 risk from stale local navigation data or manually entered root-relative links.

3. Public homepage quick links, notice cards, disclosure cards and footer links now normalize public internal routes before rendering.
   - This protects Start Website sample content and manually edited footer/quick-link URLs.

4. Default website-builder templates now use `/{tenant}/contact` and `/{tenant}/admissions` where appropriate.
   - This affects explicit setup/seed/write paths only.
   - Existing saved navigation data is not mutated by public GET routes.

5. Added a local acceptance checklist document for the user’s manual verification on Windows/Docker.

## Changed files

```text
L5_PART3_LOCAL_ACCEPTANCE_HARDENING_CONTEXT.md
apps/api/apps/website_config/link_builder.py
apps/api/apps/website_config/services.py
apps/web/src/app/[tenantSlug]/page.tsx
apps/web/src/components/public-site/PublicSiteHeader.tsx
apps/web/src/lib/public-routes.ts
docs/LOCAL_ACCEPTANCE_CHECKLIST.md
docs/LOCAL_TESTING_GUIDE.md
```

## Validation performed in sandbox

Passed:

```text
python -m compileall apps config tests
cd apps/web && npm ci --prefer-offline --no-audit --no-fund
cd apps/web && npm run typecheck
```

Not run in sandbox:

```text
Django manage.py check/makemigrations/test
Docker-based smoke checks
```

Reason: Django is not installed in the base sandbox Python environment for this run. Docker is also unavailable inside the sandbox. Run the local Docker commands below on Windows.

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

Targeted validation:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual browser checks:

```text
http://localhost:3000/demo
http://localhost:3000/demo/pages
http://localhost:3000/demo/pages/about
http://localhost:3000/demo/admissions
http://localhost:3000/demo/notices
http://localhost:3000/demo/documents
http://localhost:3000/demo/gallery
http://localhost:3000/demo/contact
http://localhost:3000/demo/disclosures
http://localhost:3000/demo/search?q=Demo
http://localhost:3000/demo/robots.txt
http://localhost:3000/demo/sitemap.xml
```

Also verify that any public menu/quick-link/footer item entered as `/pages/about`, `pages/about`, `/contact`, `contact`, `/admissions`, or `admissions` opens under `/demo/...` rather than root-level 404 routes.

## Next recommended step

The user should run the local Docker validation and manually create one new institution from platform superuser onboarding. If these checks pass, local website-builder completion can be marked ready for user review. Deployment/provider/P13 work should remain paused unless the user explicitly resumes it.
