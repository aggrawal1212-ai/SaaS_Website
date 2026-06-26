# P7 Part 05 Context — Real Derivative Generation, Storage Delivery Policy, and Media Maintenance

Date: 2026-06-15  
Base source: `saas_website_source_p7_part04_20260615.zip`  
Output source: `saas_website_source_p7_part05_20260615.zip`

## Scope completed

P7 Part 05 converts the Part 04 derivative queue scaffold into a production-facing media delivery layer:

1. Optional Pillow-based real image derivative generation.
2. Generated derivative file storage through Django `default_storage`.
3. Derivative cleanup on archive/delete/replacement/visibility path changes.
4. S3/GCS signed URL adapter boundaries using optional cloud SDKs.
5. CDN and cache-control policy for public file delivery.
6. Bulk media maintenance inspection and repair helpers.
7. Management commands for derivative generation and media maintenance.
8. Admin API endpoints and frontend controls for derivative generation and health status.
9. New tests for generation, cleanup, maintenance payloads, and CDN/cache-control policy.

## Backend files changed/added

### Derivative generation

- `apps/api/apps/documents/derivatives.py`
  - Replaced metadata-only queue implementation with an optional Pillow-backed generator.
  - Added `generate_asset_derivatives(asset, actor=None, force=False)`.
  - Added `generate_due_derivatives(tenant=None, force=False)`.
  - Added `cleanup_asset_derivatives(asset, actor=None, save=True, reason="...")`.
  - Queue now supports re-queueing planned, failed, missing, cleaned variants.
  - Generation writes derivative files using Django `default_storage`.
  - Generation metadata records `status`, `storage_path`, `url`, `size_bytes`, `generated_at`, `source_checksum`, and worker mode.
  - Unsupported or unavailable Pillow states are explicit: `pillow_not_installed`, `unsupported_image_type`, `source_missing`.

### Storage URL/CDN policy

- `apps/api/apps/documents/storage_urls.py`
  - Added CDN-aware public URL delivery via `MEDIA_CDN_BASE_URL`.
  - Added cache-control policy payloads.
  - Added S3 signed URL adapter using optional `boto3`.
  - Added GCS signed URL adapter using optional `google-cloud-storage`.
  - Cloud providers now report concrete statuses: `s3_bucket_not_configured`, `s3_sdk_missing`, `s3_signed_url`, `gcs_bucket_not_configured`, `gcs_sdk_missing`, `gcs_signed_url`, etc.
  - Local storage still returns direct local URLs and does not pretend they are signed.

### Media maintenance

- `apps/api/apps/documents/maintenance.py`
  - Added media health summaries.
  - Added derivative status aggregation.
  - Added missing source file detection.
  - Added missing generated derivative detection.
  - Added orphan derivative file detection for local/default storage.
  - Added metadata repair helper.
  - Added bulk maintenance action dispatcher.

### Lifecycle/schema

- `apps/api/apps/documents/models.py`
  - Added lifecycle event choices:
    - `derivatives_generated`
    - `derivatives_failed`
    - `derivatives_cleaned`
    - `metadata_repaired`

- `apps/api/apps/documents/migrations/0005_derivative_maintenance_event_types.py`
  - Migration for the new lifecycle event choices.

- `apps/api/apps/documents/lifecycle.py`
  - Governance payload now includes derivative status summary.

- `apps/api/apps/documents/serializers.py`
  - Public/admin media URLs now use CDN-aware public delivery URL helper.
  - Public governance payload includes derivative status.

### Services and cleanup hooks

- `apps/api/apps/documents/services.py`
  - `delete_asset_file()` now cleans derivative files first.
  - `replace_asset_file()` cleans stale derivatives before replacing the binary.
  - `change_asset_visibility()` cleans/regenerates derivative metadata when moving between public/private storage paths.

### Views/routes

- `apps/api/apps/documents/views.py`
  - Added `DocumentMaintenanceView` at `GET/POST /api/v1/documents/maintenance/`.
  - Added `FileAssetDerivativeGenerateView` at `POST /api/v1/documents/<id>/derivatives/generate/`.
  - Archive flow now cleans generated derivatives before marking archived.

- `apps/api/apps/documents/urls.py`
  - Registered maintenance and derivative generation endpoints.

### Commands

- `apps/api/apps/documents/management/commands/generate_document_derivatives.py`
  - Generates queued/planned image derivatives, optionally scoped by `--tenant` and `--force`.

- `apps/api/apps/documents/management/commands/media_maintenance.py`
  - Actions:
    - `inspect_storage`
    - `queue_derivatives`
    - `generate_derivatives`
    - `repair_metadata`
  - Supports `--tenant`, `--fix`, `--force`, and `--json`.

