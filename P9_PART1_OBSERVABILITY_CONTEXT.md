# P9 Part 1 — Observability Foundation Context

## Starting point

This part continues after P8 Part 4 launch closeout. P8 custom domains, canonical public URLs, SEO files, public operations checks, Launch Centre integration, and P8 closeout command/script were already present in the source used for this patch.

## Implemented in this part

P9 Part 1 adds a dependency-light observability foundation for post-launch operation:

1. New Django app: `apps.observability`.
2. Persistent API request telemetry via `RequestMetric`.
3. Persistent error tracking via `ErrorEvent`.
4. Persistent background job telemetry via `BackgroundJobMetric`.
5. Persistent operational alert events via `AlertEvent`.
6. `ObservabilityMiddleware` that attaches `X-Request-ID`, records API latency, and captures unhandled API exceptions without changing application behavior.
7. Optional Celery signal wiring for task started/succeeded/failed/retried metrics.
8. Tenant health report service that aggregates:
   - API latency and API error rate
   - open errors
   - background job and media job status
   - storage usage and quota pressure
   - open alerts
   - audit activity
9. Tenant-scoped API endpoints under `/api/v1/observability/`.
10. Platform-staff overview endpoint under `/api/v1/platform/observability/tenant-health/`.
11. Frontend Tenant Health dashboard at `/dashboard/observability`.
12. Dashboard navigation entry under advanced screens.
13. Management command `p9_observability_check`.
14. Local/CI script `infra/scripts/production_p9_observability_check.sh`.
15. Makefile target `production-p9-observability-check`.
16. Tests in `tests/production_observability/test_p9_part1_observability.py`.

## Main backend endpoints

```text
GET /api/v1/observability/tenant-health/
GET /api/v1/observability/api-latency/
GET /api/v1/observability/errors/summary/
GET /api/v1/observability/errors/
GET /api/v1/observability/background-jobs/summary/
GET /api/v1/observability/background-jobs/
GET /api/v1/observability/requests/
GET /api/v1/observability/alerts/
GET /api/v1/platform/observability/tenant-health/
```

Tenant endpoints require `website.health.view`. The platform overview requires platform staff.

## Settings added

```text
OBSERVABILITY_ENABLED
OBSERVABILITY_RECORD_API_REQUESTS
OBSERVABILITY_EXCLUDED_PATH_PREFIXES
OBSERVABILITY_API_WINDOW_HOURS
OBSERVABILITY_ERROR_WINDOW_DAYS
OBSERVABILITY_JOB_WINDOW_HOURS
OBSERVABILITY_SLOW_REQUEST_MS
OBSERVABILITY_STUCK_JOB_HOURS
OBSERVABILITY_ERROR_RATE_WARN_PERCENT
OBSERVABILITY_ERROR_RATE_BLOCK_PERCENT
REQUEST_LOG_LEVEL
OBSERVABILITY_LOG_LEVEL
```

Defaults are configured in `config/settings/base.py` and documented in `.env.example`.

## Validation performed in this sandbox

The sandbox does not have Django/DRF dependencies installed, so full `manage.py check` and test execution cannot be completed here. Syntax compilation was run for the new backend files:

```bash
python -m py_compile apps/api/apps/observability/*.py apps/api/apps/observability/management/commands/p9_observability_check.py apps/api/tests/production_observability/test_p9_part1_observability.py
```

## Recommended local validation

From repository root:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_observability.test_p9_part1_observability --settings=config.settings.test -v 2 --keepdb
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

For tenant-level health, after seeding demo data:

```bash
python manage.py p9_observability_check --tenant demo --pretty --settings=config.settings.local_sqlite
```

Frontend:

```bash
cd apps/web
npx tsc --noEmit
```

From repository root:

```bash
bash infra/scripts/production_p9_observability_check.sh
TENANT_SLUG=demo bash infra/scripts/production_p9_observability_check.sh
```

## Known boundaries left for later P9 parts

1. External Sentry/APM/log shipping integration is not added yet.
2. Prometheus/OpenTelemetry exporters are not added yet.
3. Alert notification delivery through email/SMS/in-app escalation is not added yet.
4. Error resolution/acknowledgement actions are not exposed in the UI yet.
5. Full analytics such as page views, downloads, search query stats, and low-content pages should be implemented in later P9 parts.
6. Platform-wide support notes and safe support impersonation remain later support-tool work.

## Suggested next part

P9 Part 2 should implement public analytics instrumentation:

- public page view events
- notice/document download counters consolidation
- search query statistics
- most visited pages
- low-content page reports
- analytics dashboard integration
