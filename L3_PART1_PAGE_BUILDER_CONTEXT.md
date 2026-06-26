# L3 Part 1 — Page Builder and Content Publishing Context

Date: 2026-06-17
Base source used: `saas_website_source_20260617_l2_part2_branding_homepage_nav_footer.zip`

## Scope

This patch continues the local-first HEI SaaS Website Builder workflow. It does not add ERP modules and does not change deployment/provider settings.

Primary goal: make page creation, validation, preview, publishing and public rendering more stable for local tenant master-admin testing.

## Implemented

1. Public page slug stabilization
   - New pages can omit slug if title is provided.
   - Backend generates a normalized URL slug from title.
   - Duplicate slugs within the same tenant return a controlled HTTP 400 field error.
   - Same slug is still allowed across different tenants.

2. Website structured page API hardening
   - Added normalized slug validation to the website page-builder serializer.
   - Preserved existing readiness and publish checks.
   - Did not move any seeding/mutation into GET endpoints.

3. Public page index route
   - Added `/{tenantSlug}/pages` frontend route.
   - Lists published pages only via existing public API.
   - Uses the improved public header/navigation from L2 Part 2.
   - Shows a useful empty state if no pages are published.

4. Public page detail rendering
   - Updated `/{tenantSlug}/pages/{slug}` to use the shared public header/navigation.
   - Added breadcrumb, quick public actions, and institution contact sidebar.
   - Draft pages remain unavailable because the backend public endpoint still filters for published status.

5. Dashboard page-builder usability
   - New page title auto-generates slug while the slug is still editable.
   - Added page search, status filter and page-type filter.
   - Published page cards show public URL.
   - Kept advanced JSON controls available but secondary.
   - Kept publishing behind the existing readiness-check/publish action.

6. Docs updated
   - Added L3 Part 1 manual test path to local testing guide.
   - Added master-admin page-builder expectations.
   - Updated final audit file with current L3 page-builder status.

## Changed files

```text
apps/api/apps/public_site/serializers.py
apps/api/apps/website_config/serializers.py
apps/api/tests/website_config/test_website_config_api.py
apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx
apps/web/src/app/[tenantSlug]/pages/page.tsx
apps/web/src/app/dashboard/website/pages/structured-pages-client.tsx
docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md
docs/LOCAL_TESTING_GUIDE.md
docs/MASTER_ADMIN_USER_FLOW.md
L3_PART1_PAGE_BUILDER_CONTEXT.md
```

## Validation performed in sandbox

Backend syntax/checks:

```bash
cd apps/api
python -m py_compile apps/public_site/serializers.py apps/website_config/serializers.py
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Result: passed. No model/migration changes detected.

Frontend:

```bash
cd apps/web
npm ci
npm run typecheck
```

Result: passed.

Targeted Django tests attempted:

```bash
cd apps/api
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_structured_page_builder_generates_slug_and_rejects_duplicate_slug tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_structured_page_publish_requires_page_type_fields tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_public_structured_page_detail_reads_published_pages_only --settings=config.settings.test -v 2 --keepdb
```

The test run timed out in the sandbox while applying migrations, before test assertions completed. Run this locally through Docker after applying the patch.

## Exact local commands to run after applying patch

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

Targeted backend checks:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_structured_page_builder_generates_slug_and_rejects_duplicate_slug tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_structured_page_publish_requires_page_type_fields tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_public_structured_page_detail_reads_published_pages_only --settings=config.settings.test -v 2 --keepdb
```

Frontend check:

```cmd
cd apps\web
npm ci
npm run typecheck
```

## Manual smoke path

```text
1. Login as tenant master admin.
2. Open /dashboard/website/pages.
3. Create a new page with title only; confirm slug auto-fills.
4. Select a page type such as About institution.
5. Fill required template fields.
6. Validate.
7. Save page.
8. Open Public-style preview.
9. Run Check publish readiness.
10. Publish after check.
11. Open /{tenantSlug}/pages and confirm the page is listed.
12. Open /{tenantSlug}/pages/{slug} and confirm the public header/navigation appears.
13. Try creating another page with the same slug and confirm a controlled 400 validation message appears.
```

## Next phase

L3 Part 2 — Notices, documents, gallery and media route.
