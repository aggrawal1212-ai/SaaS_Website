# Next Part Context — After P5 Part 10

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Current State

P5 Part 10 has been completed as a bounded public broken-link and external-link readiness hardening package.

Implemented in Part 10:

- grouped broken-link issue output through `issues_by_source` and `groups`;
- dashboard-friendly issue fields including severity, code, URL, link type, source area, and suggested fix path;
- core public route checks for homepage, notices, documents, disclosures, gallery, search, robots.txt, and sitemap.xml;
- internal route validation for `/<tenantSlug>/pages/<pageSlug>` links;
- rejection of missing, unpublished, and cross-tenant public page links;
- rejection of private/restricted document references in public navigation/footer links;
- cross-tenant slug safety for manually entered public links;
- deterministic local-only validation with no external HTTP crawling;
- P5 audit marker for broken-link readiness;
- tests covering malformed/missing page links, unpublished pages, cross-tenant links, private documents, grouped output, and launch-centre integration.

Validation passed:

- `python manage.py check --settings=config.settings.test`
- `python manage.py makemigrations --check --dry-run --settings=config.settings.test`
- `make production-p5-public-rendering-check` — 26 tests OK
- `make production-p4-import-check` — 38 tests OK
- `make production-p2-tenant-hardening-check` — 33 tests OK
- `make production-p3-auth-check` — 71 tests OK

Known validation limitation:

- Frontend TypeScript was not rerun in Part 10 because no frontend code was changed.
- A long combined make-target chain timed out while entering later targets; each affected target was rerun separately and passed.

## Important Rules to Preserve

- Do not add external network crawling to unit tests or default readiness checks.
- Public/read endpoints must remain read-only; do not call `ensure_*()` functions that write records from GET paths.
- Do not expose private/restricted document URLs in public navigation, sitemap, disclosures, search, or broken-link payloads.
- Keep tenant isolation strict. Manual links to another tenant slug should remain flagged as critical.
- Keep dependency updates/audit fixes as a separate bounded package.
- Keep custom-domain, SSL, DNS, and CDN work for P8/P11 unless explicitly pulled forward.

## Recommended Next Package

P5 Part 11 — Public Responsive Layout Review and Final Public Visitor Smoke Hardening

Recommended scope:

1. Add a static/public layout audit for major public pages:
   - homepage;
   - structured page detail;
   - notices;
   - documents;
   - disclosures;
   - gallery;
   - search.
2. Check for responsive markers and safe layout primitives already present in the frontend.
3. Add lightweight frontend-safe public visitor smoke tests if feasible without a browser runner.
4. Do not introduce Playwright/Cypress unless dependencies and CI impact are handled as a separate package.
5. Update P5 audit/docs.

Likely remaining P5 packages after Part 11:

- public image optimization/performance-budget strategy;
- optional frontend E2E smoke if browser-runner dependencies are approved;
- frontend dependency vulnerability remediation as a separate hardening package;
- P5 closeout summary and revised production roadmap status.