- `apps/api/apps/documents/management/commands/queue_document_derivatives.py`
  - Added `--tenant` support.

### Settings/dependencies

- `apps/api/config/settings/base.py`
  - Added media storage/delivery settings:
    - `MEDIA_STORAGE_BACKEND`
    - `MEDIA_SIGNED_URL_TTL_SECONDS`
    - `MEDIA_CDN_BASE_URL`
    - `MEDIA_PUBLIC_CACHE_SECONDS`
    - `MEDIA_DERIVATIVE_CACHE_SECONDS`
    - `MEDIA_PRIVATE_CACHE_CONTROL`
    - `MEDIA_DERIVATIVE_WORKER_MODE`
    - `MEDIA_DERIVATIVE_DEFAULT_FORMAT`
    - `MEDIA_DERIVATIVE_QUALITY`
    - `MEDIA_S3_BUCKET`
    - `MEDIA_S3_REGION`
    - `MEDIA_GCS_BUCKET`

- `apps/api/requirements/base.txt`
  - Added `Pillow>=10.0`.

- `apps/api/requirements/production.txt`
  - Added optional production provider SDKs:
    - `boto3>=1.34`
    - `google-cloud-storage>=2.16`

## Frontend files changed

- `apps/web/src/lib/document-admin.ts`
  - Added derivative status types.
  - Added maintenance payload/client.
  - Added derivative generation API client.
  - Extended download payload with cache-control/CDN/provider fields.
  - Extended storage policy typings.

- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
  - Loads media maintenance health payload.
  - Shows derivative queue/generation metrics.
  - Shows media delivery health card.
  - Shows derivative status per asset.
  - Adds “Generate derivatives” action next to “Queue derivatives”.
  - Download action now reports provider/CDN readiness.

## Tests added

- `apps/api/tests/production_media_lifecycle/test_derivative_generation_maintenance.py`
  - Generates derivatives and verifies files are written.
  - Verifies derivative lifecycle event creation.
  - Verifies archive cleans generated derivative files.
  - Verifies maintenance endpoint payload.
  - Verifies CDN/cache-control payload when `MEDIA_CDN_BASE_URL` is configured.

## Verification completed in sandbox

Passed:

```bash
python3 -m compileall -q apps/api/apps apps/api/config apps/api/tests
python3 -m py_compile apps/api/apps/documents/derivatives.py apps/api/apps/documents/maintenance.py apps/api/apps/documents/storage_urls.py apps/api/apps/documents/views.py apps/api/apps/documents/services.py
```

Django tests could not run in this sandbox because Django is not installed:

```text
ModuleNotFoundError: No module named 'django'
```

Frontend build/type checks could not be run because `node_modules`, Next.js, and React typings are not installed in this sandbox.

## Local testing commands

Run after applying this source/patch and installing dependencies:

```bash
cd apps/api
pip install -r requirements/local.txt
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle.test_derivative_generation_maintenance --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle --settings=config.settings.local_sqlite
```

Derivative commands:

```bash
python manage.py queue_document_derivatives --tenant abc --settings=config.settings.local_sqlite
python manage.py generate_document_derivatives --tenant abc --settings=config.settings.local_sqlite
python manage.py media_maintenance --tenant abc --action inspect_storage --json --settings=config.settings.local_sqlite
python manage.py media_maintenance --tenant abc --action repair_metadata --fix --settings=config.settings.local_sqlite
```

Frontend checks:

```bash
cd apps/web
npm install
npm run build
```

## Important implementation notes

1. The generator is intentionally optional-Pillow friendly. In production/local after installing the updated requirements it should generate real derivatives. If Pillow is missing, the API returns a clear `pillow_not_installed` reason and marks variants as blocked instead of pretending generation succeeded.
2. Local storage does not produce enforceable signed URLs. S3/GCS signing is implemented only when provider SDKs and bucket settings are installed/configured.
3. CDN delivery is activated by `MEDIA_CDN_BASE_URL`; public URLs and public derivative URLs use that base when configured.
4. Archive/delete/replacement cleanup removes derivative objects referenced by asset metadata. Orphan detection is currently best-effort for local/default storage.

## Next recommended work

P7 Part 06 should focus on production-grade background processing and file governance:

1. Celery task wrappers for derivative generation/repair/cleanup.
2. Async job status table for media tasks.
3. Admin queue screen for failed/blocked derivative jobs.
4. S3/GCS write-storage adapters, not just signed-read adapters.
5. Retention policy for archived source files and previous versions.
6. Media access logs/download analytics dashboard by category, owner, and date range.
7. Permission hardening for restricted documents with per-role access rules.
