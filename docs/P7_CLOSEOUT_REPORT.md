# P7 Closeout Report — Media, Document, and Content Lifecycle Management

Date: 2026-06-15
Status: Code-level P7 implementation is now feature-complete through Part 13, subject to real environment runtime verification.

## Scope closed in P7

P7 now covers the production media/document lifecycle described in the SaaS implementation guide:

- upload guardrails for extension, MIME, file size, SVG script content, and EICAR test payloads;
- image dimension metadata and derivative/responsive image generation boundary;
- document category, owner, review date, expiry date, visibility, versioning, replacement, archive, and retention metadata;
- restricted-document access request/review workflow;
- public/private download tracking and billing-event hooks;
- direct-to-cloud upload preparation, object verification, scan callbacks, provider events, replay, and signature boundary;
- CDN invalidation queue and provider adapter boundary;
- storage lifecycle and provider checklist tooling;
- media jobs with local/Celery-ready processing;
- metadata CSV import/export with stale-row conflict handling;
- owner review reminders and optional email delivery;
- audit report, scheduled delivery history, governance SLA dashboard, and Part 13 closeout readiness gate.

## Part 13 closeout additions

Part 13 adds a final readiness layer rather than another upload feature:

- `apps.documents.closeout.p7_closeout_payload()` for source, acceptance, provider, and tenant-data readiness;
- `GET /api/v1/documents/p7-closeout/` for JSON closeout status;
- `GET /api/v1/documents/p7-closeout/?format=csv` for CSV export;
- `python manage.py p7_media_closeout_check` for CLI closeout checks;
- `infra/scripts/production_p7_closeout_check.sh` for production dry-run/check gating;
- document-manager UI panel showing P7 closeout status, blockers, warnings, and CSV export;
- Part 13 tests under `apps/api/tests/production_media_lifecycle/test_media_part13_closeout.py`.

## Local verification performed in this sandbox

The following checks were run successfully:

```bash
python3 -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

The following frontend command was attempted:

```bash
cd apps/web && tsc --noEmit --pretty false
```

It could not complete meaningfully because `node_modules` is absent in the sandbox. The reported failures are dependency/type-environment failures such as missing `next`, `react`, `react/jsx-runtime`, and Node typings. This environment therefore cannot prove the Next.js build.

Django runtime checks/tests were not run in this sandbox because Django, Django REST Framework, Celery, and project runtime dependencies are not installed here.

## Required local verification on your machine

Run from `apps/api` after installing Python dependencies:

```bash
python manage.py check --settings=config.settings.local_sqlite
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle --settings=config.settings.test
python manage.py media_storage_health --settings=config.settings.local_sqlite
python manage.py media_provider_checklist --pretty --settings=config.settings.local_sqlite
python manage.py p7_media_closeout_check --pretty --settings=config.settings.local_sqlite
```

For a specific tenant, run:

```bash
python manage.py media_governance_sla --tenant <tenant-slug> --settings=config.settings.local_sqlite
python manage.py export_media_audit_report --tenant <tenant-slug> --settings=config.settings.local_sqlite > media-audit-report.csv
MEDIA_CLOSEOUT_REQUIRE_PROVIDER_READY=1 python manage.py p7_media_closeout_check --tenant <tenant-slug> --pretty --fail-on-blockers --settings=config.settings.local_sqlite
```

Run from `apps/web` after installing Node dependencies:

```bash
npm install
npm run build
```

## P7 closeout gate

Do not start P8 launch/domain work for a real tenant until `p7_media_closeout_check --tenant <tenant-slug> --fail-on-blockers` passes.

Warnings may be acceptable during local development, especially when using local storage, dry-run CDN invalidation, disabled direct uploads, or disabled email delivery. Provider setup blockers are warnings by default in the closeout payload unless `MEDIA_CLOSEOUT_REQUIRE_PROVIDER_READY=1` is set. Tenant-data blockers should be treated as real launch blockers.

## Known limitations after P7

- Real provider SDK calls are adapter-gated and safe by default; production credentials and provider-specific integration testing remain required.
- The sandbox did not execute Django migrations/tests or Next.js builds due missing dependencies.
- P7 intentionally does not implement custom domain, SSL, sitemap, robots, maintenance mode, uptime, or launch-center workflows. Those belong to P8.
