# L8 Part 6 — Dashboard/Page Cleanup Context

## Source baseline

Started from:

`saas_website_source_20260618_l8_part5_subadmin_feature_aware_access.zip`

## Why this part was done

The user reported that dashboards and pages still contained too many visible instructions, checks and internal details. The requested direction was to make the dashboard and pages clearer and more professional before continuing.

## Implemented changes

Changed only frontend copy/layout and documentation. No backend access-control or model logic was changed.

### Main dashboard

- Platform dashboard primary view now focuses on institution access setup.
- Platform pilot/support/billing/security pages are still accessible but hidden behind an internal-tools toggle.
- Institution dashboard copy changed from checklist/local-first/developer phrasing to user-facing website workspace phrasing.
- Advanced tenant tools remain collapsed under “More tools”.

### Website Builder

- Header actions reduced to routine actions:
  - Start or edit sample
  - Pages
  - Homepage
  - Documents & gallery
  - Menus
  - Launch
  - Public site
- Technical/less common links are under “More tools”:
  - Branding
  - Feature library
  - Reusable blocks
  - Review queue
  - Readiness summary
  - Refresh
- “Website builder MVP” renamed to “Website builder”.
- “Handoff”, “local readiness”, “validation”, “advanced format” wording simplified.
- Sample-site guidance made shorter and less alarming.

### Platform onboarding

- Header and result copy simplified around:
  - institution type/subtype;
  - allowed features;
  - secure access code;
  - master-admin setup.
- Removed the long visible “future/not enabled” module list from the form.
- Handoff wording simplified to setup/access language where possible.

### Login/public pages

- Login page no longer presents local testing/API wording.
- Login connection failure no longer says “Django port 8000”.
- Public tenant unavailable pages no longer show Docker commands to ordinary visitors.
- Gallery unavailable message is now visitor-facing.

### Welcome page

- “Welcome checklist” changed to “Getting started”.
- “Handoff downloads” changed to “Useful downloads”.
- Download labels simplified.

### Module configuration

- User-facing copy now says “Feature access overview”.
- Technical “module/future/not enabled/local scope” phrasing reduced.

## Changed files

```text
L8_PART6_DASHBOARD_PAGE_CLEANUP_CONTEXT.md
docs/L8_DASHBOARD_PAGE_CLEANUP.md
apps/web/src/app/page.tsx
apps/web/src/app/[tenantSlug]/page.tsx
apps/web/src/app/[tenantSlug]/gallery/page.tsx
apps/web/src/app/auth/login/page.tsx
apps/web/src/app/auth/login/login-form.tsx
apps/web/src/app/auth/forgot-password/forgot-password-form.tsx
apps/web/src/app/auth/reset-password/reset-password-form.tsx
apps/web/src/app/dashboard/dashboard-client.tsx
apps/web/src/app/dashboard/modules/module-configuration-client.tsx
apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx
apps/web/src/app/dashboard/website/website-builder-client.tsx
apps/web/src/app/dashboard/welcome/welcome-client.tsx
apps/web/src/lib/product-ux.ts
```

## Validation performed in sandbox

```text
PASSED: cd apps/web && npm install --prefer-offline --no-audit --no-fund
PASSED: cd apps/web && ./node_modules/.bin/tsc --noEmit --pretty false
PASSED: cd apps/web && npm run e2e:dashboard -- --list
PASSED: cd apps/web && npm run e2e:sample-sites -- --list
PASSED: git diff --no-index --check
```

## Not run in sandbox

```text
Django manage.py tests/commands
Docker local acceptance
Actual Playwright browser execution against running services
```

## Local commands to run next

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Optional browser checks:

```cmd
docker compose run --rm web npm run e2e:dashboard
docker compose run --rm web npm run e2e:sample-sites
```

## Next recommended phase

L8 Part 7 — runtime object-scope enforcement pass.

This should verify and harden website editor endpoints so sub-admins cannot modify pages/documents/gallery/disclosure objects outside their assigned scope after login.
