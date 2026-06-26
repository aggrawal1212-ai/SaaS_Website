# P10 Part 2 — Security and Privacy Hardening Foundation

## Source base

Started from `saas_website_source_20260615_p10_part1_billing_foundation.zip`.

## Implemented scope

P10 Part 2 adds a dependency-light security/privacy foundation without changing the existing local-first posture:

1. New Django app: `apps.security`.
2. Security/privacy models:
   - `SecurityControlAssessment`
   - `PrivacyPurposeRecord`
   - `DataSubjectRequest`
   - `SecurityIncident`
3. New migration:
   - `apps/api/apps/security/migrations/0001_initial.py`
4. Security headers middleware:
   - CSP
   - Referrer-Policy
   - Permissions-Policy
   - Cross-Origin-Opener-Policy
   - X-Content-Type-Options
5. DRF rate limiting defaults:
   - anonymous API throttle
   - authenticated user API throttle
6. Secure cookie / HTTPS / HSTS settings are now environment driven.
7. Privacy request handling stores requester email as a salted hash by default.
8. Privacy purpose inventory seed data for tenant operations.
9. Security control checklist mapped around ASVS/DPDP-style release gates.
10. Security incident register for breach-response readiness.
11. New tenant APIs:
    - `GET/POST /api/v1/security/summary/`
    - `GET /api/v1/security/controls/`
    - `PATCH /api/v1/security/controls/{control_id}/`
    - `GET /api/v1/security/headers/`
    - `GET/POST /api/v1/privacy/inventory/`
    - `PATCH /api/v1/privacy/purposes/{purpose_id}/`
    - `GET/POST /api/v1/privacy/requests/`
    - `PATCH /api/v1/privacy/requests/{request_id}/`
    - `GET/POST /api/v1/security/incidents/`
    - `PATCH /api/v1/security/incidents/{incident_id}/`
12. New platform APIs:
    - `GET/POST /api/v1/platform/security/overview/`
    - `GET /api/v1/platform/security/configuration/`
    - `GET/POST /api/v1/platform/security/tenants/{tenant_slug}/`
13. New RBAC permissions:
    - `security.view`
    - `security.manage`
    - `privacy.view`
    - `privacy.manage`
14. `seed_platform` now seeds security controls and privacy purpose defaults.
15. New platform frontend screen:
    - `/dashboard/platform/security`
16. New check command:
    - `python manage.py p10_security_privacy_check`
17. New script and Makefile target:
    - `infra/scripts/production_p10_security_privacy_check.sh`
    - `make production-p10-security-privacy-check`

## Important design decisions

- This slice is a foundation and release gate, not a penetration-test replacement.
- It does not introduce external dependencies such as Sentry, WAF, CSP reporting providers, vulnerability scanners, or secrets managers.
- Raw requester email is not retained for privacy requests by default. `PRIVACY_STORE_REQUESTER_EMAIL=1` can change this, but the safer default is disabled.
- Secure-cookie, HSTS and SSL redirect defaults remain local-safe (`0`) because this project is still being developed locally. The check command reports those as production blockers/warnings unless production env overrides them.
- CSP is enabled by default with a conservative baseline. It may require adjustment for CDN/font/asset providers later.

## Validation run in this sandbox

```bash
python -m py_compile \
  apps/api/config/settings/base.py \
  apps/api/config/urls.py \
  apps/api/apps/security/*.py \
  apps/api/apps/security/migrations/0001_initial.py \
  apps/api/apps/security/management/commands/p10_security_privacy_check.py \
  apps/api/apps/audit/services.py \
  apps/api/apps/rbac/catalog.py \
  apps/api/apps/core/management/commands/seed_platform.py \
  apps/api/tests/production_security/test_p10_part2_security_privacy.py

python -m compileall -q apps/api/apps/security apps/api/tests/production_security
```

Both passed.

## Local validation to run

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py migrate --settings=config.settings.test
python manage.py seed_platform --settings=config.settings.test
python manage.py test tests.production_security.test_p10_part2_security_privacy --settings=config.settings.test -v 2 --keepdb
python manage.py p10_security_privacy_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

```bash
cd apps/web
npx tsc --noEmit
```

## Next recommended slice

P10 Part 3 should focus on stricter enforcement and scanning integration:

- dependency vulnerability scan wrapper / report ingestion
- upload attack-case test expansion
- rich-content sanitization review
- suspicious request/blocked upload audit events
- optional CSP report-only endpoint
- production security closeout report that combines P10 Part 1 billing and P10 Part 2 security/privacy readiness
