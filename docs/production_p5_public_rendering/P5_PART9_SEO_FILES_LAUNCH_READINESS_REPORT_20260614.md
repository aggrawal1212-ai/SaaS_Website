# P5 Part 9 — Public SEO Files and Launch-Readiness Integration

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Scope

This package continues Phase P5 and keeps the work bounded to public SEO discovery files plus launch-readiness integration.

It does not implement custom domains, SSL provisioning, CDN, domain verification, broken-link crawling, or production deployment. Those remain later P8/P9/P11 work.

## Implemented

### Backend SEO files

Added tenant-scoped public SEO generation support:

- `GET /api/v1/public/<tenant_slug>/robots.txt`
- `GET /api/v1/public/<tenant_slug>/sitemap.xml`

The implementation is read-only and does not seed or create tenant settings, themes, or website config records from public GET endpoints.

### Robots policy behavior

`robots.txt` now reflects the configured website robots policy:

- `index_follow` → `Allow: /`, `X-Robots-Tag: index, follow`
- `noindex_nofollow` → `Disallow: /`, `X-Robots-Tag: noindex, nofollow`
- `noindex_follow` → `Allow: /`, `X-Robots-Tag: noindex, follow`
- maintenance mode → safe `Disallow: /`, `X-Robots-Tag: noindex, nofollow`

Disabled or inactive public sites do not expose robots/sitemap content.

### Sitemap behavior

`sitemap.xml` includes only current-tenant public routes and published public content:

- homepage;
- published structured pages;
- notices listing;
- documents listing;
- disclosure listing;
- gallery listing;
- search route when public search is enabled.

The sitemap excludes other tenants and does not include private or restricted document URLs.

### Frontend public SEO route handlers

Added Next.js route handlers:

- `/<tenantSlug>/robots.txt`
- `/<tenantSlug>/sitemap.xml`

These proxy the tenant-scoped backend SEO files with bounded revalidation and public cache headers.

### Launch-readiness integration

The launch centre now includes an SEO/discovery stage with checks for:

- homepage SEO metadata;
- robots.txt availability;
- sitemap.xml availability;
- core public route discoverability.

The launch payload also exposes:

- `public_status.robots_txt_url`
- `public_status.sitemap_xml_url`
- `source_reports.seo`

### Audit inventory

The P5 rendering audit now includes robots/sitemap public route contracts and a frontend SEO-file performance check.

Current inventory after this part:

- Page types: 39
- Specialized renderers: 38
- Generic fallback renderers: 1 (`generic_page` intentionally remains fallback)
- Specialized-renderer gaps: 0
- Public route contracts checked: 11
- Missing frontend route files: 0
- Accessibility checks: 7
- Accessibility failures: 0
- Performance/cache/metadata/SEO checks: 4
- Performance/cache/metadata/SEO failures: 0

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
cd <project-root>
make production-p5-public-rendering-check
```

Result:

```text
Ran 22 tests — OK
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

Passed:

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

Frontend validation:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Result:

- `npm ci` completed.
- `npx tsc --noEmit` completed with no TypeScript errors when rerun separately.

Build note:

```bash
npm run build
```

The Next.js build compiled successfully and reached the TypeScript phase, but the command hit the sandbox timeout before clean exit. Do not mark the production build as fully passed until rerun in a longer local/CI job.

Dependency note:

- `npm ci` still reports 2 moderate vulnerabilities in the existing frontend dependency tree.
- No `npm audit fix` was run because dependency remediation should remain a separate bounded package.

## Tests Added/Updated

Updated P5 public rendering tests to cover:

- sitemap includes current tenant published pages and public listing routes;
- sitemap excludes another tenant’s content;
- robots reflects configured robots policy;
- robots uses safe `Disallow: /` under maintenance;
- sitemap returns safe maintenance status;
- disabled public sites do not expose SEO files;
- public SEO file GET endpoints do not create default settings/theme/website config records;
- launch centre exposes SEO-readiness stage and SEO file URLs;
- P5 audit includes robots/sitemap routes and frontend SEO-file route handlers.

## Migration Notes

No database migration is required.

## Files Changed

- `apps/api/apps/public_site/seo.py`
- `apps/api/apps/public_site/views.py`
- `apps/api/apps/public_site/urls.py`
- `apps/api/apps/public_site/rendering_audit.py`
- `apps/api/apps/website_config/services.py`
- `apps/api/tests/production_public_rendering/test_public_rendering_audit.py`
- `apps/web/src/lib/public-seo-files.ts`
- `apps/web/src/app/[tenantSlug]/robots.txt/route.ts`
- `apps/web/src/app/[tenantSlug]/sitemap.xml/route.ts`
- `docs/production_p5_public_rendering/P5_PART9_SEO_FILES_LAUNCH_READINESS_REPORT_20260614.md`
- `docs/production_p5_public_rendering/P5_PART9_SEO_FILES_LAUNCH_READINESS_INVENTORY_20260614.md`
- `docs/production_p5_public_rendering/NEXT_PART_CONTEXT_P5_PART9_20260614.md`
