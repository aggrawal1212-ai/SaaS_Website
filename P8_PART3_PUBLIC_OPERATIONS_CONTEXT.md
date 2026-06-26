# P8 Part 3 — Public Operations Readiness Context

## Source baseline

Started from `saas_website_source_20260615_p8_part2_public_urls_seo.zip`, where P8 Part 1 domain management and P8 Part 2 domain-aware public URLs/SEO were already present.

## Implemented in this part

P8 Part 3 consolidates the remaining public-operations launch checks into one tenant-scoped readiness report and wires that report into Launch Centre.

### Backend

Added `public_operations_readiness(tenant)` in `apps/api/apps/website_config/services.py`.

It checks:

1. Public site availability from launch-routing state.
2. Broken public links from navigation, footer, quick links, and core public routes.
3. Unpublished public content needing launch decision:
   - draft/non-published public pages,
   - draft/non-published notices,
   - draft/non-published gallery albums,
   - review queue items under review or changes requested.
4. Missing public image alternate text/captions:
   - published gallery images,
   - public image assets.
5. Missing official contact visibility:
   - tenant email,
   - tenant phone,
   - contact-directory entries with email or phone.
6. Stale/outdated disclosure material:
   - disclosure items with review due date in the past,
   - published disclosures not reviewed for over one year,
   - expired disclosure evidence,
   - disclosure evidence with review due date in the past,
   - evidence marked replacement recommended.

Added an authenticated admin endpoint:

```text
GET /api/v1/website/public-operations/
```

The endpoint requires `website.health.view` and returns the consolidated report.

Launch Centre now includes a new stage:

```text
operations — Public operations
```

This stage contributes to launch score and critical blocker count. Critical public-operations failures can block the `open_public_site` launch action.

### Frontend

Updated Launch Centre typing and UI:

- Added `WebsitePublicOperationsReport` type.
- Added `fetchWebsitePublicOperations()` API helper.
- Added domain-aware public status fields to `WebsiteLaunchCenter.public_status` type.
- Launch Centre now shows canonical base URL, routing strategy, robots.txt URL, and sitemap.xml URL.
- The new operations stage renders automatically in the existing stage-card list.

### Tests

Added:

```text
apps/api/tests/production_launch/test_p8_part3_public_operations.py
```

Covered:

1. Public operations endpoint consolidates broken-link, draft, contact, alt-text, disclosure freshness, and public availability checks.
2. Launch Centre includes the new public operations stage and source report.

## Changed / added files

```text
P8_PART3_PUBLIC_OPERATIONS_CONTEXT.md
apps/api/apps/website_config/services.py
apps/api/apps/website_config/views.py
apps/api/apps/website_config/urls.py
apps/api/tests/production_launch/test_p8_part3_public_operations.py
apps/web/src/lib/website-admin.ts
apps/web/src/app/dashboard/website/launch/launch-center-client.tsx
```

## Validation performed in this sandbox

Python syntax validation passed:

```bash
python -m py_compile \
  apps/api/apps/website_config/services.py \
  apps/api/apps/website_config/views.py \
  apps/api/apps/website_config/urls.py \
  apps/api/tests/production_launch/test_p8_part3_public_operations.py
```

Full Django/Next validation was not runnable in this sandbox because project dependencies such as Django, Next.js, React, and node_modules are not installed here.

## Recommended local validation commands

From `apps/api`:

```bash
python manage.py check --settings=config.settings.test
python manage.py test tests.production_launch.test_p8_part3_public_operations --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_launch tests.website_config.test_website_config_api tests.tenant_isolation.test_domain_management --settings=config.settings.test -v 2 --keepdb
```

From `apps/web`:

```bash
npx tsc --noEmit
```

Note: if the installed Next.js version no longer supports `next lint`, use TypeScript and project-specific lint tooling instead of `npm run lint` until the script is updated.

## Suggested next slice

P8 Part 4 should close Launch/Domain/SEO/Public Operations with a local command/report, for example:

```text
python manage.py p8_launch_closeout_check
```

Recommended scope:

- Iterate active tenants.
- Emit domain, SEO, public operations, and launch-centre status.
- Fail non-zero if critical launch blockers exist.
- Produce machine-readable JSON for CI/local QA.
- Add final P8 closeout tests and an infra script similar to earlier production phase checks.
