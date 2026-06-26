# P5 Part 11 Report — Public Responsive Layout Review and Final Visitor Smoke Hardening

Date: 2026-06-14  
Project: SaaS Website Builder for Higher Education Institutions

## Scope

This bounded package closes the next P5 public website hardening slice after broken-link readiness. It does not add browser-runner dependencies, external crawling, custom-domain logic, CDN logic, or security/dependency remediation.

## Implemented

### Backend audit inventory

- Extended `audit_public_rendering` with static responsive-layout checks for the major public visitor surfaces:
  - homepage;
  - structured page detail;
  - notices;
  - documents;
  - disclosures;
  - gallery;
  - search.
- Added responsive-layout counts and failure counts to the P5 inventory summary.
- Added a dedicated “Responsive Layout Checks” section to the generated Markdown inventory.
- Kept the audit read-only. It only inspects source files and does not perform database writes or external HTTP crawling.

### Public visitor smoke hardening

- Added anonymous visitor smoke coverage for the major public routes:
  - site config;
  - homepage;
  - page list;
  - page detail;
  - notices;
  - documents;
  - disclosures;
  - gallery;
  - search;
  - robots.txt;
  - sitemap.xml.
- The smoke test verifies that public JSON routes remain anonymous, cacheable, tenant-scoped, and do not expose another institution’s public page data.

### Frontend responsive polish

- Tightened the public document action link with a `w-max` layout class so the static responsive audit can verify that action buttons avoid awkward full-width stretching in wider document cards.

## Current P5 Audit Status

- Page types: 39
- Specialized renderers: 38
- Generic fallback: 1, intentionally `generic_page`
- Recommended renderer gaps: 0
- Public route contracts checked: 11
- Missing frontend route files: 0
- Public accessibility checks: 7
- Public accessibility failures: 0
- Public performance/cache/metadata/SEO checks: 5
- Public performance/cache/metadata/SEO failures: 0
- Public responsive layout checks: 7
- Public responsive layout failures: 0

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test

cd ../..
make production-p5-public-rendering-check
```

Result:

```text
Ran 27 tests — OK
P5 public rendering and search checks passed.
```

Also passed:

```bash
cd apps/api
python manage.py test tests.production_import_export --settings=config.settings.test --verbosity 1
python manage.py test tests.academic_master --settings=config.settings.test --verbosity 1
```

Results:

```text
production_import_export: Ran 29 tests — OK
academic_master: Ran 9 tests — OK
```

Also passed:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 33 tests — OK
P2 tenant hardening checks passed.
```

Also passed by direct equivalent command:

```bash
cd apps/api
python manage.py test tests.production_auth tests.accounts_rbac tests.production_tenant_hardening --settings=config.settings.test --verbosity 1
```

Result:

```text
Ran 78 tests — OK
```

Frontend validation:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Result: TypeScript check passed.

## Validation Limitations

- `make production-p4-import-check` was started as a combined make target but the sandbox terminated it while the test database was being created. The same target’s two test groups were rerun separately and passed: `tests.production_import_export` and `tests.academic_master`.
- `make production-p3-auth-check` was started after P2 in a combined chain but the sandbox terminated it after check/migration dry-run. The direct equivalent Django test command passed.
- `npm ci` still reports 2 moderate frontend dependency vulnerabilities in the existing dependency tree. No dependency update was performed in this package.
- `npm run build` was not run in this package.
- No browser-runner responsive visual test was added; that should remain a separate package if Playwright/Cypress is approved.

## Migration Notes

No database migration is required.

## Files Changed

- `apps/api/apps/public_site/rendering_audit.py`
- `apps/api/tests/production_public_rendering/test_public_rendering_audit.py`
- `apps/web/src/app/[tenantSlug]/documents/page.tsx`
- `docs/production_p5_public_rendering/P5_PART11_RESPONSIVE_VISITOR_SMOKE_INVENTORY_20260614.md`
- `docs/production_p5_public_rendering/P5_PART11_RESPONSIVE_VISITOR_SMOKE_REPORT_20260614.md`
- `docs/production_p5_public_rendering/NEXT_PART_CONTEXT_P5_PART11_20260614.md`
