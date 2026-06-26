# L6 Part 4 — Start Website Sample-vs-Blank Choice Context

Date: 2026-06-17  
Base source: `saas_website_source_20260617_l6_part3_demo_blueprint_generator.zip`

## Scope completed

This patch wires the L6 demo blueprint generator into the Start Website wizard as an explicit master-admin choice.

Implemented:

1. Added Start Website starter modes:
   - `sample`: **Edit a complete sample website**;
   - `blank`: **Create my own website**.
2. Added demo blueprint catalog data to the Start Website catalog payload.
3. Added recommended demo blueprint data to the Start Website catalog payload based on institution type.
4. Added `starter_mode` and `demo_blueprint_key` to Start Website preview/apply payload validation.
5. Start Website preview now reports sample blueprint counts without writing records.
6. Start Website apply now calls `apply_demo_blueprint_to_tenant(...)` only for explicit sample mode POST requests.
7. Sample mode generates ordinary editable public website content for the tenant.
8. Blank/custom mode preserves the earlier wizard behavior: design preset + selected features + selected homepage sections.
9. Frontend wizard now lets the master admin choose:
   - edit complete sample website; or
   - create own website.
10. Frontend wizard shows sample blueprint counts before preview/apply.
11. Frontend apply result shows sample-created page/menu/document/gallery counts when sample mode is used.
12. Added backend tests for catalog payload, read-only sample preview, sample apply, and invalid sample blueprint rejection.
13. Fixed demo blueprint rendering identity so `{tenantSlug}` placeholders can render with the tenant slug.

## Explicitly preserved

- No GET/read endpoint writes or seeding.
- No deployment/provider/P13 work.
- No full Admission ERP.
- No applicant accounts.
- No admission form workflow.
- No merit list, verification, payment or counselling workflow.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion.

## Changed files

```text
L6_PART4_START_WEBSITE_SAMPLE_CHOICE_CONTEXT.md
apps/api/apps/website_config/demo_blueprint_generator.py
apps/api/apps/website_config/setup_wizard.py
apps/api/apps/website_config/views.py
apps/api/tests/local_access/test_l6_setup_wizard_sample_choice.py
apps/web/src/app/dashboard/website/setup/setup-wizard-client.tsx
apps/web/src/lib/website-admin.ts
docs/DEMO_BLUEPRINT_GENERATOR.md
docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md
docs/LOCAL_TESTING_GUIDE.md
```

## Validation performed in sandbox

- `python -m compileall apps/api/apps/website_config apps/api/tests/local_access -q`
- Direct blueprint catalog validation using `PYTHONPATH=apps/api`.
- `cd apps/web && npm ci --prefer-offline --no-audit --no-fund`
- `cd apps/web && npm run typecheck -- --pretty false`

## Validation not run in sandbox

- Django `manage.py check`, migrations and tests were not run because Django is not installed in this sandbox.
- Docker/browser checks were not run because Docker is unavailable inside this sandbox.

## Local commands to run

From `D:\SaaS_Website` after extracting the full latest ZIP:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose up -d --build api web
docker compose ps
```

Targeted tests:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.local_access.test_l6_setup_wizard_sample_choice --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprint_generator tests.local_access.test_l6_demo_blueprints tests.local_access.test_l6_institution_feature_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual flow:

1. Login as platform super admin.
2. Create or use an institution with institution type and feature access configured.
3. Login as institution master admin with email, password and access code if required.
4. Open `/dashboard/website/setup`.
5. Choose **Edit a complete sample website**.
6. Select the relevant demo blueprint.
7. Preview.
8. Apply.
9. Open public preview and verify pages, notices, documents, gallery, admissions, contact and disclosures.
10. Repeat with **Create my own website** to confirm the old custom/blank flow still works.

## Next suggested phase

L6 Part 5 — Sample website post-apply editor guidance and acceptance checks.

Recommended focus:

1. Add a dashboard notice/checklist that clearly tells master admins which sample items must be edited before launch.
2. Add readiness checks that flag unedited sample placeholder content.
3. Add public/admin browser smoke checks for a tenant generated through sample mode.
4. Keep all sample content editable, not hidden or special-case.
