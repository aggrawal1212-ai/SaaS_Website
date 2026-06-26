# L8 Part 8 — Main Working Page Cleanup Context

## Source of truth

Started from:

`saas_website_source_20260618_l8_part7_runtime_object_scope.zip`

## User correction

The user observed that actual login/dashboard/working pages still showed progress, checks, instructions, checklists and internal development material. The requested correction was to keep normal screens clear and action-focused. Dedicated pages may still hold diagnostics if needed.

## Implemented cleanup

Changed frontend-only files:

- `apps/web/src/app/auth/login/page.tsx`
- `apps/web/src/app/auth/login/login-form.tsx`
- `apps/web/src/app/dashboard/dashboard-client.tsx`
- `apps/web/src/app/dashboard/website/website-builder-client.tsx`
- `apps/web/src/app/dashboard/website/setup/setup-wizard-client.tsx`
- `apps/web/src/app/dashboard/website/branding/branding-designer-client.tsx`
- `apps/web/src/app/dashboard/website/homepage/homepage-preview-client.tsx`
- `apps/web/src/app/dashboard/website/homepage/sections/homepage-section-editor-client.tsx`
- `apps/web/src/app/dashboard/website/pages/structured-pages-client.tsx`
- `apps/web/src/lib/product-ux.ts`
- `apps/web/e2e/dashboard-authenticated.smoke.spec.ts`
- `docs/L8_MAIN_WORKING_PAGE_CLEANUP.md`

## User-visible behavior after this part

- Login page no longer shows demo credentials or demo role shortcuts.
- Institution dashboard shows a header, primary action buttons and management cards only.
- Platform dashboard shows institution-access onboarding as the primary card; internal pilot/support tools remain collapsed.
- Website Builder landing page is now a workspace with action buttons and editors; no readiness, handoff, onboarding score, or sample-marker panel is shown there.
- Start Website no longer shows setup status/progress/sample marker panels or long “records created/skipped” summaries.
- Branding editor no longer shows readiness score, blocking/recommended issue panels or contrast-progress cards.
- Homepage editor/preview no longer shows readiness score/checklist summaries.
- Page builder uses neutral “Validate for publish” language instead of visible readiness-progress language.

## Preserved intentionally

These dedicated pages are still allowed to show reports/checks because their purpose is diagnostics or launch review:

- Platform pilot readiness/walkthrough/feedback pages.
- Launch Centre.
- Website review queue.

## Validation performed in sandbox

- `cd apps/web && npm install --prefer-offline --no-audit --no-fund`
- `cd apps/web && ./node_modules/.bin/tsc --noEmit --pretty false`
- `cd apps/web && npm run e2e:dashboard -- --list`
- `cd apps/web && npm run e2e:sample-sites -- --list`

## Not run in sandbox

- Django tests, because no Django runtime is installed in the sandbox.
- Docker/browser execution, because Docker services are unavailable in the sandbox.

## Suggested local commands

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Manual routes to inspect:

- `/auth/login`
- `/dashboard`
- `/dashboard/website`
- `/dashboard/website/setup`
- `/dashboard/website/branding`
- `/dashboard/website/homepage`
- `/dashboard/website/homepage/sections`
- `/dashboard/website/pages`
