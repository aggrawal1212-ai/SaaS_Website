# L8 Part 1 — Hierarchy Access Hardening Context

## User request

The user clarified the intended hierarchy:

- platform superuser/developer creates institution admin login;
- platform superuser assigns institution type, selected features and unique security key;
- institution admin sees only assigned features, not all features;
- institution admin creates sub-admins and assigns page/module access;
- sample websites should be complete and realistic, editable by institution admin.

## What this part changed

1. Added hierarchy feature-access service/report.
2. Added read-only tenant feature-access API.
3. Added local management command to check hierarchy access.
4. Changed onboarding feature-to-module behavior so `ADMISSIONS` remains informational-only and does not enable the full admissions workflow module.
5. Blocked institution admins from toggling tenant feature modules.
6. Blocked platform toggle of out-of-scope workflow/ERP modules during this local website-builder phase.
7. Added module-aware RBAC permission filtering for admissions/payments/exams workflow permissions.
8. Fixed Playwright local E2E config so it uses Next dev server by default instead of `next start` without `.next`.
9. Added revised hierarchy/sample-site plan doc.

## Changed files

- apps/api/apps/modules/access_profiles.py
- apps/api/apps/modules/services.py
- apps/api/apps/modules/hierarchy.py
- apps/api/apps/modules/views.py
- apps/api/apps/modules/urls.py
- apps/api/apps/modules/management/__init__.py
- apps/api/apps/modules/management/commands/__init__.py
- apps/api/apps/modules/management/commands/check_hierarchy_feature_access.py
- apps/api/apps/rbac/permissions.py
- apps/api/apps/accounts/subadmin_access.py
- apps/api/tests/local_access/test_l6_institution_feature_access.py
- apps/api/tests/local_access/test_l8_hierarchy_feature_access.py
- apps/web/playwright.config.ts
- apps/web/src/lib/platform-admin.ts
- apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx
- docs/HEI_SAAS_HIERARCHY_AND_SAMPLE_SITE_PLAN.md
- L8_PART1_HIERARCHY_ACCESS_HARDENING_CONTEXT.md

## Local commands

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Check a tenant:

```cmd
docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
```

Run tests:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py test tests.local_access.test_l6_institution_feature_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run e2e:dashboard
```

## Next recommended phase

L8 Part 2 — richer realistic complete sample website blueprints, using real HEI websites as structure references only and keeping the demo institutions fictional/editable.
