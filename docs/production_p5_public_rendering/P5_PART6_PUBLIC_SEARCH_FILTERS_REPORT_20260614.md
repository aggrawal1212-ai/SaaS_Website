# P5 Part 6 Report — Public Search, Filters, and Result-Page Hardening

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform  
Scope: Bounded P5 continuation after completion of specialized public renderers.

## Objective

Harden the public search experience so visitors can search across published public content with safe filters, stable pagination, and a clearer result page while preserving tenant isolation and private-document safety.

## Implemented Backend Changes

### Public search API

Updated:

```text
GET /api/v1/public/<tenant_slug>/search/
```

New supported query parameters:

- `q` — public search query. Whitespace is normalized and the server caps the effective query length.
- `source_type` — optional content-type filter. Supported values are:
  - `all`
  - `disclosure_item`
  - `public_page`
  - `notice`
  - `document`
- `limit` — page size, capped at 50.
- `offset` — zero-based pagination offset.

New response fields:

- `source_type` — active filter.
- `source_types` — query-scoped filter counts for all public source types.
- `pagination` — count, unfiltered count, limit, offset, next offset, and previous offset.

### Safety and validation

- Unsupported `source_type` values now return HTTP 400 with an allow-list.
- Negative offsets and invalid numeric values return HTTP 400.
- Search remains limited to `is_public=True` entries and the explicit public source-type allow-list.
- Public search still resolves through the public tenant-access guard, so disabled or maintenance-mode sites are blocked.
- Private/restricted document assets are not indexed by `index_public_document` and remain absent from public search.
- Result snippets are now generated around the matching query term instead of exposing a blind prefix of indexed body text.

### Search URLs

- Published page index URLs now point to the actual public page route:

```text
/<tenant_slug>/pages/<page_slug>
```

instead of a homepage hash anchor.

## Implemented Frontend Changes

Updated:

```text
apps/web/src/app/[tenantSlug]/search/page.tsx
apps/web/src/lib/public-site.ts
```

Frontend additions:

- Content-type filter chips with counts.
- Pagination controls.
- Result-range display.
- Clear-filter link.
- Safer empty states.
- Explicit note that private/restricted files are not included.
- Typed search response interfaces for `source_types` and `pagination`.

## Test Coverage Added

Updated tests include coverage for:

- Source-type filter behavior.
- Query-scoped counts for filter chips.
- Invalid source-type rejection.
- Pagination offsets and limit behavior.
- Public-only document indexing.
- P5 route-contract payload stability for the expanded search response.

The P5 validation script now runs both:

```text
tests.production_public_rendering
tests.search
```

## Validation Summary

Passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npx tsc --noEmit
```

Observed counts:

- P5 public rendering/search checks: 16 tests OK.
- P4 import/export checks: 38 tests OK.
- P2 tenant hardening checks: 33 tests OK.
- P3 authentication/RBAC checks: 71 tests OK.

Execution note:

- Long combined command chains sometimes hit the sandbox timeout when moving from one make target into the next. The affected targets were rerun separately and passed.

## Migration Notes

No database migration is required.

## Remaining Search Work

This part intentionally keeps search database-portable and local-first. Remaining production-grade search work should be handled later:

- PostgreSQL full-text search / trigram ranking.
- Highlight spans returned from the API.
- Search analytics and popular query reporting.
- Broken-result detection.
- Optional filters by date/category where source models support that consistently.
- Search index freshness monitoring.
