# Next Part Context — After P5 Part 11

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Current State

P5 Part 11 has been completed as a bounded public responsive-layout review and final visitor smoke hardening package.

Implemented in Part 11:

- static responsive-layout audit checks for homepage, structured page detail, notices, documents, disclosures, gallery, and search;
- responsive-layout summary counters and failure counters in `audit_public_rendering`;
- generated Markdown inventory section for responsive layout checks;
- anonymous public visitor smoke coverage for site config, homepage, pages, page detail, notices, documents, disclosures, gallery, search, robots.txt, and sitemap.xml;
- smoke assertions that public JSON routes are cacheable, tenant-scoped, anonymous, and do not expose another tenant’s page data;
- minor document-card responsive action polish via `w-max` on the public document action link.

Validation passed:

- `python manage.py check --settings=config.settings.test`
- `python manage.py makemigrations --check --dry-run --settings=config.settings.test`
- `make production-p5-public-rendering-check` — 27 tests OK
- `python manage.py test tests.production_import_export --settings=config.settings.test --verbosity 1` — 29 tests OK
- `python manage.py test tests.academic_master --settings=config.settings.test --verbosity 1` — 9 tests OK
- `make production-p2-tenant-hardening-check` — 33 tests OK
- direct equivalent P3 command: `python manage.py test tests.production_auth tests.accounts_rbac tests.production_tenant_hardening --settings=config.settings.test --verbosity 1` — 78 tests OK
- `cd apps/web && npm ci && npx tsc --noEmit`

Known validation limitations:

- Combined make-target chains may time out in the sandbox; affected checks were rerun separately and passed.
- `npm ci` reports 2 moderate existing frontend dependency vulnerabilities. Do not run `npm audit fix` inside unrelated P5 work.
- `npm run build` was not run in Part 11.
- No browser-runner visual responsive testing exists yet.

## Important Rules to Preserve

- Public GET/read endpoints must remain read-only. Do not seed or update records from GET routes.
- Public visitor routes must remain anonymous, cacheable where appropriate, and tenant-scoped.
- Do not expose private/restricted document URLs in public documents, disclosures, search, sitemap, navigation, or readiness reports.
- Do not add external network crawling to default tests/readiness checks.
- Do not add Playwright/Cypress/browser dependencies unless the package is explicitly scoped for that.
- Keep dependency vulnerability remediation as a separate bounded hardening package.
- Keep custom-domain, SSL, DNS, and CDN work for later deployment/launch phases.

## Recommended Next Package

P5 Part 12 — Public Image Optimization Strategy and P5 Closeout Summary

Recommended scope:

1. Audit current public image usage in homepage and gallery.
2. Add source-level checks for image alt-text fallback, bounded dimensions/classes, lazy-loading or image-performance markers where feasible without changing storage architecture.
3. Prepare a P5 closeout summary that distinguishes completed local-first public rendering work from remaining production work.
4. Do not migrate to Next Image or add image transformation/CDN dependencies unless handled as a separate implementation package.
5. Do not begin P6 compliance workflow work until P5 is explicitly closed out or the user directs otherwise.

Likely remaining after P5 closeout:

- optional browser-based public route smoke testing;
- frontend dependency vulnerability remediation;
- P6 compliance/disclosure engine production workflow;
- P7 media/document lifecycle hardening;
- P8 domain/SEO launch operations.
