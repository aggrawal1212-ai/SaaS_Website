# L6 Part 7 — Institution-Type Sample Acceptance Browser Smoke Context

Date: 2026-06-18
Base source: `saas_website_source_20260617_l6_part6_sample_review_closeout.zip`

## Scope completed

This phase adds a deterministic local acceptance path for the complete sample website experience across all supported HEI institution types.

Implemented:

1. Added local write-side service `apps/api/apps/website_config/sample_sites.py`.
2. Added local management command:
   - `python manage.py prepare_institution_type_sample_sites`
   - dry-run by default;
   - `--apply` required for writes;
   - `--only` supports institution type, sample slug or blueprint key;
   - `--format json` supported.
3. The command prepares these deterministic sample tenants:
   - `sample-state-university`
   - `sample-private-university`
   - `sample-deemed-university`
   - `sample-autonomous-college`
   - `sample-affiliated-college`
   - `sample-college`
   - `sample-general-hei`
4. Each sample tenant receives the matching complete demo blueprint as editable public website content.
5. Added Playwright browser smoke spec for institution-type sample sites:
   - homepage;
   - pages index;
   - about page;
   - academics page;
   - admissions detail and shortcut;
   - notices;
   - documents;
   - gallery;
   - contact;
   - disclosures;
   - search;
   - invalid search filter fallback;
   - robots.txt;
   - sitemap.xml;
   - tenant-scoped header links.
6. Added npm script:
   - `npm run e2e:sample-sites`
7. Added regression tests for dry-run/apply behavior of the sample-site preparation service and command.
8. Added docs:
   - `docs/INSTITUTION_TYPE_SAMPLE_ACCEPTANCE_SMOKE.md`
   - updates to `docs/LOCAL_TESTING_GUIDE.md`
   - updates to `docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md`

## Scope boundaries preserved

- No GET/read endpoint mutation.
- No deployment/provider/P13 work.
- No full Admission ERP.
- No applicant accounts, admission workflow, merit list, verification, payment or counselling.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion.
- `prepare_institution_type_sample_sites` is a local explicit write command; dry-run is default.

## Changed files

```text
L6_PART7_INSTITUTION_TYPE_SAMPLE_SMOKE_CONTEXT.md
apps/api/apps/website_config/sample_sites.py
apps/api/apps/website_config/management/commands/prepare_institution_type_sample_sites.py
apps/api/tests/local_access/test_l6_institution_type_sample_sites.py
apps/web/e2e/helpers/navigation.ts
apps/web/e2e/institution-type-sample-sites.smoke.spec.ts
apps/web/package.json
docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md
docs/INSTITUTION_TYPE_SAMPLE_ACCEPTANCE_SMOKE.md
docs/LOCAL_TESTING_GUIDE.md
```

## Validation performed in sandbox

Passed:

```text
python -m py_compile apps/api/apps/website_config/sample_sites.py apps/api/apps/website_config/management/commands/prepare_institution_type_sample_sites.py apps/api/tests/local_access/test_l6_institution_type_sample_sites.py
python -m compileall apps/api/apps/website_config apps/api/tests/local_access -q
cd apps/web && npm ci --prefer-offline --no-audit --no-fund
cd apps/web && npm run typecheck -- --pretty false
cd apps/web && npm run e2e:sample-sites -- --list
```

Not run in sandbox:

```text
Django manage.py check/migrations/tests — Django is not installed in this sandbox runtime.
Actual Playwright browser run against Docker services — Docker is unavailable inside this sandbox.
```

## Exact local commands

From `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
```

Preview all sample sites without writing:

```cmd
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --format json
```

Generate all sample websites:

```cmd
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

Run targeted checks:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_type_sample_sites --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_sample_guidance tests.local_access.test_l6_setup_wizard_sample_choice tests.local_access.test_l6_demo_blueprint_generator tests.local_access.test_l6_demo_blueprints --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Start local services and run browser smoke:

```cmd
docker compose up -d --build api web
docker compose run --rm web npm run e2e:sample-sites
```

If Playwright browsers are missing:

```cmd
docker compose run --rm web npm run e2e:install
docker compose run --rm web npm run e2e:sample-sites
```

## Next recommended phase

L6 Part 8 — L6 local closeout and handoff.

Suggested scope:

1. Consolidate L6 commands into the local acceptance checklist.
2. Verify docs and command order from platform onboarding through sample generation and review.
3. Add final L6 handoff/context file.
4. Stop before deployment/provider/P13 work unless local checks pass on the user's machine.
