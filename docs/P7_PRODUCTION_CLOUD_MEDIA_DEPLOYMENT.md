# P7 Production Cloud Media Deployment Runbook

This runbook covers the production cutover path for the P7 media/document system after Part 10. It is intentionally provider-neutral and safe-by-default: local development keeps multipart uploads and dry-run operations, while production can enable S3/GCS, direct uploads, CDN invalidation, malware scan callbacks, quotas, and scheduled owner reminders.

## 1. Recommended cutover order

1. Keep `MEDIA_STORAGE_BACKEND=local` until the document manager works locally.
2. Configure one object-storage provider: either S3 or GCS. Do not configure both as active backend.
3. Run `python manage.py media_provider_checklist --pretty` and resolve blocker items.
4. Enable normal server-side uploads to the cloud backend first.
5. Enable object verification for direct uploads: `MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=1`.
6. Configure malware scanning and the scan webhook secret.
7. Enable direct uploads only after verification and scanning have been tested.
8. Configure CDN delivery and keep invalidation in dry-run first.
9. Turn off CDN invalidation dry-run only after a successful dry-run record is visible in the document manager.
10. Enable scheduled media jobs and document review reminders after worker/beat are running.

## 2. Core environment variables

Local development:

```env
MEDIA_STORAGE_BACKEND=local
MEDIA_DIRECT_UPLOADS_ENABLED=0
MEDIA_CDN_INVALIDATION_ENABLED=0
MEDIA_CDN_INVALIDATION_DRY_RUN=1
MEDIA_SCHEDULED_JOBS_ENABLED=0
MEDIA_JOBS_DISPATCH_MODE=local
```

S3 production baseline:

```env
MEDIA_STORAGE_BACKEND=s3
MEDIA_S3_BUCKET=your-bucket-name
MEDIA_S3_REGION=ap-south-1
MEDIA_DIRECT_UPLOADS_ENABLED=1
MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=1
MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN=1
MEDIA_SCAN_CALLBACK_SHARED_SECRET=replace-with-long-random-secret
MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=1
MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET=replace-with-second-long-random-secret
MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=1
```

GCS production baseline:

```env
MEDIA_STORAGE_BACKEND=gcs
MEDIA_GCS_BUCKET=your-bucket-name
MEDIA_DIRECT_UPLOADS_ENABLED=1
MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=1
MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN=1
MEDIA_SCAN_CALLBACK_SHARED_SECRET=replace-with-long-random-secret
MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=1
MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET=replace-with-second-long-random-secret
MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=1
```

CDN production baseline:

```env
MEDIA_CDN_BASE_URL=https://cdn.example.edu
MEDIA_CDN_INVALIDATION_ENABLED=1
MEDIA_CDN_INVALIDATION_PROVIDER=cloudflare   # or cloudfront / gcp_cdn
MEDIA_CDN_INVALIDATION_DRY_RUN=1             # keep enabled until verified
```

Scheduled jobs:

```env
MEDIA_JOBS_ENABLED=1
MEDIA_JOBS_DISPATCH_MODE=celery
MEDIA_SCHEDULED_JOBS_ENABLED=1
DOCUMENT_REVIEW_REMINDERS_ENABLED=1
DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS=14
DOCUMENT_REVIEW_REMINDER_INTERVAL_SECONDS=86400
```

## 3. Direct-upload lifecycle

A production direct upload should move through this sequence:

1. Admin prepares a session through `POST /api/v1/documents/direct-uploads/`.
2. Browser uploads directly to S3/GCS using the returned upload contract.
3. Provider object-created event calls `POST /api/v1/documents/direct-uploads/provider-event-webhook/` with `X-Media-Direct-Upload-Event-Token`.
4. The API verifies the object exists in storage.
5. Malware scanner calls the scan callback endpoint with `X-Media-Scan-Token`.
6. If `MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=1`, the session can complete after the event path, subject to object/scan policy.
7. The resulting `FileAsset` enters the same governance, quota, billing, analytics, and CDN lifecycle as normal uploads.

## 4. Provider event webhook payloads

Explicit adapter payload:

```json
{
  "session_id": "<direct-upload-session-uuid>",
  "event_id": "provider-event-id",
  "scan_status": "clean"
}
```

AWS S3 event payloads are accepted when `Records[0].s3.object.key` matches the session storage path.

GCS/Eventarc-style payloads are accepted when `data.name`, `name`, or `objectId` matches the session storage path.

## 5. Metadata import/export

Use the admin UI or API:

```bash
# Export
python manage.py export_document_metadata --tenant abc --output document-metadata.csv

# Dry-run import
python manage.py import_document_metadata document-metadata.csv --tenant abc --dry-run

# Apply import
python manage.py import_document_metadata document-metadata.csv --tenant abc --actor-email admin@example.edu
```

