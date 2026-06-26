# P5 Part 7 Report — Accessibility, Empty-State, and Public Layout Hardening

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Scope

This package continues P5 public website rendering hardening after P5 Part 6 search filters. It focuses only on public accessibility/layout basics and does not start P6 compliance workflow, P7 media lifecycle, or P8 SEO/domain work.

## Implemented Changes

### Frontend public accessibility

- Added a reusable public skip-link component:
  - `apps/web/src/components/public-site/PublicAccessibility.tsx`
- Added `PublicSkipLink` to public-facing routes:
  - public homepage;
  - structured page detail;
  - notices;
  - documents;
  - disclosures;
  - gallery;
  - search.
- Added `id="main-content"` and `tabIndex={-1}` to public main landmarks so keyboard users can skip directly to content.
- Added a primary navigation ARIA label on the public homepage navigation bar.
- Added explicit ARIA labels to category/section navigation blocks for notices, documents, and disclosures.
- Added a visible-label/screen-reader-label connection for the public search input.

### Frontend empty-state consistency

- Added a reusable `PublicEmptyState` component for public pages.
- Replaced ad hoc empty-state blocks in:
  - documents;
  - notices;
  - disclosures;
  - gallery;
  - search.
- Empty states now provide a title plus explanatory description instead of only a single unstructured sentence.

### Gallery image accessibility

- Public gallery API now returns:
  - `alt_text`;
  - `alt_text_missing`.
- `alt_text` uses image caption where available and falls back to album title.
- Frontend gallery images now use `alt_text` before falling back to caption/album title.
- If an image has no caption, the page includes a screen-reader-only note that the image description is using the album fallback.

### Audit inventory hardening

- Extended `audit_public_rendering` inventory with public accessibility/layout checks.
- Current static checks cover skip links, main-content targets, labelled navigation, labelled public search input, gallery alt fallback signalling, and consistent empty-state component usage.
- Generated inventory file:
  - `docs/production_p5_public_rendering/P5_PART7_ACCESSIBILITY_LAYOUT_INVENTORY_20260614.md`

### Tests

- Added P5 tests for gallery alt-text fallback payload.
- Added P5 audit assertions for accessibility/layout checks.

## Current P5 Status After This Part

- Page types in catalogue defaults: 39
- Specialized frontend renderers: 38
- Generic fallback renderers: 1
- Recommended specialized-renderer gaps: 0
- Public route contracts checked: 9
- Missing public frontend route files: 0
- Public accessibility checks: 7
- Public accessibility failures: 0

The remaining generic fallback is intentional for `generic_page`.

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
Ran 17 tests — OK
P5 public rendering and search checks passed.
```

Passed regressions:

```bash
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Results:

```text
P4 import/export checks: 38 tests OK
P2 tenant hardening checks: 33 tests OK
P3 authentication and RBAC checks: 71 tests OK
```

Passed frontend type check:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Notes:

- `npm ci` still reports 2 moderate dependency vulnerabilities in the existing frontend dependency tree.
- No dependency remediation was attempted in this package because that should be handled separately.
- `npm run build` was not run in this part.

## Migration Notes

No database migration is required.

The public gallery API response shape was extended with non-breaking fields: `alt_text` and `alt_text_missing`.

## Security and Tenant-Safety Notes

- No GET/read endpoint seeding was added.
- Tenant lookup remains delegated to existing public tenant resolution.
- Public gallery still skips non-public file assets before serializing image rows.
- No private/restricted document or media URL exposure was added.

## Remaining P5 Work

Recommended next package:

**P5 Part 8 — Public Performance, Metadata, and Caching Hardening**

Suggested bounded scope:

- Improve metadata for public homepage/list/detail/search pages.
- Add no-index/maintenance-safe metadata behavior where possible.
- Add route-level cache-control decisions without weakening local-first correctness.
- Review image loading strategy and add safe lazy/eager choices where appropriate.
- Keep sitemap/robots work separate or defer to P8 if it depends on custom-domain workflow.
