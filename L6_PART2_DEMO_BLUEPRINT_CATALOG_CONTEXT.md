# L6 Part 2 — Demo Blueprint Catalog Context

Date: 2026-06-17  
Base source: `saas_website_source_20260617_l6_part1_institution_feature_access.zip`

## Scope completed

This part implements the data/catalog foundation for the user's requested complete sample websites. It does not generate tenant records yet.

Implemented:

1. Added source-controlled demo website blueprint catalog at:
   - `apps/api/apps/website_config/demo_blueprints.py`
2. Added complete sample website blueprints for:
   - state/public university;
   - private university;
   - deemed university;
   - autonomous college;
   - affiliated college;
   - standard college;
   - general HEI/other.
3. Each blueprint contains data for:
   - homepage sections;
   - public navigation;
   - quick links;
   - footer columns and links;
   - public pages;
   - notices;
   - public document placeholders;
   - gallery albums and image metadata;
   - contact directory entries;
   - disclosure examples;
   - informational admissions content;
   - master-admin editing guidance.
4. Added read-only helper functions:
   - `demo_blueprint_catalog_payload()`;
   - `get_demo_blueprint()`;
   - `recommended_demo_blueprint_key()`;
   - `validate_demo_blueprint_catalog()`.
5. Added management command:
   - `python manage.py list_demo_blueprints --validate`
6. Updated institution feature profile payloads to include the recommended demo blueprint summary.
7. Added regression tests under:
   - `apps/api/tests/local_access/test_l6_demo_blueprints.py`
8. Added documentation:
   - `docs/DEMO_WEBSITE_BLUEPRINT_CATALOG.md`
   - updated `docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md`
   - updated `docs/LOCAL_TESTING_GUIDE.md`

## Scope boundaries preserved

- No tenant database generation was added in this part.
- No GET/read endpoint was converted into a seeding/mutation endpoint.
- No deployment/provider/P13 work was resumed.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance, Inventory or payment workflow was expanded.
- Admissions remains informational only: external admission link, dates, notices, brochure/fee document placeholders, instructions and contact details.

## Validation performed in sandbox

Passed:

```text
python -m compileall apps/api/apps/website_config/demo_blueprints.py apps/api/apps/website_config/management/commands/list_demo_blueprints.py apps/api/apps/modules/access_profiles.py apps/api/tests/local_access/test_l6_demo_blueprints.py
PYTHONPATH=apps/api python -c "from apps.website_config.demo_blueprints import validate_demo_blueprint_catalog; assert validate_demo_blueprint_catalog() == []"
```

Not run in sandbox:

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test tests.local_access.test_l6_demo_blueprints
Docker/browser smoke checks
```

Reason: Django and Docker are not available in this sandbox runtime.

## Local commands to run

From `D:\SaaS_Website` after extracting the full latest ZIP:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprints --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_feature_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

## Next phase

L6 Part 3 — Demo blueprint generator service and command.

Recommended next tasks:

1. Add a service to apply one selected demo blueprint to a tenant.
2. Generate ordinary editable tenant content records from the blueprint.
3. Support dry-run output with record counts.
4. Support safe force/update behavior without duplicating content.
5. Add a management command such as:
   - `python manage.py apply_demo_blueprint --tenant demo --blueprint state_university_complete_demo --dry-run`
6. Keep the generator out of GET endpoints.
7. Keep generated admissions content informational only.
