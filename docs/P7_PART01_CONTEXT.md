# P7 Part 01 Context: Media Upload Guardrails and Public Document Payloads

## Baseline inspected

- Uploaded source ZIP: `saas_website_source_20260615_044800.zip`.
- Implementation guide found in the ZIP: `SAAS_WEBSITE_PRODUCTION_SAAS_FUTURE_PLAN.md`.
- The guide shows Phase P6 as Compliance and Disclosure Engine and Phase P7 as Media, Document, and Content Lifecycle Management.
- Current code already contains P6 compliance engine tests under `apps/api/tests/production_compliance_engine/`.
- Runtime dependency checks could not run in this sandbox because Django and frontend node modules are not installed here. Static Python compilation was used instead.

## Work completed in this part

P7 Part 01 starts production hardening of media and document lifecycle without changing database schema.

### Backend

1. Added `apps/api/apps/documents/lifecycle.py`.
   - Central upload policy boundary.
   - Configurable upload-size limits through Django settings:
     - `MEDIA_MAX_UPLOAD_BYTES`
     - `MEDIA_MAX_IMAGE_UPLOAD_BYTES`
     - `MEDIA_MAX_SPREADSHEET_UPLOAD_BYTES`
   - Dangerous extension blocking.
   - Dangerous MIME-type blocking.
   - Generic allowed MIME-type policy for website documents.
   - Dependency-free local heuristic scanner.
   - EICAR malware test signature rejection.
   - Unsafe scripted SVG rejection.
   - Public image alt-text normalization.
   - Governance payload for stored assets.

2. Updated `apps/api/apps/documents/views.py`.
   - Generic `/api/v1/documents/` uploads now pass upload guardrails before persistence.
   - `/api/v1/media-manager/` uploads now use per-purpose MIME policy and upload guardrails.
   - Public image uploads now automatically get alt text from title or filename when missing.
   - Metadata edits preserve internal lifecycle metadata such as `security_scan`, `upload_policy`, and `asset_type`.
   - Public document listing now uses a public-safe serializer.

3. Updated `apps/api/apps/documents/serializers.py`.
   - Admin `FileAssetSerializer` now returns `governance` metadata.
   - Added `PublicFileAssetSerializer` that excludes internal storage path, checksum, local admin URL, and upload security internals.
   - Public serializer exposes file title, type, size, public URL, public metadata subset, media info, and accessibility governance.

4. Updated `apps/api/apps/documents/media_manager.py`.
   - Media manager catalog now exposes upload policy information for admin UI.

5. Added tests in `apps/api/tests/production_media_lifecycle/test_upload_guardrails_public_library.py`.
   - Upload policy exposure.
   - Dangerous extension rejection.
   - EICAR malware-test rejection.
   - Configured upload-size limit rejection.
   - Public image alt-text backfill and governance.
   - Patch-to-public image alt-text backfill while preserving scan metadata.
   - Public document library safe payload.

### Frontend

1. Updated `apps/web/src/lib/document-admin.ts`.
   - Added file governance typings.
   - Added media-manager upload-policy typings.

2. Updated `apps/web/src/lib/public-site.ts`.
   - Updated public document response shape for safe public payloads.

3. Updated `apps/web/src/app/dashboard/documents/document-management-client.tsx`.
   - Admin document list now shows scan status, public URL status, and public image alt-text readiness.

4. Updated `apps/web/src/app/[tenantSlug]/documents/page.tsx`.
   - Public document library now uses backend-provided `title` and `file_type`.
   - Adds a visible warning if a public image asset ever lacks required alt text.

## Verification performed here

- `python -m compileall -q apps/api/apps apps/api/config apps/api/tests` passed after the P7 Part 01 changes.
- Django runtime tests could not be executed in this sandbox because Django is not installed.
- Frontend type/build checks could not be executed in this sandbox because `node_modules` is not present.

## Next recommended work

Continue P7 with Part 02: deeper document governance.

Recommended scope:

1. Generic document versioning/replacement model for non-disclosure documents.
2. Replace-file workflow while preserving public URLs where possible.
3. Document expiry/review date fields at the general `FileAsset` level or a linked governance model.
4. Public/private/restricted download authorization rules for restricted files.
5. Audit trail for file replacement and lifecycle status changes.
6. Optional background task to flag expired/review-due documents.
7. UI for document owner, review date, expiry date, replacement status, and public URL stability.
