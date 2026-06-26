# L6 Part 1 — Institution Feature Access and Login Code Context

Date: 2026-06-17  
Base source: `saas_website_source_20260617_l5_part4_browser_smoke_closeout.zip`

## Scope completed

This part starts the new L6 track requested by the user: super admin should select institution type, feature access and an institution login code during onboarding.

Implemented:

1. Added institution-type feature-profile foundation under `apps/api/apps/modules/access_profiles.py`.
2. Limited selectable onboarding features to local website-builder scope:
   - `ADMISSIONS` as informational admissions only;
   - `ACCREDITATION`;
   - `COMMUNICATION_GATEWAY` as public communication/contact readiness.
3. Explicitly kept ERP/future modules out of onboarding grants:
   - Payments;
   - Exam Management;
   - Student ERP;
   - Faculty ERP;
   - Attendance;
   - LMS;
   - Hostel;
   - Library;
   - Placement;
   - Alumni;
   - Grievance;
   - Inventory/Assets.
4. Added `TenantOnboardingProfile.selected_feature_codes`.
5. Added hashed institution login access code fields:
   - `login_access_code_required`;
   - `login_access_code_hash`.
6. Added migration `tenants.0006_onboarding_feature_access_code`.
7. Platform onboarding API now accepts:
   - `selected_feature_codes`;
   - `admin_access_code`;
   - `admin_access_code_required`.
8. Platform onboarding applies selected optional features to `TenantModule` rows.
9. Platform onboarding rejects future/out-of-scope modules such as `STUDENT_ERP` and `EXAM_MANAGEMENT`.
10. Tenant login now accepts `access_code` and requires it when the tenant onboarding profile requires a code.
11. Login access code is never returned by the API; only the hash is stored.
12. Frontend login now shows an Institution access code field.
13. Platform onboarding UI now shows feature checkboxes and access-code controls.
14. Added regression tests for onboarding feature access and access-code login.
15. Added detailed L6 phased plan in `docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md`.

## Important scope boundaries preserved

- No full admission workflow was added.
- No applicant accounts, merit list, verification, payment, counselling or admission ERP was added.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory feature was expanded.
- No deployment/provider/P13 work was resumed.
- Read/report endpoints were not converted into seed/mutation endpoints.

## Next phase

L6 Part 2 — Complete demo blueprint model and catalog.

Recommended next tasks:

1. Define data-only sample website blueprints per institution type.
2. Include complete realistic public website content skeletons:
   - About;
   - Administration;
   - Academics overview;
   - Departments/programmes public pages;
   - Admissions informational page;
   - Notices;
   - Documents;
   - Gallery;
   - Contact directory;
   - Disclosure examples;
   - Homepage sections;
   - Navigation/footer/quick links.
3. Keep all generated content editable by the master admin.
4. Do not generate ERP records beyond existing public website sample content.

## Local validation commands for this part

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_feature_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.tenant_isolation.test_tenant_onboarding tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```
