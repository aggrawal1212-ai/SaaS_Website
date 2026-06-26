# Local Testing Guide

This guide is for local functional completion of the HEI SaaS Website Builder. It is not a deployment guide.

## 1. Start from a clean local environment

From the repository root:

```bash
cp .env.example .env

docker compose up -d --build db redis

docker compose run --rm api python manage.py migrate

docker compose run --rm api python manage.py seed_platform

docker compose run --rm api python manage.py verify_local_setup
```

The `seed_platform` command is required on a fresh database. It seeds platform catalog records such as modules, roles, permissions, disclosures, website presets/page types, security controls and plan/catalog defaults. `verify_local_setup` is read-only and confirms that the seed baseline exists. Do not rely on dashboard GET endpoints to seed data.

Create a platform superuser only when you need a custom login beyond the deterministic local acceptance account:

```bash
docker compose run --rm api python manage.py createsuperuser
```

Start API and web:

```bash
docker compose up -d --build api web
```

Open:

```text
http://localhost:3000/auth/login
```

## 2. Optional demo seed

For deterministic local acceptance data:

```bash
docker compose run --rm api python manage.py seed_local_acceptance

docker compose run --rm api python manage.py verify_local_setup --include-demo
```

Expected demo credentials:

```text
Demo public site: http://localhost:3000/demo
Demo tenant admin: demo-admin@example.com
Demo password: Demo@12345
```


## 2A. Fresh setup shortcut

On Windows CMD, run the explicit commands above. On Git Bash/WSL/macOS/Linux, this convenience script performs the same local-first sequence:

```bash
bash infra/scripts/local_setup.sh
```

To include demo data in that script:

```bash
INCLUDE_DEMO=1 bash infra/scripts/local_setup.sh
```

The script runs Docker database services, migrations, `seed_platform`, read-only verification, optional demo seed, optional demo verification, superuser creation, and starts API/web. It does not perform deployment/provider work.

## 3. Platform-superuser smoke test

Sign in as the platform superuser. With no institution tenant context, `/dashboard` should show platform operations only:

- Institution Onboarding;
- Support Operations;
- Billing Operations;
- Security and Privacy.

It should not show tenant website-builder cards such as Start Website, Branding, Pages, Media Library or Launch Centre.

Open Institution Onboarding and create a test institution with a first master-admin account. Keep a note of:

- institution slug;
- master-admin email;
- master-admin password;
- public preview URL.

## 4. Master-admin smoke test

Sign out, then sign in as the institution master admin.

Expected dashboard behavior:

- website-builder dashboard is visible;
- platform-only screens are not shown in advanced tenant dashboard cards;
- Start Website is the primary action;
- `/dashboard/media` opens the media hub with Documents and Gallery links;
- future ERP modules are hidden from the main flow or clearly marked as future/not enabled.

## 5. Public website smoke test

After running Start Website and saving basic content, verify these routes for the tenant slug:

```text
/{tenantSlug}
/{tenantSlug}/notices
/{tenantSlug}/documents
/{tenantSlug}/gallery
/{tenantSlug}/disclosures
/{tenantSlug}/search
/{tenantSlug}/sitemap.xml
/{tenantSlug}/robots.txt
```

Public page detail routes depend on the created page slugs, for example:

```text
/{tenantSlug}/pages/about
/{tenantSlug}/pages/admissions
```

## 6. Frontend validation

```bash
cd apps/web
npm ci
npm run typecheck
```

## 7. Backend validation

```bash
docker compose run --rm api python manage.py check --settings=config.settings.test

docker compose run --rm api python manage.py test tests --settings=config.settings.test -v 2 --keepdb
```

## 8. Current local-first rule

Do not resume deployment/provider/P13 work until the local platform-to-master-admin website-building path passes manual QA.

## L1 onboarding verification details

For the platform onboarding form, use a master-admin email that is not the platform superuser email. The platform user and tenant master-admin should remain separate users. A successful onboarding response should show:

- institution name and slug;
- master-admin email;
- login URL: `http://localhost:3000/auth/login`;
- master-admin dashboard URL: `http://localhost:3000/dashboard`;
- public preview URL: `http://localhost:3000/{tenantSlug}`;
- handoff status and downloadable handoff/starter package actions.

