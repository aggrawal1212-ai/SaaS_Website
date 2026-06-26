# P10 Part 3 — Upload Attack-Case Tests, CSP Reports, Dependency Scan Wrapper, Security Closeout

## Status
Completed on top of `saas_website_source_20260615_p10_part2_security_privacy.zip`.

## Scope implemented

1. Added dependency-light CSP violation reporting:
   - `CspViolationReport` model.
   - Public browser report collector at `POST /api/v1/security/csp-reports/`.
   - Tenant-scoped report summary at `GET /api/v1/security/csp-reports/`.
   - Tenant report lifecycle update at `PATCH /api/v1/security/csp-reports/{report_id}/`.
   - Supports `application/json`, `application/csp-report`, and `application/reports+json` payloads.
   - Hashes IP/user-agent identifiers; raw visitor IP is not stored.

2. Added CSP report-header support:
   - `SECURITY_CSP_REPORTS_ENABLED`.
   - `SECURITY_CSP_REPORT_ONLY`.
   - `SECURITY_CSP_REPORT_URI`.
   - Middleware appends `report-uri` when CSP reporting is enabled.
   - Report-only mode emits `Content-Security-Policy-Report-Only` instead of enforcement header.

3. Added dependency scan wrapper:
   - `DependencyScanRun` model.
   - Manifest discovery for backend requirements and frontend package/lock files.
   - Platform API at `GET/POST /api/v1/platform/security/dependency-scans/`.
   - Execution remains disabled by default through `SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED=0`.
   - Records skipped scans safely when external tools are unavailable or execution is disabled.

4. Added security closeout report:
   - Platform API at `GET /api/v1/platform/security/closeout/`.
   - Optional tenant filter: `?tenant={tenant_slug}`.
   - Combines security configuration, CSP reports, dependency scans, and tenant security/privacy state.
   - Management command alias: `python manage.py p10_security_closeout_check`.
   - Updated `p10_security_privacy_check` to P10 Part 3 source readiness.

5. Added upload attack-case tests:
   - Blocks dangerous script extension.
   - Blocks unsafe SVG script content.
   - Blocks EICAR test payload.
   - Blocks dangerous direct-upload filename/MIME inputs before presign.

## Files changed/added

```text
.env.example
Makefile
P10_PART3_SECURITY_CLOSEOUT_CONTEXT.md
infra/scripts/production_p10_security_closeout_check.sh

apps/api/config/settings/base.py
apps/api/apps/audit/services.py
apps/api/apps/security/models.py
apps/api/apps/security/serializers.py
apps/api/apps/security/services.py
apps/api/apps/security/middleware.py
apps/api/apps/security/views.py
apps/api/apps/security/urls.py
apps/api/apps/security/migrations/0002_csp_dependency_scans.py
apps/api/apps/security/management/commands/p10_security_privacy_check.py
apps/api/apps/security/management/commands/p10_security_closeout_check.py
apps/api/tests/production_security/test_p10_part3_security_closeout.py

apps/web/src/lib/security-admin.ts
apps/web/src/lib/product-ux.ts
apps/web/src/app/dashboard/platform/security/platform-security-client.tsx
```

## Local validation recommended

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py migrate --settings=config.settings.test
python manage.py test tests.production_security.test_p10_part3_security_closeout --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_security --settings=config.settings.test -v 2 --keepdb
python manage.py p10_security_privacy_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p10_security_closeout_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Frontend:

```bash
cd apps/web
npm install
npx tsc --noEmit
```

## Notes for next work

P10 Part 3 is still local-first. It does not force HTTPS, secure cookies, dependency scan execution, or network vulnerability scanning by default. Production should set stricter environment variables after local validation.

Recommended next slice: P10 Part 4 — Final Production Hardening Closeout / Deployment Runbook / Production Environment Checklist.
