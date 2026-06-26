# L7 Part 3 — Local Pilot Walkthrough Package Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l7_part2_user_facing_polish.zip`

## Scope completed

This phase adds a local pilot walkthrough package for demonstrating the HEI SaaS Website Builder after L6/L7 sample-site readiness work.

Implemented:

1. Added platform dashboard route:
   - `/dashboard/platform/pilot-walkthrough`
2. Added a reusable frontend walkthrough catalog:
   - operator preparation steps;
   - platform-superadmin onboarding steps;
   - institution master-admin Start Website steps;
   - sample-content review/replacement steps;
   - public sample-site tour steps.
3. Added a sample route sheet for all institution-type sample sites.
4. Added copyable local commands for:
   - preparing sample sites;
   - checking pilot readiness;
   - targeted API checks;
   - starting local services;
   - browser smoke.
5. Linked Pilot Walkthrough from:
   - platform operations dashboard;
   - platform Pilot Readiness page.
6. Expanded platform-admin Playwright route list to include the new walkthrough page.
7. Added documentation:
   - `docs/LOCAL_PILOT_WALKTHROUGH_PACKAGE.md`
8. Added Makefile helper:
   - `make local-pilot-walkthrough`

## Explicitly not implemented

- No backend model changes.
- No backend endpoint changes.
- No GET/read endpoint mutation.
- No deployment/provider/P13 work.
- No full Admission ERP.
- No applicant accounts, admission workflow, merit list, verification, payment or counselling.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion.

## Validation performed in sandbox

Passed:

```text
cd apps/web && ./node_modules/.bin/tsc --noEmit --pretty false
cd apps/web && npm run e2e:dashboard -- --list
```

Notes:

- `npm ci` completed.
- A full `npm run typecheck` wrapper command was attempted but the sandbox timed out after invoking the script; direct TypeScript compiler run completed successfully.

Not run in sandbox:

```text
Django manage.py checks/tests
Docker local acceptance scripts
Actual Playwright browser run against local services
```

Reason: Docker/Django service runtime is not available inside this sandbox.

## Local commands to run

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

Optional browser smoke:

```cmd
docker compose run --rm web npm run e2e:dashboard
docker compose run --rm web npm run e2e:sample-sites
```

Manual route to verify:

```text
http://localhost:3000/dashboard/platform/pilot-walkthrough
```

## Next recommended phase

L7 Part 4 — local pilot feedback polish, only after the user runs the latest source locally and reports actual UI/flow issues.
