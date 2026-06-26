# Next-Part Context — After P5 Part 7 Accessibility and Layout Hardening

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Current Confirmed State

P5 public rendering is now complete through the following bounded parts:

- P5 Part 1: public route contract audit and read-only safety hardening.
- P5 Part 2: statutory/compliance public renderers.
- P5 Part 3: academic and student-service public renderers.
- P5 Part 4: utility, listing, and operations public renderers.
- P5 Part 5: opportunity, support, and external-engagement public renderers.
- P5 Part 6: public search filters, pagination, and result-page hardening.
- P5 Part 7: accessibility, empty-state, and public layout hardening.

The latest source plus patches has:

- 39 default page types.
- 38 specialized public frontend renderers.
- 1 intentional generic fallback renderer for `generic_page`.
- 0 recommended specialized-renderer gaps.
- 9 public route contracts checked.
- 0 missing frontend route files.
- 7 public accessibility/layout checks.
- 0 accessibility/layout failures in the static P5 audit.

## P5 Part 7 Implemented Scope

Frontend:

- Added `PublicSkipLink` and `PublicEmptyState` components.
- Added skip-to-main-content behavior to public homepage, structured page detail, notices, documents, disclosures, gallery, and search pages.
- Added `id="main-content"` and `tabIndex={-1}` on public main landmarks.
- Added labelled public navigation/category/section blocks where relevant.
- Added a labelled public search input.
- Standardized public empty-state blocks on list/search/gallery/disclosure pages.
- Improved gallery image accessibility by using backend-provided `alt_text` and exposing a screen-reader-only fallback note when captions are missing.

Backend/API:

- Public gallery payload now includes non-breaking fields:
  - `alt_text`
  - `alt_text_missing`
- `audit_public_rendering` now includes accessibility/layout static checks.

Validation passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npm ci && npx tsc --noEmit
```

## Important Constraints to Preserve

- Do not add catalog/system seeding writes to public GET/read endpoints.
- Public routes must continue using tenant-safe public tenant resolution.
- Public gallery/documents/search must not expose private or restricted file assets.
- The `generic_page` fallback is intentional and should remain available.
- Accessibility changes should remain frontend-compatible with the local-first setup; do not introduce browser-only dependencies into server components without careful review.
- Do not run automated dependency remediation (`npm audit fix`) as part of unrelated feature work.

## Recommended Next Package

Next safe package: **P5 Part 8 — Public Performance, Metadata, and Caching Hardening**.

Suggested bounded scope:

1. Improve metadata generation for:
   - public homepage;
   - structured page detail;
   - notices;
   - documents;
   - disclosures;
   - gallery;
   - search.
2. Add better Open Graph/Twitter metadata where current public config provides safe values.
3. Add safe cache-control / dynamic-rendering review for public APIs and frontend pages without breaking local-first correctness.
4. Review image loading strategy:
   - hero/logo eager loading where appropriate;
   - gallery/list images lazy by default;
   - preserve plain `<img>` if Next image remote configuration is not ready.
5. Add tests or audit checks for metadata/helper behavior where feasible.

## Later Work After Part 8

- P5 Part 9: sitemap/robots if it can be done without custom-domain assumptions, otherwise defer to P8 launch/domain/SEO.
- P6: compliance and disclosure workflow engine after P5 public rendering/search/accessibility/performance basics are stable.
