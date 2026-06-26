# P9 Part 2 — Public Analytics Instrumentation Context

## Status

Implemented P9 Part 2 on top of P9 Part 1 observability foundation.

## Scope Completed

- Added tenant-scoped `PublicAnalyticsEvent` model.
- Added migration `apps/api/apps/observability/migrations/0002_public_analytics_event.py`.
- Added privacy-conscious analytics recording helper that stores salted IP hashes only; raw visitor IP addresses are not stored in analytics rows.
- Added server-side analytics instrumentation for public website endpoints:
  - homepage
  - public page index
  - public page detail
  - notices listing
  - document library listing
  - public document download
  - gallery
  - contact
  - UGC disclosure index/detail
  - public search
- Added anonymous client/event collector endpoint:
  - `POST /api/v1/public/{tenant_slug}/analytics/events/`
- Added tenant admin analytics endpoints:
  - `GET /api/v1/observability/public-analytics/`
  - `GET /api/v1/observability/public-analytics/events/`
- Added public analytics roll-up into tenant health report under `checks.public_analytics`.
- Added public analytics dashboard:
  - `/dashboard/observability/analytics`
- Updated observability dashboard to show public analytics as a tenant-health signal.
- Updated P9 closeout/source readiness command to include Part 2 files/settings.
- Added tests in `apps/api/tests/production_observability/test_p9_part2_public_analytics.py`.

## Key Files Changed / Added

- `.env.example`
- `apps/api/config/settings/base.py`
- `apps/api/apps/observability/models.py`
- `apps/api/apps/observability/migrations/0002_public_analytics_event.py`
- `apps/api/apps/observability/services.py`
- `apps/api/apps/observability/serializers.py`
- `apps/api/apps/observability/views.py`
- `apps/api/apps/observability/urls.py`
- `apps/api/apps/observability/management/commands/p9_observability_check.py`
- `apps/api/apps/public_site/views.py`
- `apps/api/apps/documents/views.py`
- `apps/api/apps/disclosures/views.py`
- `apps/api/apps/search/views.py`
- `apps/api/tests/production_observability/test_p9_part2_public_analytics.py`
- `apps/web/src/lib/observability-admin.ts`
- `apps/web/src/app/dashboard/observability/observability-client.tsx`
- `apps/web/src/app/dashboard/observability/analytics/page.tsx`
- `apps/web/src/app/dashboard/observability/analytics/public-analytics-client.tsx`

## Validation Commands Recommended Locally

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_observability.test_p9_part2_public_analytics --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_observability --settings=config.settings.test -v 2 --keepdb
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

```bash
cd apps/web
npx tsc --noEmit
```

## Next Recommended Slice

P9 Part 3 should focus on audit and support operations:

- Audit log filtering UX improvements.
- Audit export readiness checks.
- Tenant support overview for Super Admin.
- Last-login/admin-activity roll-up.
- Support notes model and heavily audited lifecycle.
- Safe support handoff without implementing unsafe impersonation until policy is fully defined.
