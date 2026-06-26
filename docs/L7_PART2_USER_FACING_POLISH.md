# L7 Part 2 — Local User-Facing Pilot Polish

Date: 2026-06-17  
Base source: `saas_website_source_20260617_l7_part1_local_pilot_readiness.zip`

## Purpose

This local-first slice exposes the L7 pilot-readiness report inside the platform super-admin UI so a non-developer can see whether the product is ready for a local pilot walkthrough.

The screen is intentionally read-only. It does not create tenants, apply blueprints, seed content, mutate GET/report endpoints, or change deployment settings.

## Added UI route

```text
/dashboard/platform/pilot-readiness
```

This page is platform-only and shows:

- overall local pilot status;
- passed/failed check counts;
- critical blockers;
- institution-type sample site readiness;
- commands to prepare sample sites and run browser smoke;
- links to each public sample site.

## Added API route

```text
GET /api/v1/platform/local-pilot-readiness/
```

Access is restricted to platform staff/superusers. The endpoint returns the same read-only report produced by:

```cmd
python manage.py check_local_pilot_readiness --format json
```

## Local validation commands

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.local_access.test_l7_local_pilot_readiness --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Optional platform browser smoke:

```cmd
set E2E_ADMIN_EMAIL=<platform-admin-email>
set E2E_ADMIN_PASSWORD=<platform-admin-password>
docker compose run --rm web npm run e2e:dashboard
```

## Scope intentionally unchanged

No deployment/provider/P13 work was resumed. No ERP module was expanded. Admissions remains informational only: admissions page, dates, notices, documents, links and contact information.
