# L8 Part 15 — Final Public Smoke Review and Handoff

Date: 2026-06-20

This note closes the L8 public-facing polish sequence for the SaaS Website Builder. The scope remains local-first and website-builder-only for Indian HEIs. It does not add ERP modules, admission workflows, payment workflows, counselling, merit lists, LMS, student ERP, exam ERP, hostel, library transactions, alumni, placement, grievance or inventory workflows.

## What this phase verifies

The final public smoke layer checks that the visitor-facing institution websites remain usable after the visual, mobile and accessibility passes. It focuses on:

- representative public home/listing/detail routes;
- representative institution-type sample websites;
- published page detail route rendering;
- disclosure detail route rendering;
- machine-readable public routes already covered by the existing public smoke suite;
- keyboard-reachable skip link and basic accessibility checks;
- clean 404 handling for unknown public routes.

The final smoke test is intentionally browser-level. Backend business rules, hierarchy access, sub-admin scoping and sample completeness remain covered by the existing Django management commands and targeted backend tests.

## New command

From the repository root through Docker:

```powershell
docker compose run --rm web npm run e2e:public-final
```

From `apps/web` without Docker, after `npm ci` and when the local site is running:

```bash
npm run e2e:public-final
```

The command runs:

- `e2e/public-site.smoke.spec.ts`
- `e2e/institution-type-sample-sites.smoke.spec.ts`
- `e2e/public-final-smoke.spec.ts`

## Recommended final local acceptance sequence

Run from Windows PowerShell:

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run e2e:public-final
docker compose run --rm web npm run e2e:dashboard
docker compose ps
```

The helper script now also includes the working-page copy audit and final public E2E smoke:

```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\local_start_and_test.ps1
```

Use this faster variant when browser checks are not needed:

```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\local_start_and_test.ps1 -SkipE2E
```

## Manual visual review checklist

Open these URLs after `prepare_institution_type_sample_sites --apply` and `docker compose up -d --build api web`:

```text
http://localhost:3000/sample-state-university
http://localhost:3000/sample-state-university/pages
http://localhost:3000/sample-state-university/pages/about
http://localhost:3000/sample-state-university/notices
http://localhost:3000/sample-state-university/documents
http://localhost:3000/sample-state-university/gallery
http://localhost:3000/sample-state-university/disclosures
http://localhost:3000/sample-state-university/contact
http://localhost:3000/sample-state-university/search?q=admission
```

Check the same flow at a mobile viewport or on a phone-size browser window. Confirm that:

- the header remains usable;
- the primary navigation opens on mobile;
- long titles and URLs wrap without horizontal scrolling;
- public buttons have clear labels;
- empty states look intentional;
- unknown routes show a readable 404 page;
- no ordinary public pages show development progress, Docker commands, internal checklists or handoff copy.

## Current handoff state

L8 has now produced a cleaned and polished local public website-builder experience:

- platform superuser controls institution subtype, enabled features and access-code policy;
- institution admins can start from sample or blank site content;
- sub-admin access remains scope-limited at UI and backend layers;
- public sample sites are generated for the canonical institution types;
- public header, homepage, listing pages, detail pages, empty states, mobile behavior and basic accessibility have been polished;
- internal diagnostic content is kept in internal pages/docs, not ordinary working pages.

The next appropriate work should be selected after local review. Sensible options are a dashboard CRUD polish pass, deeper sample content refinement, or local pilot walkthrough corrections based on what is observed in the browser.
