# L8 Part 3 — Sample Website Completeness Audit and Completion Context

## Source of truth

Started from:

`/mnt/data/saas_website_source_20260618_l8_part2_rich_sample_blueprints.zip`

## User direction

The user asked to re-check whether the complete sample websites are actually complete, examining features one by one and page by page, then complete any missing work before continuing sub-admin related work.

## What this part completed

This part performs a deeper sample-website completeness pass before sub-admin implementation.

### Findings fixed

A concrete hidden gap was found: some blueprint pages used blueprint-only page-type keys which did not match the actual website-builder editor page-type catalog. Examples included:

- `academic_programmes`
- `admission_information`
- `governance_bodies`
- `schools_departments_centres`
- `authorities`
- `iqac`
- `downloads`
- `research_development_cell`

These have now been aligned to actual editor page-type keys such as:

- `program_page`
- `admission_page`
- `committee_page`
- `department_page`
- `organogram_page`
- `iqac_page`
- `download_page`
- `research_page`

This matters because the institution admin must not merely see pages publicly; they must also be able to open and edit those sample pages cleanly in the page builder.

### Added page-schema compatibility helper

`apps/api/apps/website_config/demo_blueprints.py` now normalizes structured content for sample pages through `_schema_structured_content(...)`, so generated pages include useful schema fields for their page types.

Examples:

- `admission_page` gets session, admission link, dates, contact and public guidance fields.
- `committee_page` gets sample committee members/documents.
- `department_page` gets department/programme/faculty-list placeholders.
- `download_page` gets public document categories.
- `rti_page` gets PIO/FAA and RTI guidance placeholders.
- `student_service_page`, `library_page`, `central_facility_page`, `research_page`, `event_page`, `naac_page`, etc. get schema-compatible sample fields.

### Added additional sample pages

Every blueprint now includes these additional public website pages:

- `public-information-rti`
- `policies`
- `notices-circulars`
- `tenders-recruitment`
- `naac-nirf-aqar`

These are still public-information website pages only, not ERP/workflow modules.

### Added additional sample documents

Document placeholder coverage now includes RTI, anti-ragging/student safety, equal opportunity/accessibility, NAAC/AQAR, NIRF, library rules, MoUs, tender notice and recruitment/opportunity placeholders.

Every blueprint now has at least 21 public document placeholders.

### Added additional sample notices

Every blueprint now has at least 12 notices including RTI, anti-ragging/student safety, tender/recruitment and NAAC/NIRF/quality-data notices.

### Added completeness audit service and command

New read-only service:

`apps/api/apps/website_config/sample_completeness.py`

New management command:

```cmd
python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

JSON mode:

```cmd
python manage.py audit_demo_sample_websites --format json --fail-on-gaps
```

The audit checks:

- public route scope;
- homepage section depth;
- navigation, quick links and footer link depth;
- internal page-link resolution;
- required page slugs;
- known editor page-type keys;
- editor-schema readiness for every page;
- document placeholder depth;
- notice coverage;
- gallery depth and alt text;
- contact directory coverage;
- disclosure/document consistency;
- admissions information completeness;
- no ERP/admission-workflow forbidden terms.

### Added tests

New test file:

`apps/api/tests/local_access/test_l8_sample_website_completeness.py`

Existing blueprint tests were strengthened to expect:

- at least 20 pages;
- at least 20 documents;
- at least 12 notices;
- new required pages.

### E2E route coverage expanded

`apps/web/e2e/institution-type-sample-sites.smoke.spec.ts` now checks additional sample pages:

- `/pages/public-information-rti`
- `/pages/policies`
- `/pages/notices-circulars`
- `/pages/tenders-recruitment`
- `/pages/naac-nirf-aqar`

## Scope preserved

Still not included:

- applicant accounts;
- full admission workflow;
- merit list;
- verification;
- payment;
- counselling;
- Student ERP;
- Faculty ERP;
- LMS;
- Hostel workflow;
- Library transaction management;
- Exam Management;
- Attendance;
- Placement workflow;
- Alumni portal;
- Grievance workflow;
- Inventory workflow.

Admissions remains public information only.

## Validation performed in sandbox

Passed:

```cmd
python3 -m py_compile apps/api/apps/website_config/demo_blueprints.py apps/api/apps/website_config/sample_completeness.py apps/api/apps/website_config/management/commands/audit_demo_sample_websites.py apps/api/tests/local_access/test_l8_sample_website_completeness.py apps/api/tests/local_access/test_l6_demo_blueprints.py
python3 -m compileall apps/api/apps/website_config apps/api/tests/local_access -q
PYTHONPATH=apps/api python3 - <<'PY'
from apps.website_config.demo_blueprints import DEMO_WEBSITE_BLUEPRINTS, validate_demo_blueprint_catalog, DEMO_KNOWN_PAGE_TYPE_KEYS
assert validate_demo_blueprint_catalog() == []
for key,b in DEMO_WEBSITE_BLUEPRINTS.items():
    assert len(b.pages) >= (23 if 'research' in {p.slug for p in b.pages} else 20), key
    assert len(b.documents) >= 20, key
    assert len(b.notices) >= 12, key
    assert {p.page_type_key for p in b.pages}.issubset(set(DEMO_KNOWN_PAGE_TYPE_KEYS)), key
print('data-only blueprint audit ok', len(DEMO_WEBSITE_BLUEPRINTS))
PY
cd apps/web && ./node_modules/.bin/tsc --noEmit --pretty false
cd apps/web && npm run e2e:sample-sites -- --list
git diff --check
```

Not run in sandbox:

- Django `manage.py` command/test execution, because Django is not installed in the sandbox runtime.
- Docker/browser E2E execution, because Docker services are not available inside the sandbox.

## Local commands to run

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Targeted backend tests:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l8_sample_website_completeness --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprints tests.local_access.test_l6_institution_type_sample_sites --settings=config.settings.test -v 2 --keepdb
```

Optional browser smoke:

```cmd
docker compose run --rm web npm run e2e:sample-sites
```

## Next recommended phase

L8 Part 4 should now address sub-admin hierarchy properly:

1. Make sub-admin access templates feature-aware.
2. Ensure institute admin can only assign sub-admin access inside features selected by platform superuser.
3. Ensure page-selection assignment is clear: selected page editor can access only selected pages.
4. Ensure disabled features/pages do not appear as assignable sub-admin areas.
5. Add API/UI tests for:
   - tenant with only ADMISSIONS informational feature;
   - tenant with ADMISSIONS + ACCREDITATION;
   - tenant with COMMUNICATION_GATEWAY;
   - selected-page sub-admin restrictions;
   - no platform/ERP/payment/exam/admission-workflow permissions from sub-admin presets.
