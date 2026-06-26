# L2 Part 1 — Start Website Wizard Completion Context

Date: 2026-06-16
Base source: `saas_website_source_20260616_l1_part2_master_admin_first_login.zip`
Output source: `saas_website_source_20260616_l2_part1_start_website.zip`

## Scope

This slice keeps the project local-first and limited to the HEI SaaS Website Builder. It does not expand ERP modules and does not resume deployment/provider work.

## Implemented

1. Guarded `/dashboard/website/setup` so it requires institution tenant context.
2. Made Start Website catalog loading read-only for tenant defaults:
   - no `WebsiteConfig` creation from setup wizard GET;
   - no `TenantSettings` creation from setup wizard GET;
   - no homepage/navigation creation from setup wizard GET.
3. Added a setup-state payload to the wizard catalog:
   - applied/not started status;
   - counts for pages, draft/published pages, active homepage sections and root navigation;
   - dashboard/setup/public preview URLs.
4. Kept design preset catalog visible even if DB seed data is missing by using read-only in-memory fallback values from the system default preset definitions.
5. Preserved preview as a read-only operation.
6. Updated Apply behavior so the selected design preset is saved to `WebsiteConfig.default_template_key` even when `apply_design_preset=false`.
7. Kept default page generation in draft mode unless `publish_pages=true` is explicitly submitted.
8. Improved the Start Website frontend:
   - visible setup status summary;
   - validation before preview/apply;
   - Apply disabled until preview exists;
   - success panel links to public preview, branding and generated pages.
9. Added backend tests for:
   - catalog + preview;
   - catalog read-only behavior;
   - selected design preset persistence without design record generation;
   - public site config/homepage availability after apply;
   - default draft-page generation.
10. Updated local/master-admin/audit docs for L2 Part 1.

## Changed files

```text
apps/api/apps/website_config/services.py
apps/api/apps/website_config/setup_wizard.py
apps/api/tests/website_config/test_website_config_api.py
apps/web/src/app/dashboard/website/setup/page.tsx
apps/web/src/app/dashboard/website/setup/setup-wizard-client.tsx
apps/web/src/lib/website-admin.ts
docs/LOCAL_TESTING_GUIDE.md
docs/MASTER_ADMIN_USER_FLOW.md
docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md
L2_PART1_START_WEBSITE_CONTEXT.md
```

## Validation performed

Backend:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_catalog_and_preview_expose_guided_flow tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_catalog_is_read_only_for_missing_tenant_defaults tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_apply_saves_selected_design_even_without_preset_generation tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_apply_makes_public_preview_payload_available tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_apply_creates_website_skeleton_without_publishing_by_default --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_onboarding.test_p11_part1_onboarding_activation tests.production_onboarding.test_p11_part2_tenant_welcome --settings=config.settings.test -v 2 --keepdb
```

Results:

- System check passed.
- No migration changes detected.
- 5 targeted Start Website tests passed.
- 11 targeted onboarding/welcome regression tests passed.

Frontend:

```bash
cd apps/web
npm ci
npm run typecheck
```

Result: TypeScript typecheck passed.

Note: a broad `tests.website_config.test_website_config_api` run was attempted, but it exceeded the sandbox timeout after progressing through many passing tests. It is not claimed as a full pass here.

## Local commands for the user

After applying the patch:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Optional demo refresh:

```cmd
docker compose run --rm api python manage.py seed_demo_local
docker compose run --rm api python manage.py verify_local_setup --include-demo
```

Manual browser smoke:

```text
1. Login as tenant master admin.
2. Open /dashboard/website/setup.
3. Confirm setup status appears.
4. Fill/check identity fields.
5. Choose preset and design preset.
6. Keep Publish pages immediately off for local smoke.
7. Click Preview.
8. Confirm planned record counts and warnings, if any.
9. Click Apply.
10. Open Public preview from the success panel and confirm /{tenantSlug} renders.
11. Open Branding and generated Pages from the success panel.
```

## Next phase

Continue with L2 Part 2 — Branding, homepage, navigation and footer.
