# L0 Part 2 — Fresh Local Setup Reliability Context

Date: 2026-06-16
Base source: `saas_website_source_20260616_l0_part1a_migration_hotfix.zip`

## Goal

Make a fresh local database initialization reliable and explicitly verifiable before continuing into institution onboarding and website-builder flows.

## Product-scope constraints preserved

- Local functional completion remains the priority.
- Deployment/provider/P13 work remains paused.
- The product remains an HEI SaaS Website Builder, not a full ERP.
- Admissions remains informational in the current UI scope; full Admission Management is not enabled as a completed module.
- ERP modules such as Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance and Inventory remain future/not enabled.
- Read/report/GET endpoints must remain read-only. Catalog seeding is explicit through management commands only.

## Implemented in this part

1. Added `verify_local_setup` management command.
   - Read-only by default.
   - Verifies platform seed baseline after `migrate` + `seed_platform`.
   - Optional `--seed-platform` runs explicit platform seed before verification.
   - Optional `--include-demo` verifies deterministic demo tenant completeness.

2. Expanded `seed_platform` explicit seed baseline.
   - It now also seeds website template presets and website page-type catalog.
   - This keeps website-builder catalog reads read-only because fresh setup no longer depends on GET endpoints creating catalog data.

3. Strengthened `seed_demo_local` for local verification.
   - Seeds tenant security controls.
   - Seeds tenant privacy purpose records.
   - Creates or updates a local demo subscription row for billing-readiness checks.

4. Updated `smoke_local` for corrected product scope.
   - Full admissions, payments and exam endpoints may return 403 when those modules are disabled.
   - A 403 from these future/optional module endpoints is accepted as correct local-first behavior.

5. Added local setup convenience script.
   - `infra/scripts/local_setup.sh`
   - Runs `.env` creation, db/redis startup, migrations, `seed_platform`, read-only verification, optional demo seed and demo verification, optional superuser creation, then API/web startup.

6. Updated Makefile.
   - `make verify-local`
   - `make verify-demo`
   - `make local-init`

7. Updated local docs.
   - `README.md`
   - `docs/LOCAL_TESTING_GUIDE.md`
   - `docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md`

## Changed files

```text
Makefile
README.md
docs/LOCAL_TESTING_GUIDE.md
docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md
infra/scripts/local_setup.sh
apps/api/apps/core/management/commands/seed_platform.py
apps/api/apps/core/management/commands/seed_demo_local.py
apps/api/apps/core/management/commands/smoke_local.py
apps/api/apps/core/management/commands/verify_local_setup.py
apps/api/tests/local_qa/test_verify_local_setup_command.py
L0_PART2_LOCAL_SETUP_RELIABILITY_CONTEXT.md
```

## Validation performed

From `apps/api` in the patched source:

```bash
python -m pip install -q -r requirements/local.txt
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.local_qa.test_verify_local_setup_command --settings=config.settings.test -v 2
python manage.py test tests.local_qa tests.modules tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
```

Results:

- System check passed.
- No pending model/migration changes detected.
- New `verify_local_setup` command tests passed: 4 tests.
- Targeted local QA/modules/onboarding tests passed: 21 tests.

Not performed in this sandbox:

- Docker Compose run against a persistent PostgreSQL volume.
- Frontend typecheck, because L0 Part 2 did not modify frontend source files.
- Browser manual click-through.

## Exact local commands for the user

From `D:\SaaS_Website`, after applying this patch:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py seed_demo_local
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose up -d --build api web
```

If creating a platform superuser for the first time:

```cmd
docker compose run --rm api python manage.py createsuperuser --email admin@example.com --full_name "Platform Admin"
```

Optional Git Bash/WSL shortcut:

```bash
bash infra/scripts/local_setup.sh
```

Optional demo shortcut:

```bash
INCLUDE_DEMO=1 bash infra/scripts/local_setup.sh
```

## Next recommended phase

Proceed to L1 Part 1 — Platform superuser to institution onboarding, but only after the user confirms:

1. `verify_local_setup` passes locally.
2. `verify_local_setup --include-demo` passes locally after `seed_demo_local`.
3. Platform superuser can log in and sees platform dashboard only.
