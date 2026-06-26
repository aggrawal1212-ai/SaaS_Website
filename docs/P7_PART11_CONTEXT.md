# P7 Part 11 Context — Media Operations Hardening

Date: 2026-06-15

## Completed in this part

- Hardened provider-specific direct-upload event parsing for explicit/internal events, AWS S3 object-created notifications, SNS-wrapped S3 notifications, AWS EventBridge S3 events, Google Cloud Storage finalize payloads, Google Pub/Sub-wrapped GCS events, and Eventarc/CloudEvents-style GCS events.
- Rejected non-create provider events such as delete/remove/archive/restore/metadata/ACL/tagging events before they can complete a direct upload.
- Added strict direct-upload event matching through `MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH`, including storage path, size, checksum, and storage verification mismatch checks.
- Added optional document owner review/expiry reminder email delivery while keeping in-app notification behavior as the safe default.
- Added metadata CSV conflict handling using exported `updated_at` values so stale spreadsheet rows are skipped unless force import is explicitly requested.
- Added force mode to the metadata CSV API and CLI import workflow.
- Added production media audit report payload and CSV export for media governance, lifecycle, jobs, direct uploads, CDN invalidations, billing, restricted access, top downloads, risky assets, and provider checklist findings.
- Added production media audit report API and CLI export command.
- Expanded provider setup checklist with event strict-match and review-email readiness checks.
- Updated the admin document-management UI with reminder email status, metadata force import, provider group readiness summary, and production media audit report panel.
- Expanded the cloud media deployment documentation with Part 11 operational guidance.

## Key changed files

- `.env.example`
- `apps/api/config/settings/base.py`
- `apps/api/apps/documents/direct_upload_events.py`
- `apps/api/apps/documents/review_reminders.py`
- `apps/api/apps/documents/metadata_io.py`
- `apps/api/apps/documents/views.py`
- `apps/api/apps/documents/urls.py`
- `apps/api/apps/documents/analytics.py`
- `apps/api/apps/documents/provider_setup.py`
- `apps/api/apps/documents/management/commands/import_document_metadata.py`
- `apps/api/apps/documents/management/commands/export_media_audit_report.py`
- `apps/api/tests/production_media_lifecycle/test_media_part11_hardening.py`
- `apps/web/src/lib/document-admin.ts`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
- `docs/P7_PRODUCTION_CLOUD_MEDIA_DEPLOYMENT.md`

## New or updated backend contracts

- `POST /api/v1/documents/direct-uploads/provider-event-webhook/`
  - Now accepts explicit/internal payloads, S3, SNS-wrapped S3, EventBridge S3, GCS object finalize, Pub/Sub-wrapped GCS, and Eventarc/CloudEvents-style payloads.
  - Rejects non-create event types.
  - Enforces strict path/size/checksum verification by default.

- `POST /api/v1/documents/metadata-csv/`
  - Supports `force=1` or `force=true` to override CSV conflict detection.
  - Returns `conflict_count`, `conflicts`, and `force` in the import result.

- `GET /api/v1/documents/audit-report/`
  - Returns JSON production media audit report.

- `GET /api/v1/documents/audit-report/?format=csv&days=30`
  - Returns CSV production media audit report.

## New or updated commands

- `python manage.py export_media_audit_report --tenant <slug> --days 30 --output media-audit-report.csv`
- `python manage.py export_media_audit_report --tenant <slug> --format json --output media-audit-report.json`
- `python manage.py import_document_metadata --tenant <slug> --path metadata.csv --force`

## New settings

- `MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH`
  - Default: enabled.
  - Enforces object metadata agreement between the provider event, prepared upload session, and storage verification.

- `DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED`
  - Default: disabled.
  - Sends owner review/expiry reminder email in addition to in-app notifications when enabled.

- `DOCUMENT_REVIEW_REMINDER_EMAIL_SUBJECT_PREFIX`
  - Default: `Document governance reminder`.

## Verification performed

- `python3 -m compileall -q apps/api/apps apps/api/config apps/api/tests` passed.
- ZIP integrity checks were performed after packaging.

## Not verified in this sandbox

- Django runtime tests/checks were not run because Django and Django REST Framework are not installed in this sandbox.
- Frontend type/build checks were not run because `node_modules`, Next.js, and React typings are not installed in this sandbox.

## Next recommended work

P7 Part 12 — end-to-end provider webhook signature adapters, provider-specific direct-upload event replay tooling, scheduled audit-report delivery, media governance SLA dashboard, and integration fixture documentation for S3/GCS/CDN workflows.