If the form returns a validation error, read the field-specific message. Common local errors are duplicate slug, missing `seed_platform`, weak password, or using the platform superuser email as the institution master-admin email.

Backend verification for this slice:

```bash
cd apps/api
python manage.py test tests.production_onboarding.test_p11_part1_onboarding_activation tests.production_onboarding.test_p11_part2_tenant_welcome tests.production_onboarding.test_p11_part3_activation_requests tests.tenant_isolation.test_tenant_onboarding --settings=config.settings.test -v 2 --keepdb
```

## L1 Part 2 master-admin first-login check

After applying L1 Part 2, run the same backend setup commands, then test both login roles:

```bash
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Manual browser path:

```text
Platform user:
- Login at http://localhost:3000/auth/login as platform-admin@example.com / Demo@12345 after running seed_local_acceptance, or use your own platform superuser.
- Open /dashboard.
- Confirm tenant website-builder cards are hidden unless an institution context exists.

Tenant master admin:
- Login with the master-admin account created in Institution Onboarding.
- Open /dashboard.
- Confirm Start Website is the main first action.
- Open /dashboard/welcome.
- Confirm the page loads and no checklist item links to /dashboard/platform/*.
- Open /dashboard/website/setup from the dashboard and from the welcome page.
```

Targeted backend validation:

```bash
cd apps/api
python manage.py test tests.production_onboarding.test_p11_part2_tenant_welcome --settings=config.settings.test -v 2 --keepdb
```

Frontend validation:

```bash
cd apps/web
npm ci
npm run typecheck
```

## L2 Part 1 Start Website local validation

After platform onboarding and master-admin login are working, test the Start Website wizard:

```bash
cd apps/api
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_catalog_and_preview_expose_guided_flow tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_catalog_is_read_only_for_missing_tenant_defaults tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_apply_creates_website_skeleton_without_publishing_by_default tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_apply_saves_selected_design_even_without_preset_generation tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_apply_makes_public_preview_payload_available --settings=config.settings.test -v 2 --keepdb
```

Frontend validation:

```bash
cd apps/web
npm ci
npm run typecheck
```

Browser path:

```text
- Login as tenant master admin.
- Open /dashboard/website/setup.
- Generate preview.
- Apply setup.
- Open /{tenantSlug} from the success panel.
```

## L2 Part 2 public header and navigation smoke

After applying the L2 Part 2 patch, verify that the public homepage remains usable even when many academic information pages have been generated.

1. Start the local stack and log in as a tenant master admin.
2. Run Start Website if it has not already been applied.
3. Open the public site at `http://localhost:3000/<tenantSlug>`.
4. Confirm the header shows a short primary menu instead of wrapping dozens of links across the screen.
5. Open the `More` menu and confirm grouped links appear under Institution, Academics, Admissions & Student Services, Exams & Updates, Quality & Research, or Utilities.
6. Confirm Search, UGC Disclosures, Notices, Documents, Gallery and Contact remain easy to reach.
7. Confirm the page works on a narrow/mobile browser width through the collapsed Menu control.

The public header grouping is a rendering-layer usability safeguard. It does not delete existing navigation records. Existing tenants with many generated root links therefore remain recoverable in the dashboard while the public website stays readable for general visitors.

## L3 Part 1 Page Builder validation

After Start Website has created the initial tenant website skeleton, test page creation and publishing:

```text
1. Login as tenant master admin.
2. Open /dashboard/website/pages.
3. Click New page.
4. Enter a title. The slug should be generated automatically.
5. Select a page type such as About institution or Contact page.
6. Fill the visible template fields. Do not use Advanced JSON unless needed.
7. Click Validate.
8. Click Save page.
9. Click Public-style preview.
10. Click Check publish readiness.
11. Click Publish after check.
12. Open /{tenantSlug}/pages and confirm the page appears in the public index.
13. Open /{tenantSlug}/pages/{slug} and confirm the public page uses the same public header/navigation as the homepage.
```

Slug behavior:

- a new page may omit slug if the title is provided;
- the backend normalizes the slug;
- duplicate slugs are rejected with a 400 field error instead of a database error;
- the same slug may exist in another tenant, but not twice in the same tenant.

Targeted backend validation for this slice:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_structured_page_builder_generates_slug_and_rejects_duplicate_slug tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_structured_page_publish_requires_page_type_fields tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_public_structured_page_detail_reads_published_pages_only --settings=config.settings.test -v 2 --keepdb
```

Frontend validation:

```bash
cd apps/web
npm ci
npm run typecheck
```

## L3 Part 2 — Public content and media smoke

After applying the L3 Part 2 patch, verify the public content flow locally:

1. Login as a tenant master admin.
2. Open `/dashboard/media` and confirm Documents, Gallery and Notice Attachments are visible.
3. Upload a PDF from `/dashboard/documents`. Keep it private first.
4. Open `/dashboard/public-content`, create a notice, attach the uploaded PDF, and publish the notice.
5. Confirm the attached PDF is automatically made public when the notice is published.
6. Open `/{tenantSlug}/notices`, search for the notice title, and open the attachment.
7. Open `/{tenantSlug}/documents`, search for a public document, filter by category, and confirm only public current documents are shown.
8. Open `/dashboard/gallery`, create an album, upload an image, publish the album, then open `/{tenantSlug}/gallery`.
9. Confirm public notices, documents and gallery pages all use the same compact public header and grouped navigation.

Admissions remains informational only: use notices, documents and public pages for admission dates, brochure links, notifications and external admission portal URLs. Do not create a full admission workflow in this local phase.

## L4 Part 1 — Admissions information smoke

Admissions remains a public information surface only in this phase.

After applying the L4 Part 1 patch:

1. Login as a tenant master admin.
2. Open `/dashboard/admissions`.
3. Add an admission session, admission overview, external admission link, important dates, brochure/prospectus document, fee document and admission helpdesk contact.
4. Use `/dashboard/documents` first if you need to upload brochure or fee-structure PDFs; mark them public before selecting them on the admissions page.
5. Save as draft, then use **Save and publish**.
6. Open `/{tenantSlug}/admissions` and confirm it redirects to `/{tenantSlug}/pages/admissions`.
7. Confirm the public admissions page shows only informational sections: admission link, important dates, prospectus/brochure, fee structure, guidance, notices/help links and contact details.
8. Confirm there is no applicant form, merit list, verification, payment, or Admission ERP workflow exposed.

Targeted backend check:

```bash
cd apps/api
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_admissions_information_page_type_is_informational_only --settings=config.settings.test -v 2 --keepdb
```

Frontend validation:

```bash
cd apps/web
npm ci
npm run typecheck
```

## L4 Part 2 — Disclosures and contact information checks

After applying the L4 Part 2 patch, verify the public compliance/contact flow locally:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Manual route checks:

1. Open `/{tenantSlug}/contact` and confirm official email, phone, address, and public directory entries render clearly.
2. Open `/{tenantSlug}/disclosures` and confirm the compact public header is shown.
3. Use the disclosure search, section filter, and review-status filter.
4. Open one disclosure detail page from the disclosure list.
5. Confirm due-soon/overdue disclosure review warnings are understandable and do not hide published content.
6. Login as tenant master admin and use `/dashboard/public-content` to maintain contact-directory entries.
7. Login as tenant master admin and use `/dashboard/disclosures` to edit/submit/approve/publish mandatory disclosure items.

The contact page is public website content only. It does not create a grievance workflow, ticketing system, admission helpdesk workflow, or student ERP.

## L5 Part 1 — Public website final local smoke

This phase verifies the complete local public website path for the seeded demo tenant and for one newly created institution. It is still local functional QA only; do not use this checklist to start deployment, provider configuration or production hardening.

Run the baseline setup first:

```cmd
copy .env.example .env
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py seed_local_acceptance
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose run --rm api python manage.py smoke_local --fail-fast
docker compose up -d --build api web
docker compose ps
```

If `.env` already exists and your local site is working, do not overwrite it unless you intentionally want to reset local configuration.

Demo public routes to open in the browser:

```text
http://localhost:3000/demo
http://localhost:3000/demo/pages
http://localhost:3000/demo/pages/about
http://localhost:3000/demo/pages/admissions
http://localhost:3000/demo/admissions
http://localhost:3000/demo/notices
http://localhost:3000/demo/notices?notice_type=admission
http://localhost:3000/demo/documents
http://localhost:3000/demo/gallery
http://localhost:3000/demo/contact
http://localhost:3000/demo/disclosures
http://localhost:3000/demo/search?q=Demo
http://localhost:3000/demo/robots.txt
http://localhost:3000/demo/sitemap.xml
```

New institution smoke path:

1. Login at `http://localhost:3000/auth/login` as the platform superuser.
2. Open `/dashboard/platform/tenants` and create a new institution with a unique slug and a first master-admin account.
3. Logout and login with the institution master-admin account.
4. Open `/dashboard` and confirm the tenant website-builder dashboard appears.
5. Open `/dashboard/website/setup`, generate Preview, then Apply.
6. Publish at least one normal page.
7. Publish at least one notice.
8. Upload or publish at least one public document.
9. Publish at least one gallery album/image.
10. Publish admissions information from `/dashboard/admissions`; keep it information-only.
11. Add or confirm public contact details and contact-directory entries.
12. Publish at least one mandatory disclosure item or verify the public disclosure empty state.
13. Open the same public route list using the new institution slug.

Expected L5 behavior:

- public Contact links should open `/{tenantSlug}/contact`, not a stale `#contact` homepage anchor;
- `/{tenantSlug}/admissions` should render a public admissions information page when published and a useful public fallback when not yet published;
- demo seed should include a published informational admissions page and an admission notice;
- public search should use the same compact public header as the rest of the website;
- sitemap and SEO status should include contact and the admissions shortcut when the admissions page is published;
- no GET/read endpoint should seed or mutate tenant data.

Targeted backend validation for this phase:

```cmd
docker compose run --rm api python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Frontend validation:

```cmd
docker compose run --rm web npm run typecheck
```

Use API/web logs only to diagnose local failures:

```cmd
docker compose logs --tail=100 api
docker compose logs --tail=100 web
```

## L5 Part 2 — Local bug-fix closeout checks

This closeout keeps the project local-first. It does not resume deployment/provider work and does not expand ERP modules.

After applying the L5 Part 2 patch, re-run the L5 Part 1 smoke commands and additionally check:

- `FRONTEND_BASE_URL` defaults to `http://localhost:3000` when `.env` is missing or incomplete.
- Public sitemap and robots output should use `http://localhost:3000/{tenantSlug}` in local mode, not port `3001`.
- Public header links for Contact, Admissions, UGC Disclosures, Notices, Documents, Gallery and Search should resolve to the current tenant slug even if old local navigation records contain `#contact`, `/contact`, `/{oldSlug}/contact`, `/pages/admissions` or similar stale internal routes.
- Public search should not create a visitor-facing error page when a stale or invalid `source_type` query parameter is present; it should fall back to all public sources.
- The homepage public-site-unavailable helper should show Docker-first local recovery commands.

Useful direct checks:

```cmd
curl http://localhost:3000/demo/sitemap.xml
curl http://localhost:3000/demo/robots.txt
curl "http://localhost:3000/demo/search?q=Demo&source_type=invalid"
```

Expected behavior: the sitemap contains `http://localhost:3000/demo`, robots points to the same sitemap, and invalid search filters render the public search page instead of a 400/500 page.


## L5 Part 3 — final local acceptance hardening

After L5 Part 3, also use `docs/LOCAL_ACCEPTANCE_CHECKLIST.md` for the end-to-end local acceptance pass. In particular, verify that public navigation, homepage quick links and footer links entered as `/pages/about`, `pages/about`, `/contact`, `contact`, `/admissions`, or `admissions` are rendered under the active tenant slug and do not open root-level 404 routes.

## L5 Part 4 — focused public-site browser smoke

After L5 Part 4, the public browser smoke test is stricter. The shared Playwright navigation helper now treats any 4xx or 5xx response as a failure for intended local public routes. This prevents a hidden 404 from passing merely because the server did not crash.

Run after seeding the demo tenant and starting `api` + `web`:

```cmd
docker compose run --rm web npm run e2e:public-site
```

If Playwright reports that browser binaries are missing, install Chromium once and rerun the smoke:

```cmd
docker compose run --rm web npm run e2e:install
docker compose run --rm web npm run e2e:public-site
```

The smoke covers:

```text
/demo
/demo/pages
/demo/pages/about
/demo/admissions
/demo/notices
/demo/documents
/demo/gallery
/demo/contact
/demo/disclosures
/demo/search?q=admission
/demo/search?q=admission&source_type=invalid
/demo/robots.txt
/demo/sitemap.xml
```

It also checks that the public header exposes core visitor links under the active tenant slug.

## L6 institution feature access and login code local check

After L6 Part 1, platform onboarding includes an institution access code and feature selection. For a newly onboarded institution, use the exact access code entered by the platform super admin when signing in as the master admin.

Run targeted checks:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_feature_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.tenant_isolation.test_tenant_onboarding tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual check:

1. Login as platform super admin.
2. Open `/dashboard/platform/tenants`.
3. Select institution type.
4. Select allowed website-builder features.
5. Enter an institution access code.
6. Create the institution.
7. Logout.
8. Login as the institution master admin with email, password and the same institution access code.
9. Confirm future ERP modules remain disabled/future-labelled.

Do not use this step to enable full Admissions ERP, Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance, Inventory, Payments or other out-of-scope workflows.

## L6 demo blueprint catalog checks

After applying L6 Part 2 or later, validate that the complete sample website blueprint catalog is available and still within the local HEI Website Builder scope:

```cmd
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprints --settings=config.settings.test -v 2 --keepdb
```

These checks are read-only. They do not create tenant data or generate sample websites. Sample website generation begins in L6 Part 3.


## L6 Part 3 — Apply a complete sample website blueprint locally

After `seed_platform`, `migrate`, and tenant creation, preview the generated sample-site plan:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --format markdown
```

Apply the sample to the tenant as editable public website content:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --apply --format markdown
```

Then rebuild/start web services and check the public routes:

```cmd
docker compose up -d --build api web
docker compose run --rm web npm run e2e:public-site
```

This command is explicit and write-side only. Do not call the generator from GET/read endpoints.

## L6 Part 4 — Start Website sample-vs-blank local test

After applying the L6 Part 4 source, run:

```cmd
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py test tests.local_access.test_l6_setup_wizard_sample_choice --settings=config.settings.test -v 2 --keepdb
```

Manual check:

1. Login as a tenant master admin.
2. Open `/dashboard/website/setup`.
3. Select **Edit a complete sample website**.
4. Select a demo blueprint.
5. Preview and confirm sample pages/documents/gallery/contact/disclosure counts are shown.
6. Apply and open the public site.
7. Repeat with **Create my own website** to confirm the older custom wizard remains usable.


## L6 Part 5 sample website guidance check

After applying a complete sample website through Start Website, run this read-only local check to confirm whether generated sample content still needs replacement:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo
```

Use `--fail-on-open-sample` in local acceptance scripts when you want the command to fail until sample page/document/gallery markers have been reviewed or replaced.

## L6 Part 6 — Sample content review/replace workflow

After generating a sample website through Start Website, verify that sample markers can be cleared either by editing the generated items or by explicitly marking sample groups reviewed.

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --apply --format markdown
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group pages --apply
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group homepage_sections --apply
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group documents --apply
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group gallery --apply
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --fail-on-open-sample
```

Dashboard route to verify:

```text
http://localhost:3000/dashboard/website
```

The sample-content card should allow marking open groups reviewed. This remains a write-side action; public GET routes and reporting endpoints must remain read-only.

## L6 Part 7 institution-type sample website acceptance smoke

After L6 Part 7, local QA can generate a complete sample website for every supported HEI institution type and run browser smoke across all of them.

Preview without writing:

```bash
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --format json
```

Generate the sample websites:

```bash
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

Start services and run browser smoke:

```bash
docker compose up -d --build api web
docker compose run --rm web npm run e2e:sample-sites
```

Default sample tenant slugs:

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

Detailed checklist: `docs/INSTITUTION_TYPE_SAMPLE_ACCEPTANCE_SMOKE.md`.

## L6 Part 8 — Local closeout and handoff

After L6 Part 8, use the consolidated local acceptance script to verify the institution-type access and complete sample website workflow.

Git Bash / WSL / macOS / Linux:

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

Optional browser smoke:

```bash
RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l6_acceptance.sh
```

Install Playwright browsers if needed:

```bash
INSTALL_PLAYWRIGHT=1 RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l6_acceptance.sh
```

Detailed closeout document: `docs/L6_LOCAL_CLOSEOUT_AND_HANDOFF.md`.

## L7 local pilot-readiness check

After L6 sample-site setup, use the read-only local pilot-readiness report to confirm the demo is ready to show:

```cmd
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown
```

Fail on blockers:

```cmd
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
```

Consolidated Git Bash/WSL command:

```bash
bash infra/scripts/local_l7_pilot_readiness.sh
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l7_pilot_readiness.ps1
```

With browser smoke:

```bash
RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l7_pilot_readiness.sh
```

This remains local-first and website-builder-only. It does not create or validate applicant accounts, admission workflow, payment, counselling or ERP modules.

---

## L7 Part 2 — Platform UI pilot-readiness page

After the L7 Part 1 readiness command is available, the same report is visible to a platform super-admin in the local dashboard.

Start the local stack and prepare sample sites:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose up -d --build api web
```

Open:

```text
http://localhost:3000/dashboard/platform/pilot-readiness
```

The page is read-only and platform-only. It shows blockers, sample-site status and the commands needed for a local pilot walkthrough. It must not create sample tenants or mutate content by reading the page.

API check:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l7_local_pilot_readiness --settings=config.settings.test -v 2 --keepdb
```

Frontend check:

```cmd
docker compose run --rm web npm run typecheck
```


## L7 Part 3 — local pilot walkthrough package

After L7 Part 1 and L7 Part 2 checks are clear, use this route for a guided local demonstration:

```text
http://localhost:3000/dashboard/platform/pilot-walkthrough
```

The page is platform-only and summarizes the operator script, superadmin onboarding demo, institution master-admin demo, sample-content review steps and public sample-site route sheet.

Recommended pre-demo commands from `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Optional browser smoke:

```cmd
docker compose run --rm web npm run e2e:sample-sites
```

Detailed demo script: `docs/LOCAL_PILOT_WALKTHROUGH_PACKAGE.md`.


## L7 Part 4 — local pilot feedback capture

After running pilot readiness and opening the walkthrough, use the feedback page to record local pilot observations:

```text
http://localhost:3000/dashboard/platform/pilot-feedback
```

The feedback page stores notes in browser local storage only. It does not create backend records and does not change tenant data. Export markdown or JSON after the walkthrough and use that file as the source for the next local-polish patch.

Useful shortcut:

```bash
make local-pilot-feedback
```


## L8 Part 3 sample completeness audit

Run this after generating sample sites and before sub-admin testing:

```cmd
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

This checks all sample website blueprints feature-by-feature and page-by-page, including page-type schema compatibility and internal public links.

## L8 Part 4 hierarchy correction checks

After applying the L8 Part 4 source, run:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

The platform onboarding screen now uses explicit category/subtype selection:
Research Institute; University/Central/State/Affiliating/Non-affiliating; College/Government/Autonomous/Private; Deemed University.

## L8 Part 5 — Sub-admin feature-aware access

After applying hierarchy and sample-site migrations/checks, verify the no-code sub-admin layer:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
```

Recommended combined hierarchy check:

```cmd
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual UI route:

```text
http://localhost:3000/dashboard/users/sub-admins
```

Expected result: hidden platform features are shown as locked, templates/areas are filtered, and admissions/accreditation pages cannot be assigned unless the platform superuser enabled those features for the institution.

## PowerShell command sheet

For day-to-day Windows commands, use `LOCAL_POWERSHELL_COMMANDS.md` in the project root. The same content is also mirrored at `docs/LOCAL_POWERSHELL_COMMANDS.md`. A runnable helper script is available at `infra/scripts/local_start_and_test.ps1`.
