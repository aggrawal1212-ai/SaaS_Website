# L8 Part 4 — Hierarchy Correction and Sample Recheck Context

## Objective

The user reported that hierarchy was still incorrect. Required hierarchy:

- Superuser/developer creates institute admin login.
- Superuser selects institute type using a hierarchy:
  - Research Institute
  - University: Central / State / Affiliating / Non-affiliating
  - College: Government / Autonomous / Private
  - Deemed University
- Superuser selects features associated with the selected subtype.
- Superuser alone assigns the unique institution access code.
- Superuser can later edit institution subtype, feature access and access-code policy for any created institution.
- Institute admin sees only features allowed by the superuser.
- After correction, recheck complete realistic sample websites feature-by-feature and page-by-page.

## Implemented

- Reworked institution feature profiles into an explicit category/subtype hierarchy in `apps/api/apps/modules/access_profiles.py`.
- Added canonical institution subtype choices in `Tenant.InstitutionType`:
  - `research_institute`
  - `central_university`
  - `state_university`
  - `affiliating_university`
  - `non_affiliating_university`
  - `deemed_university`
  - `government_college`
  - `autonomous_college`
  - `private_college`
- Retained legacy aliases: `university`, `private_university`, `college`, `affiliated_college`, `other`.
- Added migration `tenants.0008_hierarchy_institution_type_choices`.
- Added platform-only edit endpoint:
  - `PATCH /api/v1/platform/tenants/<tenant_slug>/feature-access/`
- Added `PlatformTenantFeatureAccessUpdateSerializer`.
- Added `update_platform_tenant_feature_access(...)` write service.
- Updated platform onboarding UI to use category + subtype controls.
- Added inline “Edit access” panel for already-created institutions in the platform onboarding/handoff list.
- Updated sample websites to cover the canonical hierarchy:
  - `sample-research-institute`
  - `sample-central-university`
  - `sample-state-university`
  - `sample-affiliating-university`
  - `sample-non-affiliating-university`
  - `sample-deemed-university`
  - `sample-government-college`
  - `sample-autonomous-college`
  - `sample-private-college`
- Added canonical sample blueprints for central, state, affiliating, non-affiliating, government college and private college.
- Re-ran/extended source-level sample completeness coverage by ensuring all new canonical blueprints are in the catalog and E2E route list.
- Added tests for platform edit of subtype/features/access-code and invalid subtype feature rejection.

## Validation performed in sandbox

- `python3 -m py_compile` for changed backend/test files: passed.
- `python3 -m compileall apps/api/apps/modules apps/api/apps/tenants apps/api/apps/website_config apps/api/tests/local_access -q`: passed.
- Data-only hierarchy/blueprint validation with `PYTHONPATH=apps/api`: passed.
- Frontend TypeScript: passed.
- `npm run e2e:sample-sites -- --list`: passed.
- `npm run e2e:dashboard -- --list`: passed.

## Not run in sandbox

- Django manage.py tests/commands because Django is not installed in the sandbox runtime.
- Docker/browser execution because Docker is unavailable in the sandbox.

## Next recommended phase

L8 Part 5 — sub-admin feature-aware access assignment. This should allow institute admin to create sub-admins only within platform-enabled feature surfaces and selected website pages/sections.
