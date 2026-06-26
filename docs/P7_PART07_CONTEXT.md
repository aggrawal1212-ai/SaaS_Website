# P7 Part 07 Context — Celery/Beat Wiring, Storage Health, Direct Upload Prep, and Media Audit Export

Date: 2026-06-15  
Base source: `saas_website_source_p7_part06_20260615.zip`  
Output source: `saas_website_source_p7_part07_20260615.zip`

## Scope completed

P7 Part 07 continues the media/document lifecycle work after Part 06. This part moves the media subsystem from a local-only job queue toward production deployment wiring while keeping local development safe and usable.

Completed work:

1. Added Celery beat schedule wiring for recurring media jobs.
2. Added Docker Compose `beat` service and worker environment defaults for media job dispatch.
3. Added scheduled task wrappers for:
   - queued media job processing
   - document lifecycle review/expiry scan
   - archived media physical purge
   - image derivative job queueing
4. Added storage provider health payload for local/S3/GCS readiness.
5. Added direct-to-cloud upload preparation contract and persistence table.
6. Added direct-upload APIs for preparation, listing, and completion.
7. Added media lifecycle event listing/export endpoint with CSV export.
8. Updated document manager UI with:
   - storage health status
   - direct-upload preparation panel
   - recent lifecycle audit panel
   - CSV export link
   - restricted-file access policy note
9. Added management command and production check script for media storage health.
10. Added tests for storage health, direct-upload preparation, lifecycle audit export, and scheduled task wrappers.

## Backend files changed/added

### Models and migration

- `apps/api/apps/documents/models.py`
  - Added `DirectUploadSession` model with provider, status, object path, upload URL/fields, policy, expiry, completion, and asset linkage.

- `apps/api/apps/documents/migrations/0007_direct_upload_sessions.py`
  - Migration for `DirectUploadSession`.

### Direct upload and storage health

- `apps/api/apps/documents/direct_uploads.py`
  - Validates direct-upload intent without receiving binary bytes.
  - Blocks dangerous extensions/MIME types using the existing P7 upload policy constants.
  - Creates provider-specific object paths.
  - Returns unsupported sessions for local storage or incomplete cloud configuration.
  - Generates S3 presigned POSTs when S3 settings and SDK are available.
  - Generates GCS signed PUT URLs when GCS settings and SDK are available.
  - Completes a prepared session by creating the `FileAsset` metadata row.

- `apps/api/apps/documents/storage_health.py`
  - Reports local/default storage write health.
  - Reports S3/GCS bucket and SDK readiness.
  - Reports signed URL, cache-control, write-storage, CDN, and direct-upload policy state.

- `apps/api/apps/documents/maintenance.py`
  - Maintenance payload now includes `storage_provider` health.

### Scheduled jobs / Celery

- `apps/api/apps/documents/tasks.py`
  - Added plain-Python scheduled wrappers plus optional Celery task decorators:
    - `documents.process_media_jobs`
    - `documents.flag_due_lifecycle`
    - `documents.purge_archived_media`
    - `documents.queue_due_derivatives`

- `apps/api/config/settings/base.py`
  - Added media schedule settings:
    - `MEDIA_SCHEDULED_JOBS_ENABLED`
    - `MEDIA_PROCESS_JOBS_INTERVAL_SECONDS`
    - `MEDIA_QUEUE_DERIVATIVES_INTERVAL_SECONDS`
    - `MEDIA_LIFECYCLE_SCAN_INTERVAL_SECONDS`
    - `MEDIA_ARCHIVE_PURGE_INTERVAL_SECONDS`
  - Added direct-upload settings:
    - `MEDIA_DIRECT_UPLOADS_ENABLED`
    - `MEDIA_DIRECT_UPLOAD_MAX_BYTES`
    - `MEDIA_DIRECT_UPLOAD_TTL_SECONDS`
  - Conditionally adds P7 media jobs to `CELERY_BEAT_SCHEDULE` when scheduled jobs are enabled.

- `docker-compose.yml`
  - Added `beat` service.
  - Worker and beat services set `MEDIA_JOBS_DISPATCH_MODE=celery`.

- `.env.example`
  - Added media schedule and direct-upload environment variables.

### API and serializers

