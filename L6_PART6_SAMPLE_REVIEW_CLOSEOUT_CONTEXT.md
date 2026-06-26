# L6 Part 6 — Sample Content Review/Replace Workflow Closeout

Date: 2026-06-18  
Base source: `saas_website_source_20260617_l6_part5_sample_editor_guidance.zip`

## Scope completed

This phase closes the post-sample-site workflow introduced in L6 Part 5. The goal is to let tenant master admins clear generated sample-content markers after they have edited, replaced or explicitly reviewed the generated public website content.

Implemented:

1. Added write-side sample review helpers in `apps/api/apps/website_config/sample_guidance.py`:
   - `mark_public_page_sample_reviewed(...)`
   - `mark_homepage_section_sample_reviewed(...)`
   - `mark_file_asset_sample_reviewed(...)`
   - `mark_sample_content_group_reviewed(...)`
   - `refresh_sample_content_metadata_status(...)`
2. Existing edit paths now clear sample markers automatically:
   - website structured page edits;
   - public-content page edits;
   - homepage section edits;
   - document metadata/governance updates;
   - document/file replacement;
   - gallery image caption/order edits;
   - gallery placeholder file replacement through file replacement.
3. Added explicit POST endpoint:
   - `POST /api/v1/website/sample-content/review/`
4. Added dashboard UI action buttons on `/dashboard/website`:
   - mark one sample group reviewed;
   - mark all tracked sample groups reviewed.
5. Added local command:
   - `python manage.py mark_sample_content_reviewed --tenant <slug> --group <group>`
   - dry-run unless `--apply` is provided.
6. Added tests to cover:
   - page marker clearing;
   - full group review clearing;
   - dry-run/apply behavior of the local command.
7. Added docs:
   - `docs/SAMPLE_CONTENT_REVIEW_WORKFLOW.md`
   - updates to `docs/LOCAL_TESTING_GUIDE.md`
   - updates to `docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md`

## Important design boundaries

- No GET/read endpoint seeds or mutates data.
- Review clearing happens only through existing write paths or the explicit POST/management command.
- No full Admission ERP was added.
- No applicant accounts, admission workflow, merit list, verification, payment or counselling was added.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion was added.
- No deployment/provider/P13 work was resumed.

## Changed files

```text
L6_PART6_SAMPLE_REVIEW_CLOSEOUT_CONTEXT.md
apps/api/apps/documents/views.py
apps/api/apps/public_site/views.py
apps/api/apps/website_config/management/commands/mark_sample_content_reviewed.py
apps/api/apps/website_config/sample_guidance.py
apps/api/apps/website_config/urls.py
apps/api/apps/website_config/views.py
apps/api/tests/local_access/test_l6_sample_guidance.py
apps/web/src/app/dashboard/website/website-builder-client.tsx
apps/web/src/lib/website-admin.ts
docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md
docs/LOCAL_TESTING_GUIDE.md
docs/SAMPLE_CONTENT_REVIEW_WORKFLOW.md
```

## Validation performed in sandbox

Passed:

```text
python -m py_compile apps/api/apps/website_config/sample_guidance.py
python -m py_compile apps/api/apps/website_config/views.py apps/api/apps/website_config/urls.py
python -m py_compile apps/api/apps/public_site/views.py apps/api/apps/documents/views.py
python -m py_compile apps/api/apps/website_config/management/commands/mark_sample_content_reviewed.py
python -m py_compile apps/api/tests/local_access/test_l6_sample_guidance.py
python -m compileall apps/api/apps/website_config apps/api/apps/public_site apps/api/apps/documents apps/api/tests/local_access -q
cd apps/web && npm ci --prefer-offline --no-audit --no-fund
cd apps/web && npm run typecheck -- --pretty false
```

Not run in sandbox:

```text
Django manage.py check/migrations/tests — Django is not installed in this sandbox runtime.
Docker/browser checks — Docker is unavailable inside this sandbox.
```

## Exact local commands

From `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
docker compose ps
```

Targeted backend/frontend checks:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.local_access.test_l6_sample_guidance --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_setup_wizard_sample_choice tests.local_access.test_l6_demo_blueprint_generator tests.local_access.test_l6_demo_blueprints --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual sample-review flow:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --apply --format markdown
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group all
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group all --apply
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --fail-on-open-sample
```

Dashboard route:

```text
http://localhost:3000/dashboard/website
```

Expected result: the sample-content warning card shows open markers after sample generation, then the “Mark reviewed” / “Mark all reviewed” actions clear tracked open markers after explicit admin action.

## Next recommended phase

L6 Part 7 — Institution-type sample acceptance browser smoke.

Suggested scope:

1. Add/extend Playwright/local browser smoke to generate/apply a complete sample website and verify public routes.
2. Verify sample review endpoint/button flow in the browser when local Docker services are running.
3. Add acceptance checklist per institution type.
4. Keep this local-first only; do not resume deployment/provider/P13 work.
