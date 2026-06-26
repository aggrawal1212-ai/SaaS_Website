# L6 Part 5 — Sample Website Editor Guidance and Acceptance Checks

Date: 2026-06-17  
Base source: `saas_website_source_20260617_l6_part4_start_website_sample_choice.zip`

## Scope completed

This phase adds post-apply guidance for tenants that choose **Edit a complete sample website** in Start Website.

Implemented:

1. Added `WebsiteConfig.sample_content_metadata` to store sample-site origin metadata.
2. Updated the demo blueprint generator to mark generated sample records where safe metadata already exists:
   - public pages via `structured_content.sample_content_status`;
   - homepage sections via `content.sample_content_status`;
   - document placeholders via `FileAsset.metadata.sample_content_status`;
   - gallery placeholder images via `FileAsset.metadata.sample_content_status`;
   - generated navigation via admin-only permission metadata.
3. Added read-only sample guidance service:
   - `sample_website_guidance(tenant)`;
   - `sample_website_acceptance(tenant)`.
4. Start Website catalog now includes `sample_content_guidance` without mutating on GET.
5. Website overview and publish readiness now include sample-content guidance.
6. Publication readiness includes a warning criterion: `sample_content_replaced`.
7. Master admin UI now shows a sample-content review card on:
   - `/dashboard/website/setup`;
   - `/dashboard/website`.
8. Added local read-only acceptance command:
   - `python manage.py check_sample_website_acceptance --tenant <slug>`.
9. Added regression test coverage for sample guidance metadata and acceptance command behavior.
10. Added `docs/SAMPLE_WEBSITE_EDITOR_GUIDANCE.md`.

## Scope preserved

No ERP/admission workflow was added. This phase does not create applicant accounts, admission forms, merit lists, verification, payment, counselling, student ERP, faculty ERP, LMS, hostel, library, exam management, attendance, placement, alumni, grievance or inventory modules.

No GET/read endpoint writes or seeds data.

No deployment/provider/P13 work was resumed.

## New local commands

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo
```

Fail if open sample markers remain:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --fail-on-open-sample
```

JSON output:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --format json
```

## Validation performed in sandbox

Passed:

```text
python -m py_compile apps/api/apps/website_config/models.py apps/api/apps/website_config/demo_blueprint_generator.py apps/api/apps/website_config/sample_guidance.py apps/api/apps/website_config/management/commands/check_sample_website_acceptance.py apps/api/tests/local_access/test_l6_sample_guidance.py apps/api/apps/website_config/setup_wizard.py apps/api/apps/website_config/services.py
python -m compileall apps/api/apps/website_config apps/api/tests/local_access -q
cd apps/web && npm ci --prefer-offline --no-audit --no-fund
cd apps/web && npm run typecheck -- --pretty false
git diff --check
```

Not run in sandbox:

```text
Django manage.py check/migrations/tests — Django is not installed in this sandbox runtime.
Docker/browser checks — Docker is unavailable inside this sandbox.
```

## Local validation to run

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.local_access.test_l6_sample_guidance --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_setup_wizard_sample_choice tests.local_access.test_l6_demo_blueprint_generator tests.local_access.test_l6_demo_blueprints --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual check:

1. Login as tenant master admin.
2. Open `/dashboard/website/setup`.
3. Choose **Edit a complete sample website**.
4. Preview and apply.
5. Confirm the sample-content guidance card appears.
6. Open `/dashboard/website` and confirm the same guidance appears.
7. Run the acceptance command for the tenant.

## Next phase

Recommended next phase: **L6 Part 6 — Sample content review/replace workflow closeout**.

Suggested focus:

1. Add explicit “mark reviewed/replaced” actions for sample pages/documents/gallery placeholders where appropriate.
2. Improve page/document/gallery editors so replacing sample content clears the sample marker safely.
3. Add final browser smoke for sample-site apply plus guidance visibility.
4. Keep read/report endpoints read-only.
5. Continue to avoid full ERP/admission workflow expansion.
