# L7 Part 1 — Local Pilot Readiness Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l6_part8_local_closeout_handoff.zip`

## Scope completed

This phase added a local-first, read-only pilot-readiness layer after L6.

Implemented:

1. Added `apps/api/apps/website_config/pilot_readiness.py`.
2. Added management command:

```cmd
python manage.py check_local_pilot_readiness --format markdown
python manage.py check_local_pilot_readiness --format json
python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
```

3. Added local scripts:

```bash
bash infra/scripts/local_l7_pilot_readiness.sh
```

```powershell
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l7_pilot_readiness.ps1
```

4. Added Makefile shortcut:

```bash
make local-l7-pilot-readiness
```

5. Added docs:

- `docs/L7_LOCAL_PILOT_READINESS.md`
- updates to `docs/LOCAL_TESTING_GUIDE.md`
- updates to `docs/HEI_SAAS_INSTITUTION_TYPE_FEATURE_DEMO_PLAN.md`

6. Added tests:

- missing sample sites block pilot readiness;
- prepared sample sites clear critical blockers;
- command remains read-only and supports `--fail-on-blockers`.

## Important behavior

`check_local_pilot_readiness` is read-only. It checks whether prerequisites exist; it does not create tenants, seed data, apply blueprints or mutate GET/read endpoints.

It checks:

- demo blueprint catalog validity;
- institution-type feature profile coverage;
- blueprint mapping for each sample site;
- sample tenant existence;
- sample tenant active/public-site status;
- applied blueprint metadata;
- core public content depth;
- sample marker state as guidance only.

## Scope explicitly not implemented

No deployment/provider/P13 work.
No full Admission ERP.
No applicant accounts, merit list, verification, payment or counselling.
No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion.

## Recommended local commands

From `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Targeted tests:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l7_local_pilot_readiness --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_type_sample_sites tests.local_access.test_l6_sample_guidance tests.local_access.test_l6_setup_wizard_sample_choice --settings=config.settings.test -v 2 --keepdb
```

Consolidated command:

```cmd
bash infra/scripts/local_l7_pilot_readiness.sh
```

PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l7_pilot_readiness.ps1
```

## Next recommended phase

L7 Part 2 — local user-facing polish based on actual laptop test feedback. Do not start deployment/provider work until the user confirms local pilot-readiness flows are working.
