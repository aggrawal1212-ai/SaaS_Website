# L6 Part 3 — Demo Blueprint Generator Service and Command

Date: 2026-06-17
Base source: `saas_website_source_20260617_l6_part2_demo_blueprint_catalog.zip`

## Scope completed

Implemented the write-side generator foundation that converts the L6 source-controlled demo blueprint catalog into ordinary editable tenant website content.

This phase added:

1. `apps.website_config.demo_blueprint_generator.apply_demo_blueprint_to_tenant(...)`.
2. Management command `python manage.py apply_demo_blueprint`.
3. Dry-run default for safe preview.
4. Explicit `--apply` flag for database/file writes.
5. Optional `--force-update-existing` flag for refreshing matching sample records.
6. Optional `--use-blueprint-identity` flag for platform showcase tenants.
7. Generated content areas:
   - website config metadata;
   - homepage sections;
   - navigation and nested navigation items;
   - homepage quick links;
   - footer columns and links;
   - published public pages;
   - published notices;
   - public document placeholder files;
   - gallery albums and generated SVG placeholder images;
   - public contact directory entries;
   - informational admissions page structured content;
   - selected published UGC disclosure examples where checklist rows exist.
8. Added regression tests for dry-run, generated content coverage and idempotence.
9. Added generator documentation and local testing guide notes.

## Explicitly preserved scope

No ERP expansion was added.

The generator does **not** create:

- applicant accounts;
- admission application workflow;
- merit list workflow;
- verification workflow;
- fee/payment workflow;
- counselling workflow;
- Student ERP;
- Faculty ERP;
- LMS;
- Hostel;
- Library;
- Exam Management;
- Attendance;
- Placement;
- Alumni portal;
- Grievance workflow;
- Inventory.

Admissions remains informational only: public page content, external link, dates, notices, brochure/document placeholders and contact details.

GET/read endpoints remain read-only. The generator is only exposed through an explicit management command in this phase.

## Changed files

```text
L6_PART3_DEMO_BLUEPRINT_GENERATOR_CONTEXT.md
apps/api/apps/website_config/demo_blueprint_generator.py
apps/api/apps/website_config/management/commands/apply_demo_blueprint.py
apps/api/tests/local_access/test_l6_demo_blueprint_generator.py
docs/DEMO_BLUEPRINT_GENERATOR.md
docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md
docs/LOCAL_TESTING_GUIDE.md
```

## Validation performed in sandbox

Passed:

```text
python -m py_compile apps/api/apps/website_config/demo_blueprint_generator.py apps/api/apps/website_config/management/commands/apply_demo_blueprint.py apps/api/tests/local_access/test_l6_demo_blueprint_generator.py
python -m compileall apps/api/apps/website_config apps/api/tests/local_access -q
```

Attempted but not run successfully in sandbox:

```text
python manage.py check --settings=config.settings.local_sqlite
```

Reason: Django is not installed in the sandbox Python runtime.

Docker/browser checks were not run because Docker is unavailable inside the sandbox.

## Local commands to run

From `D:\SaaS_Website` after extracting the latest full source ZIP:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
```

Preview a blueprint application without writing sample content:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --format markdown
```

Apply the recommended blueprint to the demo tenant:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --apply --format markdown
```

Apply a specific blueprint:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --blueprint state_university_complete_demo --apply --format markdown
```

Targeted backend tests:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprint_generator --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprints tests.local_access.test_l6_institution_feature_access --settings=config.settings.test -v 2 --keepdb
```

Frontend/public smoke after applying a sample:

```cmd
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run e2e:public-site
```

## Manual verification routes

After applying to `demo`, open:

```text
http://localhost:3000/demo
http://localhost:3000/demo/pages/about
http://localhost:3000/demo/admissions
http://localhost:3000/demo/notices
http://localhost:3000/demo/documents
http://localhost:3000/demo/gallery
http://localhost:3000/demo/contact
http://localhost:3000/demo/disclosures
http://localhost:3000/demo/search?q=admissions
```

## Next phase

L6 Part 4 — Start Website sample-vs-blank choice.

Recommended scope:

1. Add Start Website wizard choice: “Edit complete sample website” vs “Create my own website”.
2. Surface recommended blueprint summary in the wizard catalog.
3. On apply, call the generator only from the POST apply path when the sample option is selected.
4. Keep current preset/starter behavior for blank/manual setup.
5. Add frontend UI for preview counts and clear warning that sample content is editable.
6. Add tests that GET catalog/preview remains read-only and POST apply creates sample content only when requested.
