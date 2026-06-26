# P7 Part 09 Context — Provider Execution, Scan Webhooks, Storage Lifecycle, Billing Hooks, Analytics Export, and Access Notifications

Date: 2026-06-15
Base source ZIP: `saas_website_source_p7_part08_20260615.zip`
Output source ZIP: `saas_website_source_p7_part09_20260615.zip`
Patch ZIP: `saas_website_p7_part09_patch_20260615.zip`

## Completed scope

P7 Part 09 turns several Part 08 placeholder boundaries into explicit production-operation surfaces while keeping local development safe by default. Provider calls remain opt-in and dry-run by default.

### Backend implementation

1. **Real CDN invalidation provider boundary**
   - Replaced simulated-only invalidation processing with provider adapters for:
     - Cloudflare zone cache purge
     - AWS CloudFront invalidation through boto3
     - Google Cloud CDN invalidation through `googleapiclient`
   - Added dry-run-first policy through `MEDIA_CDN_INVALIDATION_DRY_RUN`.
   - Added provider readiness/blocker payloads.
   - Added CDN request fields:
     - `execution_mode`
     - `provider_reference`
     - `completed_at`
   - Added lifecycle event types for executed/failed invalidations.

2. **Direct-upload scanner webhook hardening**
   - Added public scanner webhook endpoint protected by shared secret:
     - `POST /api/v1/documents/direct-uploads/<uuid:pk>/public-scan-webhook/`
   - The authenticated admin scan callback remains available.
   - Scan callbacks now update completed asset metadata as well as direct-upload session metadata.
   - Added lifecycle event type for scanner webhook receipt.

3. **Cloud object-storage lifecycle policy**
   - Added policy builder for S3/GCS lifecycle rules.
   - Added dry-run/apply service boundary.
   - Added endpoint:
     - `GET/POST /api/v1/documents/storage/lifecycle-policy/`
   - Added command:
     - `python manage.py apply_media_storage_lifecycle`
   - Local storage remains managed by `purge_archived_media`; cloud lifecycle application is opt-in.

4. **Quota billing hooks**
   - Added `MediaBillingEvent` model.
   - Billing hook rows are created for:
     - upload bytes
     - direct-upload completion bytes
     - public download events
     - quota blocked/warning events
     - storage snapshot events
   - Added optional webhook emitter for future subscription/billing systems.
   - Added endpoint:
     - `GET/POST /api/v1/documents/billing-events/`
   - Added command:
     - `python manage.py emit_media_billing_events --snapshot --limit 100`

5. **Analytics/export**
   - Added CSV export for media analytics:
     - `GET /api/v1/documents/analytics/?format=csv`
   - Added CSV export for media billing events:
     - `GET /api/v1/documents/billing-events/?format=csv`

6. **Restricted-document approval notifications**
   - Restricted access requests now notify document owner/uploader and users with `documents.view_restricted`.
   - Restricted access review decisions now notify the requester.
   - Added notification tracking fields on `RestrictedDocumentAccessGrant`:
     - `notification_status`
     - `notification_sent_at`
     - `notification_error`

7. **Scheduled operations wiring**
   - Added scheduled task wrappers for:
     - CDN invalidation processing
     - media billing snapshot/emission
   - Added Celery beat settings:
     - `MEDIA_CDN_INVALIDATION_INTERVAL_SECONDS`
     - `MEDIA_BILLING_INTERVAL_SECONDS`

8. **Frontend implementation**
   - Document manager now displays:
     - cloud lifecycle policy status
     - billing hook rows
     - analytics CSV export link
     - billing CSV export link
   - Added admin actions for:
     - storage lifecycle dry-run
     - billing snapshot
     - billing emit
   - Updated TypeScript admin document API client with new endpoints and payloads.

9. **Operations script update**
   - Updated `infra/scripts/production_p7_media_check.sh` to include:
     - `apply_media_storage_lifecycle`
     - `emit_media_billing_events --snapshot`

## Important files changed or added

