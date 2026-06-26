# L6 Local Closeout and Handoff

Date: 2026-06-17
Track: L6 — institution-type access profiles and complete sample website experience
Status: local-first closeout package

## 1. Product scope confirmed

This project remains an HEI SaaS Website Builder. L6 adds institution-type controlled website-builder access and complete editable sample websites for supported institution types.

Admissions remains informational only:

- admission overview/instructions;
- admission link;
- important dates;
- notices/notifications;
- brochure/document links;
- contact information.

L6 does not add applicant accounts, application workflow, merit list, verification, payment, counselling, Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance, Inventory or any other ERP module.

## 2. What L6 completed

### L6 Part 1 — institution-type feature access and login code

Platform super admin can select the institution type, allowed website-builder features and an institution access code while onboarding an institution. The code is stored as a hash. Tenant admin login supports email, password and the institution access code when required.

### L6 Part 2 — demo blueprint catalog

A source-controlled demo website blueprint catalog was added for:

- state/public university;
- private university;
- deemed university;
- autonomous college;
- affiliated college;
- standard college;
- general HEI/other.

Each blueprint contains public website content only: homepage sections, navigation, quick links, footer links, pages, notices, document placeholders, gallery albums, contact entries, disclosure examples and informational admissions content.

### L6 Part 3 — blueprint generator

A write-side service and command can apply a complete sample website to a tenant:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --apply --format markdown
```

Dry-run is the default unless `--apply` is supplied.

### L6 Part 4 — Start Website sample-vs-blank choice

The Start Website wizard now offers:

1. **Edit a complete sample website** — applies the selected demo blueprint as editable tenant-owned public website content.
2. **Create my own website** — preserves the previous blank/custom setup flow.

Catalog and preview reads remain read-only.

### L6 Part 5 — sample editor guidance

Sample-generated websites are marked with sample metadata. The dashboard and setup flow show guidance to replace or review sample pages, homepage sections, documents and gallery content.

### L6 Part 6 — sample review/replace closeout

Sample markers are cleared when admins edit/replace relevant content or explicitly mark a group reviewed. A write-side endpoint and local command are available:

```cmd
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group all --apply
```

### L6 Part 7 — institution-type sample acceptance smoke

Local QA can generate one sample tenant for every supported institution type:

```cmd
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

The frontend includes Playwright smoke coverage for these generated tenants:

```cmd
docker compose run --rm web npm run e2e:sample-sites
```

## 3. One-command local L6 acceptance path

Linux/macOS/Git Bash:

```bash
bash infra/scripts/local_l6_acceptance.sh
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l6_acceptance.ps1
```

Make target:

```bash
make local-l6-acceptance
```

The command sequence runs Docker database setup, migrations, platform seed, blueprint validation, institution-type sample-site preview/apply, targeted backend L6 tests and frontend typecheck.

Browser smoke is optional because first-time Playwright browser installation can be slow:

```bash
RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l6_acceptance.sh
```

If browser binaries are missing:

```bash
INSTALL_PLAYWRIGHT=1 RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l6_acceptance.sh
```

PowerShell equivalent:

```powershell
$env:RUN_BROWSER_SMOKE="1"
$env:INSTALL_PLAYWRIGHT="1"
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l6_acceptance.ps1
```

## 4. Manual acceptance checklist

After the automated checks pass, verify these flows manually:

1. Login as platform super admin.
2. Create an institution from `/dashboard/platform/tenants`.
3. Select an institution type.
4. Select allowed website-builder features.
5. Set an institution access code.
6. Logout.
7. Login as the institution master admin with email, password and the institution access code.
8. Open `/dashboard/website/setup`.
9. Choose **Edit a complete sample website**, preview and apply.
10. Confirm the dashboard shows sample-content guidance.
11. Open `/dashboard/website` and mark sample groups reviewed after checking them.
12. Repeat Start Website with **Create my own website** on a separate tenant to ensure blank/custom setup still works.
13. Open public tenant routes for pages, admissions, notices, documents, gallery, contact, disclosures, search, robots.txt and sitemap.xml.

## 5. Institution-type sample tenant URLs

After running `prepare_institution_type_sample_sites --apply`, verify:

```text
http://localhost:3000/sample-research-institute
sample-state-university
http://localhost:3000/sample-private-university
http://localhost:3000/sample-deemed-university
http://localhost:3000/sample-autonomous-college
http://localhost:3000/sample-affiliated-college
http://localhost:3000/sample-college
http://localhost:3000/sample-general-hei
```

For each tenant, check:

```text
/{tenantSlug}
/{tenantSlug}/pages
/{tenantSlug}/admissions
/{tenantSlug}/notices
/{tenantSlug}/documents
/{tenantSlug}/gallery
/{tenantSlug}/contact
/{tenantSlug}/disclosures
/{tenantSlug}/search?q=admissions
/{tenantSlug}/robots.txt
/{tenantSlug}/sitemap.xml
```

## 6. Commands for targeted verification

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_feature_access tests.local_access.test_l6_demo_blueprints tests.local_access.test_l6_demo_blueprint_generator tests.local_access.test_l6_setup_wizard_sample_choice tests.local_access.test_l6_sample_guidance tests.local_access.test_l6_institution_type_sample_sites --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run e2e:public-site
docker compose run --rm web npm run e2e:sample-sites
```

## 7. Handoff for the next phase

Recommended next phase after local validation is **L7 — final product polish and documentation cleanup for pilot readiness**.

Do not resume deployment/provider/P13 work until the L6 local acceptance script and manual flows above are clear on the user's laptop. L7 should remain local-first and should not expand ERP/admissions workflow scope.
