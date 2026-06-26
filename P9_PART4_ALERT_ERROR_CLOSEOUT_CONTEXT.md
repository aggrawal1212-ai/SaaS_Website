# P9 Part 4 — Alert/Error Lifecycle and P9 Closeout Context

## Status
Implemented from the latest P9 Part 3 support-operations source.

## Scope completed

### Backend
- Fixed a source-level duplicate `return {` defect in `apps/api/apps/observability/services.py` introduced around public analytics content insights.
- Error recording now coalesces repeated open exceptions by tenant and fingerprint instead of creating noisy duplicate open events.
- Added auditable error lifecycle actions:
  - open
  - resolved
  - ignored
- Added auditable alert lifecycle actions:
  - open
  - acknowledged
  - resolved
- Added tenant-scoped APIs:
  - `PATCH /api/v1/observability/errors/{event_id}/`
  - `PATCH /api/v1/observability/alerts/{alert_id}/`
  - `POST /api/v1/observability/alerts/evaluate/`
- Added tenant-health alert evaluator:
  - converts critical/warning health issues into durable `AlertEvent` records
  - updates existing health-rule alerts without duplicating them
  - auto-resolves health-rule alerts when the underlying issue disappears
- Extended audit classification so `observability.*` actions appear as a first-class Observability category.
- Updated P9 closeout command metadata and source-readiness checks to P9 Part 4.

### Frontend
- Updated `/dashboard/observability` with lifecycle actions:
  - Evaluate alerts
  - Resolve / ignore open errors
  - Acknowledge / resolve open alerts
- Added typed API client helpers for error lifecycle, alert lifecycle, and health alert evaluation.

### Tests
- Added `apps/api/tests/production_observability/test_p9_part4_alert_error_lifecycle.py` covering:
  - P9 Part 4 source readiness
  - repeated error coalescing
  - error resolve endpoint and audit log
  - alert evaluator create/acknowledge/auto-resolve flow
  - tenant-scoped evaluate-alert endpoint

## Local validation recommended

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_observability.test_p9_part4_alert_error_lifecycle --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_observability --settings=config.settings.test -v 2 --keepdb
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

```bash
cd apps/web
npx tsc --noEmit
```

## Notes for next phase
P9 is now closeout-ready at the source level. The next likely production phase is P10, which should focus on billing/subscription enforcement, plan quotas, or external provider integrations depending on the guide's next pending section.
