# P7 Part 06 Context — Media Job Queue, Restricted Access, and Archive Retention

Date: 2026-06-15  
Base source: `saas_website_source_p7_part05_20260615.zip`  
Output source: `saas_website_source_p7_part06_20260615.zip`

## Scope completed

P7 Part 06 adds the production background-processing and governance boundary that was deliberately left as a scaffold in P7 Part 05.

Completed work:

1. Added a tenant-scoped `MediaJob` table for asynchronous media work.
2. Added a local worker path that can process queued jobs without Celery.
3. Added optional Celery dispatch hooks without making Celery mandatory for local development.
4. Added media job listing, retry, and immediate-run admin endpoints.
5. Added async derivative-generation job creation from the document manager.
6. Added restricted-document download enforcement beyond the generic private-document permission.
7. Added archive retention fields and physical purge tracking.
8. Added purge command and maintenance action for expired archived media files.
9. Added storage write policy metadata for local/S3/GCS readiness.
10. Updated admin frontend to show media jobs, queue async derivative work, retry failed jobs, run jobs locally, and show archive retention status.
11. Added tests covering media jobs, retry, restricted downloads, and archive purge behavior.

## Backend files changed/added

### Models and migration

- `apps/api/apps/documents/models.py`
  - Added `archived_at`, `archive_retention_until`, and `physical_deleted_at` fields to `FileAsset`.
  - Added media job lifecycle events:
    - `media_job_queued`
    - `media_job_started`
    - `media_job_retried`
    - `media_job_completed`
    - `media_job_failed`
    - `archive_purged`
  - Added `MediaJob` model with job type, status, priority, attempts, payload, result, timing, tenant, asset, and creator metadata.

- `apps/api/apps/documents/migrations/0006_media_jobs_retention_restricted.py`
  - Migration for archive retention fields, lifecycle event choices, and the new `MediaJob` model.

### Media job queue

- `apps/api/apps/documents/jobs.py`
  - Added policy payload for media jobs.
  - Added queue/list/summary helpers.
  - Added local execution through `process_queued_media_jobs()`.
  - Added retry support for failed/cancelled jobs.
  - Added job execution handlers for:
    - derivative queue
    - derivative generation
    - metadata repair
    - archived-file purge

- `apps/api/apps/documents/celery_tasks.py`
  - Optional Celery task shim.
  - If Celery is installed/configured, queued jobs can be dispatched to `documents.run_media_job`.
  - If Celery is absent, imports still remain safe for local development.

### Archive retention and storage write policy

- `apps/api/apps/documents/services.py`
  - Uploads now set `storage_backend` from `MEDIA_STORAGE_BACKEND` and still write through Django `default_storage`.
  - Added `storage_write_policy_payload()`.
  - Added archive retention helpers:
    - `apply_archive_retention()`
    - `physical_delete_archived_asset_file()`
    - `purge_archived_asset_files()`
  - Delete/physical purge now tracks `physical_deleted_at`.

- `apps/api/apps/documents/storage_urls.py`
  - Storage policy payload now includes write-storage readiness and configured provider settings.

- `apps/api/apps/documents/maintenance.py`
  - Maintenance payload now reports archived files still retained and archived files already physically deleted.

- `apps/api/apps/documents/lifecycle.py`
  - Governance payload now reports archive retention/purge status.

### Serializers, routes, and views

- `apps/api/apps/documents/serializers.py`
  - Admin file serializer now exposes archive retention fields.
  - Added `MediaJobSerializer`.

- `apps/api/apps/documents/views.py`
  - Private download endpoint now blocks restricted documents unless the user is the owner/uploader or has `documents.view_restricted`.
  - Archive flow now applies retention metadata.
  - Maintenance endpoint supports `purge_archived_files` and requires archive permission for that destructive action.
  - Added async derivative job endpoint:
    - `POST /api/v1/documents/<id>/derivatives/jobs/`
  - Added media job endpoints:
    - `GET /api/v1/documents/jobs/`
    - `POST /api/v1/documents/jobs/<id>/retry/`
    - `POST /api/v1/documents/jobs/<id>/run/`