- `apps/api/apps/documents/serializers.py`
  - Added `DirectUploadSessionSerializer`.

- `apps/api/apps/documents/views.py`
  - Added `MediaStorageHealthView`:
    - `GET /api/v1/documents/storage/health/`
  - Added `DirectUploadSessionListCreateView`:
    - `GET /api/v1/documents/direct-uploads/`
    - `POST /api/v1/documents/direct-uploads/`
  - Added `DirectUploadSessionCompleteView`:
    - `POST /api/v1/documents/direct-uploads/<id>/complete/`
  - Added `DocumentLifecycleAuditView`:
    - `GET /api/v1/documents/lifecycle-events/`
    - `GET /api/v1/documents/lifecycle-events/?format=csv`
  - Document manager options now include restricted-access policy flags.

- `apps/api/apps/documents/urls.py`
  - Registered the new routes.

### Commands and scripts

- `apps/api/apps/documents/management/commands/media_storage_health.py`
  - Prints the media storage health payload as JSON.

- `infra/scripts/production_p7_media_check.sh`
  - Runs Django check, migration dry-run, storage health, job processor, and archive purge smoke checks.

## Frontend files changed

- `apps/web/src/lib/document-admin.ts`
  - Added typings and API helpers for:
    - storage health
    - direct-upload sessions
    - lifecycle events
    - CSV export URL
  - Extended document manager options and maintenance payload types.

- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
  - Loads storage health, direct-upload sessions, and lifecycle events.
  - Displays storage/direct-upload readiness.
  - Adds direct-upload preparation from the selected file metadata.
  - Shows recent direct-upload sessions and completion action.
  - Shows recent media lifecycle events with CSV export link.
  - Shows restricted-document access behaviour in the admin UI.

## Tests added

- `apps/api/tests/production_media_lifecycle/test_media_part07_cloud_jobs_audit.py`
  - Storage health endpoint reports direct-upload policy.
  - Local direct-upload preparation returns an unsupported tracked session.
  - S3 direct-upload service produces a prepared/unsupported/failed tracked session depending on SDK/runtime availability.
  - Lifecycle audit JSON and CSV endpoints are tenant-scoped.
  - Scheduled task wrappers return aggregate payloads.

## Verification completed in sandbox

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Django runtime tests could not be run in this sandbox because Django and Django REST Framework are not installed in the execution environment.

Frontend build/type checks could not run because `node_modules`, Next.js, and React typings are absent in the sandbox.

## Local testing commands

After applying this source/patch locally:

```bash
cd apps/api
pip install -r requirements/local.txt
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle.test_media_part07_cloud_jobs_audit --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle --settings=config.settings.local_sqlite
python manage.py media_storage_health --settings=config.settings.local_sqlite
python manage.py process_media_jobs --settings=config.settings.local_sqlite
```

Celery/beat local deployment check:

```bash
docker compose up db redis api worker beat web
```

Production-style P7 media check:

```bash
bash infra/scripts/production_p7_media_check.sh
```

Frontend check:

```bash
cd apps/web
npm install
npm run build
```

## Important implementation notes

1. `MEDIA_SCHEDULED_JOBS_ENABLED=0` by default so local development does not unexpectedly run recurring jobs.
2. Enable scheduled media jobs by setting `MEDIA_SCHEDULED_JOBS_ENABLED=1` and running the new `beat` service.
3. Direct uploads are disabled by default and are intentionally unsupported for local storage. Local development should continue using normal multipart uploads.
4. S3/GCS direct upload support is preparation-level and depends on production credentials, bucket settings, and SDK availability.
5. Direct-upload completion creates the `FileAsset` metadata row after the provider upload. In production, object existence and malware scan callbacks should be tightened before broad public rollout.
6. CSV lifecycle export uses the same authenticated tenant-scoped API boundary as the document manager.

## Next recommended work

P7 Part 08 should focus on closing the remaining production gaps:

1. Provider object-existence verification and malware-scan callback for direct-upload completion.
2. Tenant-specific storage quotas and per-category upload limits.
3. Bulk media actions: reassign owner/category, bulk archive, bulk derivative retry.
4. CDN invalidation hooks for replaced public assets.
5. Role-scoped restricted-document access review workflow.
6. Media/document analytics dashboard with download trends by category and file type.
