# P7 Part 04 Context — Document Governance UI, Usage Guardrails, Public Download Counters, Derivative Queue

Date: 2026-06-15
Base source: `saas_website_source_p7_part03_20260615.zip`
Output source: `saas_website_source_p7_part04_20260615.zip`

## Scope completed

P7 Part 04 extends the P7 media/document lifecycle layer with administrator-facing controls and safer production boundaries:

1. Document manager option catalog for category picker, lifecycle choices, and owner choices.
2. Admin document controls for category, owner, lifecycle status, review due date, and expiry date.
3. Usage inspection before delete/archive.
4. Safer archive endpoint that soft-archives unreferenced assets and blocks referenced assets unless explicitly forced.
5. Public download tracking endpoint and counters.
6. Derivative-worker queue abstraction for responsive image variants.
7. Frontend document manager integration for category/owner/review/expiry controls, usage warnings, archive, public counters, and derivative queue action.
8. Public document page now uses the public download endpoint so counters are recorded.

## Backend files changed/added

### Models and migrations

- `apps/api/apps/documents/models.py`
  - Added `FileAsset.public_download_count`.
  - Added `FileAsset.last_public_downloaded_at`.
  - Added lifecycle event types:
    - `public_downloaded`
    - `derivatives_queued`

- `apps/api/apps/documents/migrations/0004_asset_public_download_derivative_events.py`
  - Adds the two public download fields.
  - Updates `DocumentLifecycleEvent.event_type` choices.

### Usage impact guardrails

- `apps/api/apps/documents/usage.py`
  - Added `asset_usage_details(asset)` and `asset_usage_payload(asset)`.
  - Detects references from:
    - branding logo/favicon
    - academic calendar files
    - faculty/staff profile photos
    - notices
    - gallery images
    - public navigation document links
    - website footer document links
    - UGC disclosure documents
    - homepage section JSON content/layout/source query
    - reusable content blocks and linked assets
    - public page structured content/layout/body
  - Returns `can_delete`, `can_archive`, usage rows, and warnings.

### Derivative queue abstraction

- `apps/api/apps/documents/derivatives.py`
  - Added `derivative_worker_policy()`.
  - Added `queue_asset_derivatives(asset, actor=None, force=False)`.
  - Added `queue_due_derivatives(tenant=None, force=False)`.
  - Current implementation intentionally queues metadata only. It does not generate derivative files yet.

- `apps/api/apps/documents/management/commands/queue_document_derivatives.py`
  - Management command for queuing due responsive-image derivatives.

### Serializers / lifecycle payloads / catalog

- `apps/api/apps/documents/lifecycle.py`
  - Asset snapshot/governance payloads now include public download count and last public download timestamp.

- `apps/api/apps/documents/serializers.py`
  - Admin document payload now exposes public download count/timestamp.
  - Public document payload now exposes `public_download_url`, public download count, and last public download timestamp.

- `apps/api/apps/documents/media_manager.py`
  - Catalog now exposes derivative-worker policy.

### API views and routes

- `apps/api/apps/documents/views.py`
  - Added `DocumentManagerOptionsView` at `GET /api/v1/documents/options/`.
  - Added `FileAssetUsageView` at `GET /api/v1/documents/<id>/usage/`.
  - Added `FileAssetArchiveView` at `POST /api/v1/documents/<id>/archive/`.
  - Added `FileAssetDerivativeQueueView` at `POST /api/v1/documents/<id>/derivatives/queue/`.
  - Added `PublicDocumentDownloadView` at `GET /api/v1/public/<tenant_slug>/documents/<id>/download/`.
  - Updated hard delete to block deletion when `asset_usage_payload()` reports references.

- `apps/api/apps/documents/urls.py`
  - Registered all new endpoints.

## Frontend files changed

- `apps/web/src/lib/document-admin.ts`
  - Added document manager options client.
  - Added usage API client.
  - Added archive API client.
  - Added derivative queue API client.
  - Added public download count/timestamp typings.
  - Added category support in update/upload payloads.

- `apps/web/src/lib/public-site.ts`
  - Public document type now includes public download URL, count, and timestamp.

- `apps/web/src/app/[tenantSlug]/documents/page.tsx`
  - Public document links now prefer `public_download_url`, so public downloads are counted.
  - Shows public download counters where available.

- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
  - Loads categories and owner options from backend.
  - Upload and edit forms use real document categories.
  - Edit form supports owner, lifecycle status, review due date, expiry date, and category.
  - Archive action uses soft archive endpoint.
  - Delete action checks usage first and blocks destructive delete when references exist.
  - Image assets can queue derivative generation.
  - Shows category, lifecycle, review/expiry, owner, and public-download signals.

## Tests added

- `apps/api/tests/production_media_lifecycle/test_document_usage_public_download_derivatives.py`
  - Covers document manager options.
  - Covers public download counter and lifecycle event.
  - Covers usage endpoint blocking delete/archive for referenced assets.
  - Covers soft archive for unreferenced document.
  - Covers derivative queue status update and lifecycle event.

## Verification completed in sandbox

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Could not run Django tests in this sandbox because Django is not installed:

```text
ModuleNotFoundError: No module named 'django'
```

Frontend checks were attempted:

```bash
tsc --noEmit --pretty false
npm run build
```

They could not be completed because the sandbox does not have `node_modules`, Next.js, React types, or the `next` binary installed. The TypeScript output was dominated by missing Next/React module/type errors, not by duplicate identifiers or syntax errors in the files changed in this part.

## Important notes for local testing

Run from your local environment after applying the source ZIP or patch ZIP:

```bash
cd apps/api
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle.test_document_usage_public_download_derivatives --settings=config.settings.local_sqlite
```

Then run frontend checks from `apps/web` after dependencies are installed:

```bash
npm install
npm run typecheck
npm run build
```

If `npm run typecheck` is not defined in `package.json`, run:

```bash
tsc --noEmit
```

## Next recommended work

P7 Part 05 should focus on real derivative generation/storage and production file delivery:

1. Real thumbnail/responsive derivative generation worker.
2. Derivative storage paths and cleanup on replacement/archive/delete.
3. Signed URL provider implementations for S3/GCS.
4. Public CDN/cache-control policy for stable public files.
5. Bulk media maintenance commands: orphan detection, missing file detection, derivative rebuild, metadata repair.
6. Admin dashboard for download analytics and stale/expired document queues.