- `apps/api/apps/documents/urls.py`
  - Registered the new media job and async derivative routes.

### Commands

- `apps/api/apps/documents/management/commands/process_media_jobs.py`
  - Runs queued jobs locally, optionally tenant-scoped and limit-scoped.

- `apps/api/apps/documents/management/commands/purge_archived_media.py`
  - Physically deletes archived media files after retention, optionally tenant-scoped, forced, and limit-scoped.

### RBAC/settings

- `apps/api/apps/rbac/catalog.py`
  - Added `documents.view_restricted`.
  - Granted to high-trust roles such as master support/admin, tenant admin, disclosure approver, and IQAC admin.

- `apps/api/config/settings/base.py`
  - Added:
    - `MEDIA_JOBS_ENABLED`
    - `MEDIA_JOBS_DISPATCH_MODE`
    - `MEDIA_JOB_BATCH_SIZE`
    - `MEDIA_JOB_MAX_ATTEMPTS`
    - `MEDIA_ARCHIVE_RETENTION_DAYS`

- `.env.example`
  - Added media job/storage/retention environment variables.

## Frontend files changed

- `apps/web/src/lib/document-admin.ts`
  - Added archive retention typings.
  - Added media job typings and API client helpers.
  - Extended maintenance payload with job and archive-purge metrics.

- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
  - Fetches media job summaries and recent media jobs.
  - Shows queued/failed media job counts.
  - Adds a “Recent media jobs” panel.
  - Supports “Generate async” for image derivative work.
  - Supports “Run now” and “Retry” for media jobs.
  - Shows retained archived-file counts and archive retention dates.

## Tests added

- `apps/api/tests/production_media_lifecycle/test_media_jobs_retention_restricted.py`
  - Async derivative job endpoint creates a queued `MediaJob`.
  - Local job runner processes queued derivative-queue jobs.
  - Failed media jobs can be retried from the API.
  - Restricted document downloads require owner/uploader access or `documents.view_restricted`.
  - Archived files receive retention metadata and can be physically purged when retention has expired.

## Verification completed in sandbox

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Django runtime checks/tests could not run in this sandbox because Django is not installed:

```text
ModuleNotFoundError: No module named 'django'
```

Frontend build/type checks could not run because `node_modules`, Next.js, and React typings are absent in this sandbox.

## Local testing commands

Run after applying this source/patch in your local environment:

```bash
cd apps/api
pip install -r requirements/local.txt
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle.test_media_jobs_retention_restricted --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle --settings=config.settings.local_sqlite
```

Media job commands:

```bash
python manage.py process_media_jobs --settings=config.settings.local_sqlite
python manage.py process_media_jobs --tenant your-tenant-slug --limit 25 --settings=config.settings.local_sqlite
python manage.py purge_archived_media --tenant your-tenant-slug --settings=config.settings.local_sqlite
python manage.py purge_archived_media --tenant your-tenant-slug --force --settings=config.settings.local_sqlite
```

Frontend checks:

```bash
cd apps/web
npm install
npm run build
```

## Important implementation notes

1. This part does not require Celery. Local development can run queued jobs through `python manage.py process_media_jobs`.
2. Celery dispatch is intentionally optional and guarded. Production can set `MEDIA_JOBS_DISPATCH_MODE=celery` after broker/worker configuration is ready.
3. Upload writes still use Django `default_storage`; S3/GCS production writes require the matching storage backend class to be configured separately.
4. `MEDIA_ARCHIVE_RETENTION_DAYS` controls when archived files become eligible for physical deletion. Metadata stays in the database after the source object is purged.
5. Restricted documents are no longer covered only by `documents.view_private`; download requires owner/uploader status or the explicit `documents.view_restricted` permission.

## Next recommended work

P7 Part 07 should focus on production deployment hardening for the media subsystem:

1. Full Celery app/worker/beat configuration and Docker deployment wiring.
2. Periodic scheduled jobs for derivative generation, metadata repair, and archive purge.
3. S3/GCS write-storage backend configuration validation and health checks.
4. Direct-to-cloud upload preparation for large files.
5. Audit/export screen for media lifecycle events and job history.
6. Role-scoped UI controls for restricted-document ownership and access review.
