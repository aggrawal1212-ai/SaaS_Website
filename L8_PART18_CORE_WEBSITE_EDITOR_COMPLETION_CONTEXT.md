# L8 Part 18 — Core Website Editor Completion

Date: 2026-06-20  
Baseline source: `saas_website_source_20260620_l8_part17_feature_aware_dashboard_subadmin_nav.zip`

## Scope

This phase begins the core editor-hardening pass described in the completion implementation guide. It stays within the local-first HEI Website Builder scope and does not add ERP, applicant workflow, production deployment, billing, provider integration, or new business logic.

The focus is on making the primary website editing screens more dependable for institution admins and scoped sub-admins.

## Implemented changes

### 1. Shared editor feedback utilities

Added `apps/web/src/components/EditorFeedback.tsx` with:

- `EditorAlert` for consistent success/error/warning/info banners.
- `EditorValidationSummary` for grouped field-level issues.
- `FieldError` for inline field messages.
- `normalizeEditorError` for readable API/client errors.
- lightweight validators for email, hex colour and slug values.
- `confirmEditorAction` wrapper for browser confirmation prompts.

### 2. Branding designer hardening

Updated `apps/web/src/app/dashboard/website/branding/branding-designer-client.tsx`:

- Added local field validation before preview and save.
- Validates institution name, website title, public email, colour hex values and SEO metadata lengths.
- Adds field-level errors and validation summary.
- Uses shared editor alerts for save/error states.
- Keeps form state unchanged on failed validation or API save failure.

### 3. Structured page builder hardening

Updated `apps/web/src/app/dashboard/website/pages/structured-pages-client.tsx`:

- Added local validation before template validation and save.
- Validates title, slug, structured-content JSON, layout JSON, page-type required fields and SEO metadata lengths.
- Adds field-level errors to title, slug, structured template fields, JSON fields and SEO fields.
- Adds shared validation summary and alert banners.
- Adds explicit confirmation before publishing a page to the public website.
- Keeps page form state stable on validation/API failure.

### 4. Navigation/footer/quick-link builder hardening

Updated `apps/web/src/app/dashboard/website/navigation/navigation-footer-client.tsx`:

- Adds shared editor alerts.
- Adds confirmation guard to destructive delete operations for menu items, footer columns, footer links, quick-link groups and quick links.
- Keeps existing create/update/toggle behavior unchanged.

### 5. Editor completion audit

Added `apps/web/scripts/audit-editor-completion.mjs` and package script:

```powershell
docker compose run --rm web npm run audit:editor-completion
```

The audit checks that the hardened editor pages retain shared validation, field-level feedback and confirmation safeguards.

### 6. Local command updates

Updated:

- `LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `infra/scripts/local_start_and_test.ps1`

The local helper now runs:

- working-copy audit;
- route-scope audit;
- dashboard-access metadata audit;
- editor-completion audit.

## Changed files

- `LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `infra/scripts/local_start_and_test.ps1`
- `apps/web/package.json`
- `apps/web/scripts/audit-editor-completion.mjs`
- `apps/web/src/components/EditorFeedback.tsx`
- `apps/web/src/app/dashboard/website/branding/branding-designer-client.tsx`
- `apps/web/src/app/dashboard/website/pages/structured-pages-client.tsx`
- `apps/web/src/app/dashboard/website/navigation/navigation-footer-client.tsx`

## Sandbox validation performed

From `apps/web`:

```text
node scripts/audit-editor-completion.mjs
node scripts/audit-working-page-copy.mjs
node scripts/audit-dashboard-route-guards.mjs
node scripts/audit-dashboard-access-metadata.mjs
package.json valid
```

Additional syntax-balance check was run over changed TS/TSX files.

## Validation not run in sandbox

Full Docker, Django tests, full TypeScript typecheck and Playwright browser execution were not run here because the sandbox does not include the project Docker runtime, installed node modules, Django dependencies or browser binaries.

## Local test commands

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run audit:editor-completion
docker compose run --rm web npm run e2e:dashboard
```

## Recommended next phase

L8 Part 19 should continue editor completion across the remaining content-manager screens:

- public content manager;
- documents manager;
- gallery manager;
- disclosures manager;
- admissions information editor;
- homepage section editor.

Primary focus: consistent validation/field errors, archive/delete confirmations, preview links, upload empty states and editor-specific E2E coverage.