Backend:
- `apps/api/apps/documents/models.py`
- `apps/api/apps/documents/migrations/0009_media_provider_billing_notifications.py`
- `apps/api/apps/documents/cdn.py`
- `apps/api/apps/documents/direct_uploads.py`
- `apps/api/apps/documents/storage_lifecycle.py`
- `apps/api/apps/documents/billing.py`
- `apps/api/apps/documents/access_reviews.py`
- `apps/api/apps/documents/analytics.py`
- `apps/api/apps/documents/quotas.py`
- `apps/api/apps/documents/storage_health.py`
- `apps/api/apps/documents/serializers.py`
- `apps/api/apps/documents/tasks.py`
- `apps/api/apps/documents/urls.py`
- `apps/api/apps/documents/views.py`
- `apps/api/apps/documents/management/commands/apply_media_storage_lifecycle.py`
- `apps/api/apps/documents/management/commands/emit_media_billing_events.py`
- `apps/api/tests/production_media_lifecycle/test_media_part09_provider_ops.py`

Frontend:
- `apps/web/src/lib/document-admin.ts`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`

Config/ops:
- `.env.example`
- `apps/api/config/settings/base.py`
- `infra/scripts/production_p7_media_check.sh`

## New settings

- `MEDIA_CDN_INVALIDATION_DRY_RUN`
- `MEDIA_CLOUDFLARE_ZONE_ID`
- `MEDIA_CLOUDFLARE_API_TOKEN`
- `MEDIA_CLOUDFRONT_DISTRIBUTION_ID`
- `MEDIA_GCP_PROJECT`
- `MEDIA_GCP_CDN_URL_MAP`
- `MEDIA_STORAGE_LIFECYCLE_DRY_RUN`
- `MEDIA_STORAGE_LIFECYCLE_PREFIX`
- `MEDIA_DIRECT_UPLOAD_ABORT_DAYS`
- `MEDIA_BILLING_HOOKS_ENABLED`
- `MEDIA_BILLING_WEBHOOK_URL`
- `MEDIA_BILLING_WEBHOOK_TOKEN`
- `MEDIA_BILLING_EXPORT_LIMIT`
- `RESTRICTED_DOCUMENT_NOTIFY_ON_REVIEW`
- `MEDIA_CDN_INVALIDATION_INTERVAL_SECONDS`
- `MEDIA_BILLING_INTERVAL_SECONDS`

## New API routes

- `GET /api/v1/documents/storage/lifecycle-policy/`
- `POST /api/v1/documents/storage/lifecycle-policy/`
- `GET /api/v1/documents/billing-events/`
- `POST /api/v1/documents/billing-events/`
- `GET /api/v1/documents/billing-events/?format=csv`
- `GET /api/v1/documents/analytics/?format=csv`
- `POST /api/v1/documents/direct-uploads/<uuid:pk>/public-scan-webhook/`

## Verification performed in this environment

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Attempted but could not run in this sandbox:

```bash
python manage.py check --settings=config.settings.local_sqlite
```

Reason: Django is not installed in this sandbox (`ModuleNotFoundError: No module named 'django'`).

Frontend build/type-check could not be run because `node_modules`, Next.js, React, and TypeScript project dependencies are absent here.

## Local verification commands for the next developer

From `apps/api` after installing backend dependencies:

```bash
python manage.py makemigrations --check --dry-run --settings=config.settings.local_sqlite
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py check --settings=config.settings.local_sqlite
python manage.py test tests.production_media_lifecycle --settings=config.settings.local_sqlite
python manage.py process_cdn_invalidations --limit 10 --settings=config.settings.local_sqlite
python manage.py apply_media_storage_lifecycle --settings=config.settings.local_sqlite
python manage.py emit_media_billing_events --snapshot --limit 10 --settings=config.settings.local_sqlite
```

From `apps/web` after installing frontend dependencies:

```bash
npm install
npm run lint
npm run typecheck
npm run build
```

## Notes and limitations

- CDN provider execution is implemented but dry-run is enabled by default. Set `MEDIA_CDN_INVALIDATION_DRY_RUN=0` only after credentials are tested.
- Cloudflare, CloudFront, and GCP CDN execution require their matching SDK/API credentials.
- S3/GCS lifecycle application is opt-in and requires bucket-admin credentials. Local storage still uses application purge commands.
- Billing hooks write local usage rows regardless of webhook configuration. External billing webhook emission remains optional.
- Notification delivery is in-app through the existing notifications app; external email/SMS delivery is still future work.

## Recommended next work

P7 Part 10 should focus on final media governance polish: expiry/review reminder jobs for document owners, bulk CSV import/export for document metadata, admin-facing provider setup checklist, direct-upload completion from provider event payloads, and production documentation for cloud media deployment.
