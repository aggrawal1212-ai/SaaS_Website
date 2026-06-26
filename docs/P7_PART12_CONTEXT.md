# P7 Part 12 Context — Webhook Signatures, Event Replay, Audit Delivery, SLA Dashboard, and Integration Fixtures

## Source baseline

Started from `saas_website_source_p7_part11_20260615.zip` and treated that archive as the latest source of truth.

## Implemented in this part

### 1. Provider webhook signature boundary

Added `apps/api/apps/documents/webhook_signatures.py` with a dependency-free validation layer for direct-upload provider event webhooks.

Supported safe-default policies:

- generic HMAC SHA-256 signature via `X-Media-Signature` or `X-Media-Webhook-Signature`
- optional AWS SNS topic allowlist
- optional Google Cloud Storage channel token validation
- optional Google Eventarc / CloudEvents source allowlist
- configurable required/optional signature enforcement

New settings:

- `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED`
- `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED`
- `MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET`
- `MEDIA_DIRECT_UPLOAD_AWS_SNS_TOPIC_ARNS`
- `MEDIA_DIRECT_UPLOAD_GCS_CHANNEL_TOKEN`
- `MEDIA_DIRECT_UPLOAD_GCS_EVENTARC_SOURCES`

### 2. Replayable provider event log

Added `DirectUploadProviderEventLog` to persist every provider event outcome, including malformed/failed events.

Added `apps/api/apps/documents/provider_event_logs.py` with:

- provider event log policy payload
- provider event log queryset helper
- process-and-log provider event workflow
- replay workflow for failed provider events

Added route:

- `GET/POST /api/v1/documents/direct-uploads/provider-event-logs/`

Added management command:

- `python manage.py replay_direct_upload_provider_event <event_log_id>`

### 3. Scheduled audit-report delivery record

Added `MediaAuditReportDelivery` model and `apps/api/apps/documents/audit_delivery.py`.

Capabilities:

- dry-run audit delivery
- safe skipped state when email delivery is disabled
- optional email delivery when explicitly enabled
- delivery history list endpoint
- scheduled delivery Celery task

New settings:

- `MEDIA_AUDIT_REPORT_EMAIL_ENABLED`
- `MEDIA_AUDIT_REPORT_DELIVERY_EMAIL`
- `MEDIA_AUDIT_REPORT_DELIVERY_PERIOD_DAYS`
- `MEDIA_AUDIT_REPORT_DELIVERY_INTERVAL_SECONDS`

Added route:

- `GET/POST /api/v1/documents/audit-report/deliveries/`

Added management command:

- `python manage.py deliver_media_audit_reports --dry-run`

### 4. Media governance SLA dashboard/export

Added SLA payload and CSV export for media governance health.

The SLA payload currently tracks:

- expired documents
- review-due documents
- unowned current files
- failed media jobs
- failed provider events
- public assets without clean scan state
- pending restricted-document access requests
- failed audit deliveries

Added route:

- `GET /api/v1/documents/governance-sla/`
- `GET /api/v1/documents/governance-sla/?format=csv`

Added management command:

- `python manage.py media_governance_sla --format=json|csv`

### 5. Provider setup checklist hardening

Updated provider setup checklist to include:

- provider webhook signature readiness
- provider event replay readiness
- audit-report delivery readiness

### 6. Audit report enrichment

Updated production media audit report generation to include:

- provider events by status
- audit deliveries by status

### 7. Frontend dashboard additions

Updated `apps/web/src/app/dashboard/documents/document-management-client.tsx` and `apps/web/src/lib/document-admin.ts` with panels/actions for:

- governance SLA status and CSV export
- latest provider event logs and replay action
- audit-report delivery history
- audit-report dry-run and delivery actions

### 8. Integration fixture documentation

Added `docs/P7_PROVIDER_INTEGRATION_FIXTURES.md` with example payloads for:

- internal direct-upload completion event
- AWS S3 ObjectCreated event
- AWS SNS-wrapped S3 event
- GCS finalize event
- GCS Pub/Sub event
- HMAC signature generation
- replay workflow

Updated `docs/P7_PRODUCTION_CLOUD_MEDIA_DEPLOYMENT.md` and `infra/scripts/production_p7_media_check.sh` with Part 12 operational checks.

## New migration

Added:

- `apps/api/apps/documents/migrations/0011_provider_event_logs_audit_delivery.py`

It adds:

- `DirectUploadProviderEventLog`
- `MediaAuditReportDelivery`

## Tests added

Added:

- `apps/api/tests/production_media_lifecycle/test_media_part12_operations.py`

Coverage includes:

- HMAC-signed provider event webhook logging/completion
- failed provider event replay
- SLA JSON and CSV endpoints
- audit-report dry-run delivery history

## Verification performed in sandbox

Passed:

```bash
python3 -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Django/DRF runtime tests could not be run in this sandbox because Django and Django REST Framework are not installed here.

Frontend build/type checks could not be run because `node_modules`, Next.js, React, and TypeScript project dependencies are absent in this sandbox.

## Recommended next part

P7 Part 13 should be the P7 stabilization and closeout slice:

- migration sanity check in a real Django environment
- frontend type/build check in a real Node environment
- run targeted P7 tests end-to-end
- provider-fixture execution against local endpoints
- secrets/config checklist finalization
- production dry-run script validation
- final P7 closeout report and known-risk register

After Part 13, P7 should be close to complete. A small Part 14 may be needed only if real runtime checks expose migration, typing, or integration issues.
