# L8 Part 5 Context — Sub-admin feature-aware access assignment

## Source base

Started from:

`saas_website_source_20260618_l8_part4_hierarchy_correction_sample_recheck.zip`

## Goal

Correct the sub-admin assignment layer so an institute admin can create sub-admins only for pages/areas enabled by the platform superuser's institution subtype and feature selection.

## Implemented

- Made sub-admin catalog tenant-feature-aware.
- Added disabled-area reporting for locked platform features.
- Added optional area requirements:
  - `admissions_information` requires `ADMISSIONS`.
  - `compliance` requires `ACCREDITATION`.
  - `communication_gateway` requires `COMMUNICATION_GATEWAY`.
- Updated backend normalization to reject unavailable area keys.
- Added backend page-assignment filtering:
  - admission/prospectus pages require `ADMISSIONS`;
  - IQAC/NAAC/NIRF/AQAR/accreditation pages require `ACCREDITATION`.
- Updated managed-role permission generation to filter unavailable areas and avoid compliance publishing if accreditation is not selected.
- Updated sub-admin UI to show selected feature codes, disabled areas and feature notes.
- Updated frontend page picker to hide pages tied to disabled features.
- Added regression tests in `test_l8_subadmin_feature_aware_access.py`.
- Rechecked sample blueprint catalog data directly; no blueprint validation problems found.

## Scope preserved

- No full admissions workflow.
- No applicant accounts.
- No merit list, verification, payment or counselling.
- No Student ERP, Faculty ERP, LMS, Hostel workflow, Library transaction workflow, Exam Management, Attendance, Placement workflow, Alumni portal, Grievance workflow or Inventory workflow.
- Admissions remains public information only.

## Validation run in sandbox

- `python3 -m compileall apps/api/apps/accounts apps/api/tests/local_access -q`
- data-only demo blueprint validation: 13 blueprints, no problems.
- `cd apps/web && npm install --prefer-offline --no-audit --no-fund`
- `cd apps/web && ./node_modules/.bin/tsc --noEmit --pretty false`
- `cd apps/web && npm run e2e:dashboard -- --list`
- `cd apps/web && npm run e2e:sample-sites -- --list`

## Not run in sandbox

- Django tests/commands, because Django is not installed in the sandbox runtime.
- Actual Docker/browser execution, because Docker services are unavailable inside the sandbox.

## Local commands

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py test tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Manual route:

`http://localhost:3000/dashboard/users/sub-admins`

## Next recommended phase

L8 Part 6 — sub-admin page/object enforcement pass across editor endpoints. The current part filters catalog and assignment. Next should ensure every website editor endpoint consistently enforces assigned page/department scope at runtime.
