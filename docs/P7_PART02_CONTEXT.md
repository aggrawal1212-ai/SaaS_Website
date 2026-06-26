# P7 Part 02 Context: Document Governance, Versioning, Replacement, and Lifecycle Events

## Source baseline

- Continued from `saas_website_source_p7_part01_20260615.zip`.
- P7 Part 01 had already added upload guardrails, public-safe document payloads, alt-text normalization, upload policy exposure, and first media-lifecycle tests.
- This part implements the next P7 slice from `SAAS_WEBSITE_PRODUCTION_SAAS_FUTURE_PLAN.md`: document governance, versioning, replace-file workflow, review/expiry dates, restricted download boundary, and media/document lifecycle audit events.

## Backend changes completed

### Schema and models

Updated `apps/api/apps/documents/models.py` and added migration `0003_document_lifecycle_governance.py`.

New `FileAsset` governance fields:

- `document_owner`: active tenant user accountable for the document.
- `lifecycle_status`: `active`, `review_due`, `expired`, `archived`, or `replaced`.
- `review_due_at`: date when the document should be reviewed.
- `expires_at`: date after which the document is stale/expired.
- `version_number`: current document version number.
- `is_current_version`: current-version marker.
- `replaced_by`: optional pointer for future replacement-link workflows.

New models:

- `FileAssetVersion`: immutable snapshot of file metadata before replacement.
- `DocumentLifecycleEvent`: document-specific timeline for upload, update, visibility change, replacement, review due, expiry, archive, and download events.

### Lifecycle services

Updated `apps/api/apps/documents/lifecycle.py`:

- Added `asset_review_status`.
- Added `refresh_asset_lifecycle_status`.
- Added `asset_snapshot`.
- Expanded `asset_governance_payload` with lifecycle status, review status, review/expiry dates, owner, version number, and current-version state.

Updated `apps/api/apps/documents/services.py`:

- Added `create_lifecycle_event`.
- Added `preserve_existing_storage_path`.
- Added `replace_asset_file`.
- Replacement snapshots the old file as `FileAssetVersion`, validates upload guardrails, increments `version_number`, records lifecycle event, and preserves the public URL when safe.
- URL preservation is rejected if the replacement file extension changes.

Added `apps/api/apps/documents/tasks.py`:

- `flag_due_document_lifecycle(tenant=None)` marks documents as `review_due` or `expired` and writes lifecycle events.

Added management command:

- `python manage.py flag_due_documents`

### API changes

Updated `apps/api/apps/documents/views.py` and `urls.py`.

New endpoints:

- `POST /api/v1/documents/<uuid:pk>/replace/`
  - Replaces binary file.
  - Preserves the existing public URL when possible.
  - Creates `FileAssetVersion` for the previous file.
  - Records `document.file_replaced` global audit action and document lifecycle event.

- `GET /api/v1/documents/<uuid:pk>/download/`
  - Tenant-scoped, permission-gated download URL boundary for private/restricted/public assets.
  - Records `downloaded` lifecycle event.
  - Currently returns local/admin/public URL with `signed: false`; this is the future S3/GCS signed URL integration point.

Updated existing endpoints:

- Generic and media-manager upload now create `uploaded` lifecycle events.
- Document PATCH now supports `document_owner`, `review_due_at`, `expires_at`, and `lifecycle_status`.
- Document owner must be an active user in the current tenant.
- PATCH writes `updated` or `visibility_changed` lifecycle events.
- Public document listing excludes `archived` and `replaced` assets and exposes safe lifecycle governance warnings.

### Serializers

Updated `apps/api/apps/documents/serializers.py`:

- Added `FileAssetVersionSerializer`.
- Added `DocumentLifecycleEventSerializer`.
- Admin `FileAssetSerializer` now returns owner, review/expiry dates, lifecycle status, version number, previous versions, and lifecycle timeline.
- Public `PublicFileAssetSerializer` now returns public-safe lifecycle governance fields without storage path, checksum, or internal scan details.
- `FileAssetUpdateSerializer` validates owner tenant membership and review/expiry order.

### Tests added

Added `apps/api/tests/production_media_lifecycle/test_document_governance_replacement.py` covering:

1. Assigning document owner, review date, and expiry date.
2. Preventing document owner assignment from another tenant.
3. Replacing a public document while preserving URL and creating version history.
4. Rejecting replacement with changed extension when URL preservation is requested.
5. Lifecycle task marking review-due and expired documents.
6. Tenant-scoped audited download endpoint.

## Frontend changes completed

Updated `apps/web/src/lib/document-admin.ts`:

- Added lifecycle status typings.
- Added version history and lifecycle event typings.
- Added owner, review/expiry, and version fields to admin file asset type.
- Added `replaceDocumentFile` API client.
- Added `getDocumentDownloadUrl` API client.

Updated `apps/web/src/app/dashboard/documents/document-management-client.tsx`:

- Shows lifecycle status badge.
- Shows version number/history summary.
- Shows document owner, review due date, and expiry date when present.
- Adds “Download via API” action.
- Adds “Replace file” workflow that calls the replacement API and preserves URL by default.

Updated `apps/web/src/lib/public-site.ts` and `apps/web/src/app/[tenantSlug]/documents/page.tsx`:

- Public document type now includes safe lifecycle fields.
- Public document listing warns when a public document is review-due or expired.

## Verification performed

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Could not run Django runtime tests in this sandbox because Django and Django REST Framework are not installed here.

Could not run frontend type/build checks because `apps/web/node_modules` is absent in this sandbox.

## Recommended next work

Continue P7 with Part 03:

1. Image dimension validation and governance metadata.
2. Thumbnail/responsive image metadata scaffolding.
3. Media picker integration across homepage, pages, notices, gallery, disclosures, and people profiles.
4. Better owner/review-date form controls in the admin UI instead of display-only lifecycle fields.
5. Optional signed URL abstraction for local/S3/GCS storage providers.
6. Optional public download counters for notices/documents.
