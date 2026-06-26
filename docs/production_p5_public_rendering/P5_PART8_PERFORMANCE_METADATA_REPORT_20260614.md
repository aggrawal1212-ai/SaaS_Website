# P5 Part 8 — Public Performance, Metadata, and Caching Hardening

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Scope

This bounded package hardens public-site performance and metadata without changing the data model or starting P6/P7 work.

The implementation focuses on:

- anonymous public API cache headers;
- deterministic weak ETags for public JSON payloads;
- frontend public fetch revalidation instead of unconditional no-store fetches;
- reusable public metadata builders for homepage, structured pages, listing pages, gallery, documents, notices, disclosures, and search;
- P5 audit inventory coverage for cache/metadata/performance expectations.

## Implemented Changes

### Backend public API cache headers

Added `apps/api/apps/public_site/cache.py` with:

- `public_cache_response()`;
- `set_public_cache_headers()`;
- conservative default public cache TTLs;
- deterministic weak ETag generation from the response payload;
- `Vary: Accept, Accept-Language`.

Applied the helper to public anonymous endpoints:

- `/api/v1/public/<tenant>/site-config/`
- `/api/v1/public/<tenant>/homepage/`
- `/api/v1/public/<tenant>/pages/`
- `/api/v1/public/<tenant>/pages/<slug>/`
- `/api/v1/public/<tenant>/notices/`
- `/api/v1/public/<tenant>/gallery/`
- `/api/v1/public/<tenant>/contact/`
- `/api/v1/public/<tenant>/documents/`
- `/api/v1/public/<tenant>/disclosures/`
- `/api/v1/public/<tenant>/search/`

The TTL is deliberately short for local-first/content-editing safety. Search uses a shorter TTL than core site configuration.

### Frontend public fetch revalidation

Updated public fetch functions in `apps/web/src/lib/public-site.ts` so public reads use:

- `PUBLIC_PAGE_REVALIDATE_SECONDS = 120`;
- `PUBLIC_SEARCH_REVALIDATE_SECONDS = 30`;
- `cache: "force-cache"`;
- tenant-scoped Next fetch tags such as `public:<tenantSlug>` and `public:<tenantSlug>:pages`.

This removes the prior unconditional no-store behavior for public pages while keeping admin/private API calls unchanged.

### Public metadata builders

Added `apps/web/src/lib/public-metadata.ts` with reusable metadata helpers:

- `buildPublicHomeMetadata()`;
- `buildPublicPageMetadata()`;
- `buildPublicListingMetadata()`.

The public homepage now uses configured homepage SEO metadata, robots policy, favicon, logo/Open Graph image, and canonical URL where available. Structured public pages use page SEO title/description first, then safe fallbacks. Listing/search pages use consistent canonical and Open Graph metadata.

### Public route revalidation

Changed public frontend pages from `force-dynamic` to bounded revalidation constants:

- homepage;
- structured page detail;
- notices;
- documents;
- disclosures;
- gallery;
- search.

### P5 audit hardening

Extended `audit_public_rendering` with performance/cache/metadata static checks:

- backend public cache header helper present;
- frontend public revalidation configured;
- frontend metadata helper present.

Updated P5 tests to assert public cache headers and audit inventory performance checks.

## Current P5 Inventory Summary

From the generated inventory after this part:

- Page types: 39
- Specialized renderers: 38
- Generic fallback renderers: 1, intentionally `generic_page`
- Specialized-renderer gaps: 0
- Public route contracts checked: 9
- Missing frontend route files: 0
- Accessibility checks: 7
- Accessibility failures: 0
- Performance/cache/metadata checks: 3
- Performance/cache/metadata failures: 0

See `P5_PART8_PERFORMANCE_METADATA_INVENTORY_20260614.md` for the detailed generated inventory.

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
make production-p5-public-rendering-check
```

Result:

```text
Ran 18 tests — OK
P5 public rendering and search checks passed.
```

Passed:

```bash
make production-p4-import-check
```

Result:

```text
Ran 38 tests — OK
P4 import/export checks passed.
```

Passed after rerun separately because the combined command chain timed out while entering P2:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 33 tests — OK
P2 tenant hardening checks passed.
```

Passed:

```bash
make production-p3-auth-check
```

Result:

```text
Ran 71 tests — OK
P3 authentication and RBAC checks passed.
```

Passed after installing existing frontend lockfile dependencies:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Notes:

- `npm ci` still reports 2 moderate vulnerabilities in the existing frontend dependency tree. No dependency remediation was attempted in this package.
- `npm run build` compiled successfully and reached the TypeScript phase, but the command hit the sandbox timeout before returning. Therefore it is not marked as a clean completed build.

## Migration Notes

No database migration is required.

## Safety Notes

- The new cache helper is applied only to anonymous public-site APIs, not authenticated dashboard/admin APIs.
- Public/private document safety remains unchanged: public document and disclosure endpoints still expose only public file assets.
- Disabled-site and maintenance-mode protections remain before response creation and are not cached by this helper.
- GET/read endpoints still do not run seeding/update-or-create logic.

## Next Recommended Package

P5 Part 9 — Public SEO Files and Launch-Readiness Integration

Suggested scope:

- tenant-scoped public `robots.txt` route;
- tenant-scoped public `sitemap.xml` route;
- launch-centre SEO/readiness checks for sitemap/robots/metadata basics;
- tests for disabled/maintenance public behavior and tenant isolation;
- no custom-domain/SSL workflow yet, because that belongs to P8.
