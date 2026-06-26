# L6 Part 8 — Local Closeout and Handoff Context

Date: 2026-06-17  
Base source: `saas_website_source_20260617_l6_part7_institution_type_sample_smoke.zip`

## Scope completed

L6 Part 8 closes the local-first institution-type access and complete sample website track by consolidating the commands, scripts and handoff documentation needed for local validation.

Implemented:

1. Added `docs/L6_LOCAL_CLOSEOUT_AND_HANDOFF.md`.
2. Added Git Bash/WSL/Linux/macOS local acceptance script:
   - `infra/scripts/local_l6_acceptance.sh`
3. Added Windows PowerShell local acceptance script:
   - `infra/scripts/local_l6_acceptance.ps1`
4. Added Makefile shortcut:
   - `make local-l6-acceptance`
5. Updated `docs/LOCAL_TESTING_GUIDE.md` with the L6 closeout acceptance path.
6. Updated `docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md` with L6 Part 8 status.

## What the new local acceptance script does

The script runs:

1. Starts Docker database and Redis.
2. Runs migrations.
3. Runs `seed_platform`.
4. Runs `verify_local_setup`.
5. Validates the demo blueprint catalog.
6. Previews all institution-type sample sites.
7. Generates all institution-type sample sites unless `SKIP_SAMPLE_APPLY=1`.
8. Runs backend checks and targeted L6 tests.
9. Starts API/web containers.
10. Runs frontend typecheck.
11. Optionally runs Playwright public and sample-site browser smoke when `RUN_BROWSER_SMOKE=1`.

## Explicitly not changed

- No model/migration changes.
- No endpoint changes.
- No GET/read endpoint mutation.
- No deployment/provider/P13 work.
- No full Admission ERP.
- No applicant accounts, admission workflow, merit list, verification, payment or counselling.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion.

## Validation performed in sandbox

Passed:

```text
bash -n infra/scripts/local_l6_acceptance.sh
cd apps/web && npm ci --prefer-offline --no-audit --no-fund
cd apps/web && npm run typecheck -- --pretty false
```

Not run in sandbox:

```text
Docker-based acceptance script
Django manage.py checks/tests
PowerShell execution
Playwright browser run
```

Reason: Docker/Django service runtime and PowerShell are unavailable in this sandbox.

## Local commands for user

From `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --format json
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Or run the consolidated script:

```cmd
bash infra/scripts/local_l6_acceptance.sh
```

PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l6_acceptance.ps1
```

With browser smoke:

```cmd
set RUN_BROWSER_SMOKE=1
bash infra/scripts/local_l6_acceptance.sh
```

## Recommended next phase

L7 — final local product polish and pilot-readiness documentation cleanup.

Do not resume deployment/provider/P13 work until the L6 local acceptance script and manual acceptance flows are clear on the user's laptop.
