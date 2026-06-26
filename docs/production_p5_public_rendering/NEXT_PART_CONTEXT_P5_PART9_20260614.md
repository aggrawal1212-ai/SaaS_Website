# Next Part Context — After P5 Part 9

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Current State

P5 Part 9 has been completed as a bounded public SEO files and launch-readiness package.

Implemented in Part 9:

- backend tenant-scoped `robots.txt` endpoint;
- backend tenant-scoped `sitemap.xml` endpoint;
- frontend public route handlers for `/<tenantSlug>/robots.txt` and `/<tenantSlug>/sitemap.xml`;
- robots policy handling for `index_follow`, `noindex_nofollow`, and `noindex_follow`;
- safe robots behavior during maintenance mode;
- sitemap generation for homepage, published structured pages, notices, documents, disclosures, gallery, and search route when enabled;
- disabled/inactive public sites do not expose SEO file content;
- launch-centre SEO readiness stage;
- launch payload exposes `robots_txt_url`, `sitemap_xml_url`, and `source_reports.seo`;
- P5 audit inventory includes robots/sitemap route contracts and frontend SEO-file revalidation checks.

Validation passed:

- `python manage.py check --settings=config.settings.test`
- `python manage.py makemigrations --check --dry-run --settings=config.settings.test`
- `make production-p5-public-rendering-check` — 22 tests OK
- `make production-p4-import-check` — 38 tests OK
- `make production-p2-tenant-hardening-check` — 33 tests OK
- `make production-p3-auth-check` — 71 tests OK
- `cd apps/web && npm ci`
- `cd apps/web && npx tsc --noEmit`

Known validation limitation:

- `npm run build` compiled successfully and reached the TypeScript phase, but the command timed out before clean exit in this sandbox. Rerun locally/CI with a longer timeout before marking the build as fully passed.

Existing frontend dependency note:

- `npm ci` still reports 2 moderate vulnerabilities in the existing dependency tree. Do not run broad dependency fixes inside unrelated feature packages.

## Important Rules to Preserve

- Public GET endpoints must remain read-only. Do not call `ensure_*()` functions that write records from public GET/read paths.
- Do not expose private/restricted document URLs in sitemap, robots, search, disclosures, or public document views.
- Keep tenant isolation strict. Sitemaps and public SEO files must never include another tenant’s pages or documents.
- Keep custom-domain, SSL, DNS, and production CDN work for P8/P11 unless explicitly pulled forward.
- Keep dependency vulnerability remediation as a separate bounded package.

## Recommended Next Package

P5 Part 10 — Public Broken-Link and External-Link Readiness Hardening

Recommended scope:

1. Review current broken-link report behavior in `apps/api/apps/website_config/services.py`.
2. Make broken-link checks more useful for public launch readiness without doing external network crawling in tests:
   - validate malformed internal routes;
   - validate links to unpublished pages/documents where local references are structured;
   - check navigation/footer/quick-link targets;
   - include public route availability checks for core listing routes;
   - preserve read-only behavior.
3. Add dashboard-friendly response fields:
   - grouped broken-link issues by source area;
   - severity;
   - suggested fix path.
4. Add tests for malformed links, unpublished page/document references, cross-tenant link safety, and launch-centre broken-link stage.
5. Update P5 audit/docs.

Expected outputs:

- patch ZIP with only changed/new files;
- P5 Part 10 report;
- next-part context file;
- validation summary.

## Remaining P5 Work After Part 10

Likely remaining packages:

- public responsive layout final review;
- public performance budget and image optimization strategy;
- optional frontend E2E smoke for public visitor flows;
- dependency vulnerability remediation as a separate non-feature hardening task.
