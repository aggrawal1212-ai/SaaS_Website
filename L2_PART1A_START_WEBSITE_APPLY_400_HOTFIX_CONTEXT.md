# L2 Part 1A — Start Website Apply 400 Hotfix Context

Date: 2026-06-16
Base source ZIP: `saas_website_source_20260616_l2_part1_start_website.zip`

## Trigger

During local manual testing, clicking **Apply** in the Start Website wizard returned HTTP 400.

## Root Cause

The Start Website wizard presets referenced several feature keys that were not present in the actual `FEATURE_BY_KEY` academic feature catalog. The frontend initializes the wizard with the first preset's feature list, so the default Apply payload could include invalid feature keys and the backend correctly returned 400.

Invalid preset references included examples such as:

- `statutory_officers`
- `fee_structure`
- `scholarships_freeships`
- `hostels`
- `placement_career`
- `mou_collaborations`
- `research_projects`
- `sports_nss_ncc`

A second robustness issue was also fixed: if an older tenant config contains an unavailable `default_template_key`, the frontend should not submit that stale design key. It now falls back to the preset's valid design key.

## Changes Made

1. Replaced invalid wizard preset feature keys with existing catalog keys:
   - `statutory_officers` -> `administrative_offices`
   - `fee_structure` -> `prospectus_fee_structure`
   - `scholarships_freeships` -> `scholarships`
   - `hostels` -> `hostel`
   - `placement_career` -> `placement_cell`
   - `mou_collaborations` -> `mou_collaboration`
   - `sports_nss_ncc` -> `sports_facilities` + `ncc_nss`
   - removed invalid `research_projects` from the research preset extension.

2. Added backend regression tests:
   - every Start Website preset must reference only known academic features;
   - the default catalog preset can be applied without HTTP 400.

3. Added frontend safeguard:
   - Start Website wizard now uses the tenant's current design preset only if that key exists in the available design preset catalog;
   - otherwise it falls back to the selected wizard preset's design key.

## Changed Files

- `apps/api/apps/website_config/setup_wizard.py`
- `apps/api/tests/website_config/test_website_config_api.py`
- `apps/web/src/app/dashboard/website/setup/setup-wizard-client.tsx`
- `L2_PART1A_START_WEBSITE_APPLY_400_HOTFIX_CONTEXT.md`

## Validation Performed

Backend:

```bash
cd apps/api
python -m pip install -q -r requirements/local.txt
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_setup_wizard_default_catalog_selection_applies_without_400 --settings=config.settings.test -v 2
```

Result:

- Django system check passed.
- No migration changes detected.
- Regression test confirmed default wizard Apply returns HTTP 200, not 400.

A 5-test focused Start Website run also printed `OK`, including the new preset-integrity test and existing wizard tests. That broader command then hit the sandbox process timeout after test completion, so the conservative validation claim is the explicit single regression test plus system/migration checks.

Frontend:

```bash
cd apps/web
npm ci
npm run typecheck
```

Result: TypeScript typecheck passed.

## Local Commands After Applying Patch

From `D:\SaaS_Website`:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Then hard-refresh the browser or reopen:

```text
http://localhost:3000/auth/login
```

Manual test:

1. Login as tenant master admin.
2. Open `/dashboard/website/setup`.
3. Select a website preset.
4. Click Preview.
5. Click Apply.
6. Expected result: success panel appears and no HTTP 400 is shown.

## Next Phase

After this hotfix is applied and Start Website Apply succeeds locally, continue with:

`L2 Part 2 — Branding, homepage, navigation and footer`.
