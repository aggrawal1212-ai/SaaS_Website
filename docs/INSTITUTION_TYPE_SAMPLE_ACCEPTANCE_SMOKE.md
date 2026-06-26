# L6 Institution-Type Sample Acceptance Smoke

This document verifies that the complete sample website experience works for every supported HEI institution type in local development.

This remains a website-builder smoke path only. It does not create or test applicant accounts, admission workflows, merit lists, verification, payment, counselling, Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory.

## 1. Prepare the local database

From the repository root:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
```

## 2. Preview the institution-type sample sites

Dry-run is the default and does not write tenants or content:

```cmd
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --format json
```

## 3. Generate all sample institution-type websites

```cmd
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

The command creates or updates the following local public sample tenants:

```text
sample-research-institute
sample-state-university
sample-private-university
sample-deemed-university
sample-autonomous-college
sample-affiliated-college
sample-college
sample-general-hei
```

Each tenant receives a complete editable public website generated from its matching sample blueprint: homepage sections, navigation, quick links, footer, pages, notices, public document placeholders, gallery placeholders, contact directory, informational admissions page and disclosure examples.

## 4. Start local web/API services

```cmd
docker compose up -d --build api web
docker compose ps
```

## 5. Run browser smoke for every sample institution type

```cmd
docker compose run --rm web npm run e2e:sample-sites
```

If Playwright browser binaries are missing:

```cmd
docker compose run --rm web npm run e2e:install
docker compose run --rm web npm run e2e:sample-sites
```

The test checks each sample tenant route set:

```text
/{slug}
/{slug}/pages
/{slug}/pages/about
/{slug}/pages/academics
/{slug}/pages/admissions
/{slug}/admissions
/{slug}/notices
/{slug}/documents
/{slug}/gallery
/{slug}/contact
/{slug}/disclosures
/{slug}/search?q=admissions
/{slug}/search?q=admissions&source_type=invalid
/{slug}/robots.txt
/{slug}/sitemap.xml
```

It also checks that public header links remain tenant-scoped, for example `/sample-college/contact`, not `/contact`.

## 6. Optional: smoke only selected sample slugs

The Playwright test reads `E2E_SAMPLE_TENANT_SLUGS`:

```cmd
set E2E_SAMPLE_TENANT_SLUGS=sample-college,sample-state-university
docker compose run --rm web npm run e2e:sample-sites
```

On PowerShell:

```powershell
$env:E2E_SAMPLE_TENANT_SLUGS="sample-college,sample-state-university"
docker compose run --rm web npm run e2e:sample-sites
```

## 7. Sample marker acceptance

After sample websites are generated, they intentionally contain open sample markers until the tenant admin edits/replaces content or explicitly marks it reviewed.

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant sample-college
```

When a site has been reviewed locally:

```cmd
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant sample-college --group all --apply
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant sample-college --fail-on-open-sample
```
