# P7 Part 10 Context — Document review reminders, metadata CSV, provider checklist, direct-upload event completion

## Source baseline

Started from `saas_website_source_p7_part09_20260615.zip` and continued the P7 media/document production-hardening track.

## Implemented in P7 Part 10

### 1. Document owner review/expiry reminders

Added `apps/api/apps/documents/review_reminders.py`.

Capabilities:

- Finds active/current `FileAsset` rows with `review_due_at` or `expires_at` inside a configurable window.
- Creates idempotent in-app `Notification` rows for document owners, uploaders, and tenant users with document management permissions.
- Creates document lifecycle events using `DocumentLifecycleEvent.EventType.REVIEW_REMINDER_SENT`.
- Supports dry-run preview.

New API:

- `GET /api/v1/documents/review-reminders/?window_days=14` — dry-run preview.
- `POST /api/v1/documents/review-reminders/` — creates notifications unless `dry_run=true`.

New management command:

- `python manage.py send_document_review_reminders --dry-run`
- `python manage.py send_document_review_reminders --tenant <slug> --window-days 14`

New Celery task wrapper:

- `documents.send_review_reminders`

New settings:

- `DOCUMENT_REVIEW_REMINDERS_ENABLED`
- `DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS`
- `DOCUMENT_REVIEW_REMINDER_INTERVAL_SECONDS`

### 2. Bulk document metadata CSV import/export

Added `apps/api/apps/documents/metadata_io.py`.

Export columns:

- `id`
- `original_filename`
- `category_key`
- `visibility`
- `lifecycle_status`
- `document_owner_email`
- `review_due_at`
- `expires_at`
- `title`
- `alt_text`
- `caption`
- `tags`
- `notes`
- `asset_type`
- read-only reference fields such as backend, size, download count, timestamps

Import updates only safe governance/metadata fields. It does not trust CSV for storage path, checksum, backend, file size, or download counters.

New API:

- `GET /api/v1/documents/metadata-csv/` — exports CSV.
- `GET /api/v1/documents/metadata-csv/?template=1` — blank template.
- `POST /api/v1/documents/metadata-csv/` — imports uploaded CSV, with `dry_run=1` supported.

New management commands:

- `python manage.py export_document_metadata --tenant <slug> --output document-metadata.csv`
- `python manage.py import_document_metadata document-metadata.csv --tenant <slug> --dry-run`

Lifecycle events:

- `METADATA_EXPORTED`
- `METADATA_IMPORTED`

### 3. Provider setup checklist

Added `apps/api/apps/documents/provider_setup.py`.

The checklist checks readiness for:

- storage backend
- S3/GCS bucket settings
- direct uploads
- object-existence verification
- scanner callback secrets
- provider event webhook secret
- CDN invalidation provider/dry-run
- Celery/media scheduled jobs
- storage lifecycle settings
- tenant quota
- billing hook
- deployment documentation

New API:

- `GET /api/v1/documents/provider-checklist/`

New management command:

- `python manage.py media_provider_checklist --pretty`

### 4. Provider event-driven direct-upload completion

Added `apps/api/apps/documents/direct_upload_events.py`.

Capabilities:

- Accepts explicit payloads with `session_id` or `storage_path`.
- Accepts AWS S3 event notifications using `Records[0].s3.object.key`.
- Accepts GCS/Eventarc-style payloads using `data.name`, `name`, or `objectId`.
- Verifies uploaded object exists in configured storage.
- Records provider event metadata on `DirectUploadSession`.
- Optionally records scan status from event payload.
- Optionally auto-completes the direct-upload session when `MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT=1`.

New API:

- `POST /api/v1/documents/direct-uploads/provider-event-webhook/`

New `DirectUploadSession` fields:

- `provider_event_reference`
- `provider_event_payload`
- `provider_event_completed_at`

New migration:

- `apps/api/apps/documents/migrations/0010_document_owner_reminders_direct_event.py`

New settings:

- `MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED`
- `MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET`
- `MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT`

Lifecycle event:

- `DIRECT_UPLOAD_EVENT_COMPLETED`

### 5. Frontend document manager updates

Updated:

- `apps/web/src/lib/document-admin.ts`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`

Added UI panels/actions for:

- owner review reminder preview/send
- metadata CSV export/template/import dry-run/apply
- provider setup checklist summary
- provider event status shown in direct-upload sessions

### 6. Production runbook and smoke script

Added:

- `docs/P7_PRODUCTION_CLOUD_MEDIA_DEPLOYMENT.md`

Updated:

- `infra/scripts/production_p7_media_check.sh`

The script now also runs:

- `media_provider_checklist --pretty`
- `send_document_review_reminders --dry-run`

### 7. Tests added

Added:

- `apps/api/tests/production_media_lifecycle/test_media_part10_operations.py`

Coverage includes:

- reminder notification creation and idempotency
- reminder dry-run endpoint
- metadata CSV export/import
- provider checklist endpoint
- provider event webhook auto-completion of a verified direct-upload session

## Verification performed here

Passed:

```bash
python3 -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Could not run Django checks/tests because Django/DRF are not installed in this sandbox.

Could not run frontend type/build checks because `node_modules`, Next.js, and React typings are absent in this sandbox.

## Files changed or added

- `.env.example`
- `apps/api/apps/documents/models.py`
- `apps/api/apps/documents/migrations/0010_document_owner_reminders_direct_event.py`
- `apps/api/apps/documents/direct_uploads.py`
- `apps/api/apps/documents/direct_upload_events.py`
- `apps/api/apps/documents/metadata_io.py`
- `apps/api/apps/documents/provider_setup.py`
- `apps/api/apps/documents/review_reminders.py`
- `apps/api/apps/documents/serializers.py`
- `apps/api/apps/documents/tasks.py`
- `apps/api/apps/documents/urls.py`
- `apps/api/apps/documents/views.py`
- `apps/api/apps/documents/management/commands/send_document_review_reminders.py`
- `apps/api/apps/documents/management/commands/media_provider_checklist.py`
- `apps/api/apps/documents/management/commands/export_document_metadata.py`
- `apps/api/apps/documents/management/commands/import_document_metadata.py`
- `apps/api/config/settings/base.py`
- `apps/api/tests/production_media_lifecycle/test_media_part10_operations.py`
- `apps/web/src/lib/document-admin.ts`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
- `docs/P7_PRODUCTION_CLOUD_MEDIA_DEPLOYMENT.md`
- `infra/scripts/production_p7_media_check.sh`

## Next recommended work — P7 Part 11

Focus on closing the remaining production-media loop:

1. Add actual email delivery attempts for document review reminders, not just in-app notifications.
2. Add approval workflow for metadata CSV imports so bulk changes can be staged, reviewed, and applied.
3. Add direct-upload multipart-resume policy and cleanup for abandoned direct upload sessions.
4. Add provider-specific scanner integration examples for ClamAV/Lambda/Cloud Run.
5. Add dashboard detail modal for provider checklist groups instead of summary-only display.
6. Add audit export for metadata import batches and reminder runs.
7. Add S3/GCS IAM policy templates to the deployment docs.
