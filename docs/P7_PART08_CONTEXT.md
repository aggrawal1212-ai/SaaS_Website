# P7 Part 08 Context — Media Governance, Quotas, Direct Upload Verification, CDN Invalidation, Restricted Access Reviews

Date: 2026-06-15
Base source ZIP: `saas_website_source_p7_part07_20260615.zip`
Output source ZIP: `saas_website_source_p7_part08_20260615.zip`
Patch ZIP: `saas_website_p7_part08_patch_20260615.zip`

## Completed scope

P7 Part 08 extends the P7 media/document lifecycle layer beyond metadata-only direct-upload preparation. The implementation adds enforceable service/API boundaries for provider object verification, malware-scan callback state, tenant media quotas, bulk media actions, CDN invalidation queueing, restricted-document access review, and analytics.

### Backend implementation

1. **Direct upload verification and scan state**
   - Added provider object verification for local/default storage and optional S3/GCS SDK-backed object checks.
   - Direct-upload completion can now require object existence through `MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS`.
   - Direct-upload completion can require a clean scan result through `MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN`.
   - Added scan callback recording with optional shared-secret validation through `MEDIA_SCAN_CALLBACK_SHARED_SECRET`.
   - Direct-upload sessions now store verified object size, checksum, scan status, scan engine/reference, and scan completion timestamp.

2. **Tenant media quota enforcement**
   - Added `TenantMediaQuota` model.
   - Added configurable default quota settings for total bytes, total file count, public bytes, and private bytes.
   - Added quota checks to standard uploads, document uploads, replacements, and direct-upload preparation/completion.
   - Added quota usage payloads to manager options, maintenance payloads, and frontend admin UI.

3. **Bulk media/document actions**
   - Added a bulk document action endpoint for queueing derivatives and archiving selected safe/unreferenced assets.
   - Bulk actions return per-file results instead of failing the whole request silently.
   - Bulk actions write lifecycle events.

4. **CDN invalidation boundary**
   - Added `CDNInvalidationRequest` model.
   - Added provider-neutral invalidation queue service and processing command.
   - Public replacements and manual admin invalidation can queue invalidation paths.
   - Added CDN invalidation status to storage health and maintenance payloads.

5. **Restricted-document access review workflow**
   - Added `RestrictedDocumentAccessGrant` model.
   - Restricted downloads now allow either global `documents.view_restricted` permission or an active approved grant.
   - Added request, list, approve, deny, revoke, and expiry semantics.
   - Added restricted-access audit events.

6. **Media analytics and audit expansion**
   - Added analytics payload for downloads, uploads, public/private file counts, lifecycle event counts, and recent activity.
   - Added lifecycle event helper needed by the CSV/export endpoint.

7. **Operations tooling**
   - Added `process_cdn_invalidations` management command.
   - Updated `infra/scripts/production_p7_media_check.sh` to include CDN invalidation processing.

### Frontend implementation

1. Updated `apps/web/src/lib/document-admin.ts` with typed API helpers and payloads for:
   - media quota
   - media analytics
   - bulk actions
   - direct-upload verification/scan callback
   - CDN invalidation queue/list/process
   - restricted-document access requests/reviews

2. Updated `apps/web/src/app/dashboard/documents/document-management-client.tsx` with panels/actions for:
   - quota and analytics summary
   - CDN invalidation queue and processing
   - restricted-access review list
   - bulk queue visible image derivatives
   - manual CDN invalidation for public documents

### Important files changed or added

Backend:
- `apps/api/apps/documents/models.py`
- `apps/api/apps/documents/direct_uploads.py`
- `apps/api/apps/documents/quotas.py`
- `apps/api/apps/documents/cdn.py`
- `apps/api/apps/documents/access_reviews.py`
- `apps/api/apps/documents/analytics.py`
- `apps/api/apps/documents/maintenance.py`
- `apps/api/apps/documents/storage_health.py`
- `apps/api/apps/documents/serializers.py`
- `apps/api/apps/documents/views.py`
- `apps/api/apps/documents/urls.py`
- `apps/api/apps/documents/management/commands/process_cdn_invalidations.py`
- `apps/api/apps/documents/migrations/0008_media_quota_direct_scan_cdn_restricted_access.py`
- `apps/api/tests/production_media_lifecycle/test_media_part08_governance.py`

