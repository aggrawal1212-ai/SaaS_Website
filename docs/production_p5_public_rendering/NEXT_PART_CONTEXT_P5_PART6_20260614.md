# Next-Part Context — After P5 Part 6 Public Search Filters

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Current Confirmed State

P5 specialized renderer work has been completed through the recommended public page renderer set:

- P5 Part 1: public route contract audit and read-only safety hardening.
- P5 Part 2: statutory/compliance renderers.
- P5 Part 3: academic/student-service renderers.
- P5 Part 4: utility/listing/operations renderers.
- P5 Part 5: opportunity/support/external-engagement renderers.
- P5 Part 6: public search filters, pagination, and result-page hardening.

The `generic_page` fallback remains intentionally available for truly generic pages.

## P5 Part 6 Implemented Scope

Backend:

- Public search now supports safe `source_type`, `limit`, and `offset` parameters.
- Search source-type filters are allow-listed.
- Search response includes query-scoped filter counts and pagination metadata.
- Result snippets are generated around matched text.
- Public page search URLs point to `/tenant/pages/slug`.
- P5 validation script now includes public search tests.

Frontend:

- Public search page now has filter chips, counts, pagination controls, result ranges, and better empty states.
- Frontend public-site API types now include search source-type and pagination structures.

Validation passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npx tsc --noEmit
```

## Important Constraints to Preserve

- Do not perform catalog/system seeding writes from GET/read endpoints.
- Public search must only expose indexed entries where `is_public=True` and source type is in the public allow-list.
- Public search must continue using `get_public_tenant_or_raise`, preserving inactive, suspended, disabled-site, and maintenance-mode protection.
- Private/restricted documents must never appear in search results.
- Keep development bounded. Do not mix P5 accessibility, P6 compliance workflow, and P7 media lifecycle in one patch.

## Recommended Next Package

Next safe package: **P5 Part 7 — Accessibility, Empty-State, and Public Layout Hardening**.

Suggested bounded scope:

1. Add skip-to-content link and consistent public layout landmarks.
2. Add accessible heading/section structure for public detail/list pages.
3. Add public-page empty-state consistency for pages with incomplete structured content.
4. Add alt-text warnings/empty-state handling for gallery images and media-heavy pages.
5. Add route-level tests where backend payload supports validation.
6. Run:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npx tsc --noEmit
```

## Later P5 Work After Part 7

- P5 Part 8: public performance/caching and metadata hardening.
- P5 Part 9: public sitemap/robots or defer to P8 depending on dependency review.
- P6 should begin only after P5 route/layout/search/accessibility basics are stable.
