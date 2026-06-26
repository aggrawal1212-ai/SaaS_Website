# L4 Part 1 — Admissions Information Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l3_part2_public_content_media.zip`

## Scope

This patch keeps admissions strictly informational. It does not implement applicant registration, admission forms, merit lists, verification, payment collection, counselling workflow, or full Admission ERP.

## What changed

1. Replaced `/dashboard/admissions` future-module placeholder with a dedicated **Admissions Information** editor.
2. The editor creates or updates the tenant public structured page with slug `admissions` and page type `admission_page`.
3. Supported public fields:
   - admission session,
   - admission overview/notice,
   - external admission portal link,
   - eligibility/instructions,
   - how-to-apply guidance,
   - prospectus/brochure document,
   - fee structure document,
   - important dates,
   - notice/help links,
   - admission office/contact person,
   - email,
   - phone,
   - office hours.
4. Added public shortcut `/{tenantSlug}/admissions`, which redirects to `/{tenantSlug}/pages/admissions`.
5. Public header now includes Admissions as an essential public link fallback.
6. Public admission-page renderer now shows a visitor-focused admissions information layout and explicitly avoids full workflow language.
7. Backend admission page-type catalog now labels this as `Admissions information`, removes required eligibility, adds informational fields, and documents that this is not full Admission ERP.
8. Added backend regression test for the informational admissions page type and publishable admissions page payload.
9. Updated local testing and master-admin docs.

## Changed files

```text
L4_PART1_ADMISSIONS_INFORMATION_CONTEXT.md
apps/api/apps/website_config/academic_features.py
apps/api/apps/website_config/services.py
apps/api/tests/website_config/test_website_config_api.py
apps/web/src/app/[tenantSlug]/admissions/page.tsx
apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx
apps/web/src/app/dashboard/admissions/admissions-information-client.tsx
apps/web/src/app/dashboard/admissions/page.tsx
apps/web/src/components/public-site/PublicSiteHeader.tsx
docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md
docs/LOCAL_TESTING_GUIDE.md
docs/MASTER_ADMIN_USER_FLOW.md
```

## Validation performed

Backend static/system checks:

```bash
cd apps/api
python -m py_compile apps/website_config/services.py apps/website_config/academic_features.py tests/website_config/test_website_config_api.py
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Result: passed; no model/migration changes detected.

Frontend typecheck:

```bash
cd apps/web
npm ci
npx tsc --noEmit --pretty false
```

Result: passed with exit code 0.

Targeted Django test attempted:

```bash
cd apps/api
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_admissions_information_page_type_is_informational_only --settings=config.settings.test -v 1 --keepdb
```

Sandbox result: timed out during Django test runner execution. The test file compiles and should be rerun locally through Docker.

## Local commands to run

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Targeted backend check:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_admissions_information_page_type_is_informational_only --settings=config.settings.test -v 2 --keepdb
```

Frontend check:

```cmd
cd apps\web
npm ci
npm run typecheck
```

Manual smoke:

1. Login as tenant master admin.
2. Open `/dashboard/admissions`.
3. Upload prospectus/fee PDFs in `/dashboard/documents` first if required and mark them public.
4. Add admission session, overview, admission link, dates, selected brochure/fee documents, notice/help links, and contact details.
5. Save draft.
6. Save and publish.
7. Open `/{tenantSlug}/admissions` and confirm it redirects to `/{tenantSlug}/pages/admissions`.
8. Confirm public page shows information-only sections.
9. Confirm no applicant form, merit list, verification, payment or Admission ERP workflow is shown.

## Next phase

L4 Part 2 — Disclosures and contact information.
