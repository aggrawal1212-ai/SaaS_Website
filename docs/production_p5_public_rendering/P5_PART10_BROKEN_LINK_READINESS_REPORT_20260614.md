# P5 Part 10 Report — Public Broken-Link and External-Link Readiness Hardening

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Scope

P5 Part 10 hardened the public broken-link readiness checks without adding external network crawling. The work stayed inside public website launch-readiness and preserved the rule that public/read endpoints must remain read-only.

## Implemented

- Upgraded `broken_link_report()` into a grouped readiness payload.
- Added issue fields suitable for dashboard rendering:
  - `source_area`
  - `code`
  - `severity`
  - `suggested_fix_path`
  - `url`
  - `link_type`
- Added `issues_by_source` / `groups` response sections.
- Added `route_checks` for core public routes:
  - homepage
  - notices
  - documents
  - disclosures
  - gallery
  - search
  - robots.txt
  - sitemap.xml
- Added internal public-route validation for malformed and unknown routes.
- Added validation for published page links using `/<tenantSlug>/pages/<pageSlug>`.
- Added critical rejection for links pointing to another tenant slug.
- Added validation for document references used by navigation/footer links:
  - cross-tenant document references
  - private/restricted document references
  - missing public document URL
- Preserved support for document links that use a direct external URL instead of a `FileAsset`.
- Kept checks local and deterministic; no external HTTP crawling was added.
- Extended the P5 public rendering audit inventory with a broken-link readiness marker.
- Added tests for grouped issue output, malformed/missing page references, unpublished page references, cross-tenant link safety, private document references, and launch-centre report integration.

## Files Changed

- `apps/api/apps/website_config/services.py`
- `apps/api/apps/public_site/rendering_audit.py`
- `apps/api/tests/production_public_rendering/test_public_rendering_audit.py`
- `docs/production_p5_public_rendering/P5_PART10_BROKEN_LINK_READINESS_REPORT_20260614.md`
- `docs/production_p5_public_rendering/P5_PART10_BROKEN_LINK_READINESS_INVENTORY_20260614.md`
- `docs/production_p5_public_rendering/NEXT_PART_CONTEXT_P5_PART10_20260614.md`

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

Result: 26 tests OK.

Passed:

```bash
make production-p4-import-check
```

Result: 38 tests OK.

Passed:

```bash
make production-p2-tenant-hardening-check
```

Result: 33 tests OK.

Passed:

```bash
make production-p3-auth-check
```

Result: 71 tests OK.

## Validation Notes

- A combined command chain timed out while entering later Make targets. The affected targets were rerun separately and passed.
- Frontend TypeScript was not rerun because this part did not change frontend code.
- No external-link live crawling was attempted by design; tests stay deterministic and offline-safe.

## Migration Notes

No database migration is required.

## Current P5 Audit Snapshot

- Page types: 39
- Specialized frontend renderers: 38
- Generic fallback renderers: 1, intentionally `generic_page`
- Recommended specialized-renderer gaps: 0
- Public route contracts checked: 11
- Missing frontend route files: 0
- Public accessibility checks: 7
- Public accessibility failures: 0
- Public performance/cache/metadata/readiness checks: 5
- Public performance/cache/metadata/readiness failures: 0

## Remaining P5 Work

Recommended next package: P5 Part 11 — Public responsive/mobile layout review and final public visitor smoke hardening.

Keep dependency vulnerability remediation as a separate bounded package because `npm ci` previously reported two moderate vulnerabilities in the existing frontend dependency tree.