Frontend:
- `apps/web/src/lib/document-admin.ts`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`

Config/ops:
- `.env.example`
- `apps/api/config/settings/base.py`
- `infra/scripts/production_p7_media_check.sh`

## New settings

- `MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS`
- `MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN`
- `MEDIA_SCAN_CALLBACK_SHARED_SECRET`
- `MEDIA_TENANT_STORAGE_QUOTA_BYTES`
- `MEDIA_TENANT_FILE_QUOTA_COUNT`
- `MEDIA_TENANT_PUBLIC_QUOTA_BYTES`
- `MEDIA_TENANT_PRIVATE_QUOTA_BYTES`
- `MEDIA_QUOTA_WARNING_THRESHOLD_PERCENT`
- `MEDIA_CDN_INVALIDATION_PROVIDER`
- `MEDIA_CDN_INVALIDATION_ENABLED`
- `MEDIA_CDN_INVALIDATION_BATCH_SIZE`
- `MEDIA_ANALYTICS_DEFAULT_DAYS`
- `RESTRICTED_DOCUMENT_ACCESS_DEFAULT_DAYS`

## New API routes

- `GET /api/v1/documents/analytics/`
- `GET /api/v1/documents/quota/`
- `POST /api/v1/documents/bulk-actions/`
- `GET /api/v1/documents/cdn-invalidations/`
- `POST /api/v1/documents/cdn-invalidations/`
- `POST /api/v1/documents/cdn-invalidations/process/`
- `POST /api/v1/documents/direct-uploads/<uuid:pk>/verify/`
- `POST /api/v1/documents/direct-uploads/<uuid:pk>/scan-callback/`
- `POST /api/v1/documents/<uuid:pk>/restricted-access/`
- `GET /api/v1/documents/restricted-access/`
- `POST /api/v1/documents/restricted-access/<uuid:pk>/review/`

## Verification performed in this environment

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Could not run here:

```bash
python manage.py check --settings=config.settings.local_sqlite
python manage.py test apps.api.tests.production_media_lifecycle
```

Reason: Django and Django REST Framework are not installed in the sandbox.

Frontend build/type-check could not be verified here because `node_modules`, Next.js, React, and their type declarations are absent in the sandbox. The attempted checks fail at dependency resolution rather than project-specific runtime validation.

## Local verification commands for the next developer

From `apps/api` after installing backend dependencies:

```bash
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py check --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle --settings=config.settings.local_sqlite
python manage.py media_storage_health --settings=config.settings.local_sqlite
python manage.py process_cdn_invalidations --limit 10 --settings=config.settings.local_sqlite
```

From `apps/web` after installing frontend dependencies:

```bash
npm install
npm run lint
npm run typecheck
npm run build
```

## Notes and limitations

- Direct-upload object-existence enforcement defaults to enabled through settings, but provider verification for S3/GCS requires the optional provider SDKs and credentials.
- Clean scan enforcement is configurable. It should normally remain disabled until a real scanner callback service is deployed.
- CDN invalidation execution is currently provider-neutral/simulated. Real CloudFront/Cloud CDN invalidation adapters are the next production step.
- Quotas can be configured globally through environment variables and overridden per tenant through `TenantMediaQuota`.
- Bulk archive still respects usage protection and should not physically delete files.
- Restricted-document access grants are now enforced for downloads, but notification emails are not yet implemented.

## Recommended next work

P7 Part 09 should implement real provider execution for CDN invalidations and direct-upload scanner webhooks, cloud object-storage lifecycle rules, quota billing hooks, analytics export, and restricted-document approval notifications.
