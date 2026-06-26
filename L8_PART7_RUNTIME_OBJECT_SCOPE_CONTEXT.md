# L8 Part 7 — Runtime Object-Scope Enforcement Context

## Source base

Started from `saas_website_source_20260618_l8_part6_dashboard_page_cleanup.zip`.

## Goal

Harden runtime API enforcement so sub-admins cannot edit or read objects outside their assigned scope after login. Also provide a single PowerShell command reference file for routine local startup/testing.

## Scope

Local-first website-builder scope only. No deployment/provider work and no ERP/admission workflow expansion.

## Implemented

- Added central runtime sub-admin object-scope helpers in `apps/api/apps/accounts/subadmin_access.py`.
- Selected-page sub-admins now receive no page queryset if they do not have an explicit no-code access profile.
- Added runtime filtering for public page management endpoints.
- Added runtime filtering for notice endpoints.
- Added runtime filtering for gallery album/image endpoints.
- Added runtime filtering for file/document endpoints through `_scoped_tenant_assets(...)`.
- Added runtime filtering for Website Builder media asset picker.
- Added disclosure item filtering for compliance sub-admins.
- Added file-asset scope validation in website reusable block linked assets.
- Added file-asset scope validation in notice and gallery serializers.
- Added disclosure document attachment scope validation.
- Added regression tests in `tests.local_access.test_l8_runtime_object_scope`.
- Added `LOCAL_POWERSHELL_COMMANDS.md` in project root and mirrored it at `docs/LOCAL_POWERSHELL_COMMANDS.md`.
- Added runnable helper script `infra/scripts/local_start_and_test.ps1`.

## Changed files

- `LOCAL_POWERSHELL_COMMANDS.md`
- `L8_PART7_RUNTIME_OBJECT_SCOPE_CONTEXT.md`
- `apps/api/apps/accounts/subadmin_access.py`
- `apps/api/apps/disclosures/views.py`
- `apps/api/apps/documents/views.py`
- `apps/api/apps/public_site/serializers.py`
- `apps/api/apps/public_site/views.py`
- `apps/api/apps/website_config/serializers.py`
- `apps/api/apps/website_config/views.py`
- `apps/api/tests/local_access/test_l8_runtime_object_scope.py`
- `docs/L8_RUNTIME_OBJECT_SCOPE_ENFORCEMENT.md`
- `docs/LOCAL_POWERSHELL_COMMANDS.md`
- `docs/LOCAL_TESTING_GUIDE.md`
- `infra/scripts/local_start_and_test.ps1`

## Validation performed in sandbox

- Python compile checks for changed backend/test files.
- Python compileall for affected backend modules.
- Frontend npm install.
- Frontend TypeScript check.
- Playwright dashboard test listing.
- Playwright sample-sites test listing.
- PowerShell command files were created and checked for non-empty content.

## Not run in sandbox

- Django manage.py tests: Django is not installed in this sandbox.
- Docker-based execution: Docker is unavailable in this sandbox.
- Actual browser E2E execution against running local services: requires local Docker.

## Next recommended phase

L8 Part 8 should be a local run feedback/fix pass after running the PowerShell command sheet locally. Focus should be actual UI/runtime issues observed on the laptop.
