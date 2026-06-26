# Next Part Context — After P5 Part 8

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Current State

P5 Part 8 has been completed as a bounded performance/metadata/cache package.

Implemented in Part 8:

- public API cache helper with short-lived `Cache-Control`, `stale-while-revalidate`, `Vary`, and weak `ETag` headers;
- public cache headers on anonymous public APIs for site config, homepage, pages, notices, gallery, contact, documents, disclosures, and search;
- frontend public fetch revalidation constants and tenant-scoped fetch tags;
- reusable public metadata builders;
- homepage metadata from configured SEO title/description, robots policy, favicon, logo/Open Graph image, and canonical URL;
- structured page metadata from page SEO fields and fallbacks;
- listing/search metadata consistency;
- P5 audit inventory checks for cache/metadata/performance;
- tests for public cache headers and performance audit checks.

Validation passed:

- `python manage.py check --settings=config.settings.test`
- `python manage.py makemigrations --check --dry-run --settings=config.settings.test`
- `make production-p5-public-rendering-check` — 18 tests OK
- `make production-p4-import-check` — 38 tests OK
- `make production-p2-tenant-hardening-check` — 33 tests OK
- `make production-p3-auth-check` — 71 tests OK
- `cd apps/web && npm ci && npx tsc --noEmit`

Known validation limitation:

- `npm run build` compiled successfully and reached TypeScript, but the command timed out in the sandbox before clean exit. Do not claim a full clean build pass until rerun locally or in a longer CI job.

Existing frontend dependency note:

- `npm ci` reports 2 moderate vulnerabilities in the existing dependency tree. No `npm audit fix` was run.

## Important Rules to Preserve

- Do not add seeding/update-or-create logic to public GET/read endpoints.
- Keep public/private document safety intact.
- Cache only anonymous public payloads; do not apply the public cache helper to authenticated dashboard APIs.
- Keep custom-domain/SSL work for P8 unless the user explicitly asks to pull it forward.
- Continue small bounded packages with tests and docs.

## Recommended Next Package

P5 Part 9 — Public SEO Files and Launch-Readiness Integration

Recommended backend scope:

1. Add tenant-scoped public SEO endpoints:
   - `GET /<tenantSlug>/robots.txt` or an API-backed equivalent that the frontend can expose;
   - `GET /<tenantSlug>/sitemap.xml` or an API-backed equivalent.

2. Keep implementation compatible with the current architecture:
   - public routes are currently Next.js routes backed by Django public APIs;
   - prefer frontend route handlers if simpler, with Django API support only where necessary.

3. Include sitemap entries for published public content:
   - homepage;
   - structured pages;
   - notices/listing routes;
   - documents/listing routes;
   - disclosures;
   - gallery;
   - search page only if appropriate, not query result URLs.

4. Respect site launch state:
   - inactive/suspended tenants should not expose sitemap content;
   - `public_site_enabled=False` should not expose sitemap content;
   - maintenance mode should be handled deliberately.

5. Integrate basic readiness checks:
   - homepage metadata configured;
   - robots policy configured;
   - sitemap generation available;
   - core public routes discoverable.

6. Add tests:
   - sitemap includes only current tenant published pages;
   - sitemap excludes other tenant pages;
   - robots reflects configured robots policy;
   - disabled/maintenance behavior is safe;
   - validation target still passes.

Expected outputs:

- patch ZIP with only changed/new files;
- P5 Part 9 report;
- next-part context file;
- validation summary.

## Remaining P5 Work After Part 9

Likely remaining P5 packages:

- broken-link/public link-check hardening;
- responsive/public layout final review;
- public performance budget and image optimization strategy;
- optional frontend E2E smoke for public visitor flows.