Only metadata/governance columns are imported. Binary file paths, checksums, storage backend, size, and download counters are exported for review but not trusted as editable input.

## 6. Owner review/expiry reminders

Documents with `review_due_at` or `expires_at` inside the configured window generate idempotent in-app notifications for owners, uploaders, and document administrators.

```bash
python manage.py send_document_review_reminders --dry-run
python manage.py send_document_review_reminders --window-days 14
```

Celery beat task name: `documents.send_review_reminders`.

## 7. Production smoke checks

Run:

```bash
infra/scripts/production_p7_media_check.sh
```

Or manually:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py media_storage_health
python manage.py media_provider_checklist --pretty
python manage.py process_media_jobs --limit 5
python manage.py process_cdn_invalidations --limit 5
python manage.py send_document_review_reminders --dry-run
```

## 8. Safety defaults

The following defaults are deliberate and should not be changed casually:

- CDN invalidation is dry-run unless `MEDIA_CDN_INVALIDATION_DRY_RUN=0`.
- Direct uploads are disabled unless `MEDIA_DIRECT_UPLOADS_ENABLED=1`.
- Provider event webhooks are disabled unless `MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=1`.
- Local storage does not support browser direct uploads.
- Metadata CSV import does not update storage path/checksum/size fields.
- Reminder notifications are idempotent per document/due-date/recipient.

## 9. Part 11 hardening notes

### Provider event strictness

Provider event completion should remain strict in production:

```env
MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH=1
```

With strict matching enabled, provider events are rejected when the object path or object size does not match the prepared direct-upload session. The webhook now accepts these shapes:

- explicit adapter payloads with `session_id` or `storage_path`
- AWS S3 `Records[0]` object-created notifications
- SNS-wrapped S3 notifications
- AWS EventBridge S3 object-created notifications
- Google Cloud Storage finalize payloads
- Pub/Sub/Eventarc-wrapped GCS finalize payloads

Delete/remove/archive/ACL/tagging events are rejected and should not be routed to the SaaS API.

### Review reminder email delivery

In-app notifications remain the default. Email delivery can be enabled only after SMTP/backend settings are verified:

```env
DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED=1
DOCUMENT_REVIEW_REMINDER_EMAIL_SUBJECT_PREFIX=Document governance reminder
DEFAULT_FROM_EMAIL=noreply@example.edu
FRONTEND_BASE_URL=https://portal.example.edu
```

Email is sent only for newly-created reminder notifications. Repeated scheduled runs do not resend the same reminder because notification dedupe keys remain the idempotency boundary.

### Metadata CSV conflict handling

CSV import now uses the exported `updated_at` column to detect stale spreadsheet rows. If a document was updated after export, the row is skipped and reported as a conflict. Use force import only after manually reviewing the conflict:

```bash
python manage.py import_document_metadata document-metadata.csv --tenant abc --dry-run
python manage.py import_document_metadata document-metadata.csv --tenant abc --force --actor-email admin@example.edu
```

### Production audit report export

The media audit report summarizes library size, visibility/lifecycle counts, lifecycle events, job queues, direct uploads, CDN invalidations, billing hooks, restricted access status, risky assets, provider checklist blockers, and provider next steps.

```bash
python manage.py export_media_audit_report --tenant abc --days 30 --output media-audit-report.csv
```

Admin API/UI:

```text
GET /api/v1/documents/audit-report/
GET /api/v1/documents/audit-report/?format=csv&days=30
```

## P7 Part 12 operations checks

Before enabling provider event-driven direct upload completion in production:

1. Keep `MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED=0` until the object-storage notification route is tested with fixtures from `docs/P7_PROVIDER_INTEGRATION_FIXTURES.md`.
2. Enable signature validation in staged mode first: `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED=1` and `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED=0`.
3. After events are passing, set `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED=1` and configure the matching HMAC secret, AWS SNS topic allowlist, or GCS channel/source allowlist.
4. Use `GET /api/v1/documents/direct-uploads/provider-event-logs/` to inspect failed events and replay safe failures after parser/config fixes.
5. Use `GET /api/v1/documents/governance-sla/` before launch and after every migration to check expired documents, unowned media, failed jobs, failed provider events, pending restricted-access requests, and audit delivery health.
6. Configure weekly audit delivery only after email settings are verified: `MEDIA_AUDIT_REPORT_EMAIL_ENABLED=1`, `MEDIA_AUDIT_REPORT_DELIVERY_EMAIL=<ops-email>`, and `MEDIA_SCHEDULED_JOBS_ENABLED=1`.
