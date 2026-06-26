# P7 Part 03 Context: Image Dimension Validation, Responsive Metadata, and Storage URL Boundary

## Source baseline

- Continued from `saas_website_source_p7_part02_20260615.zip`.
- P7 Part 02 had already added document governance, owner/review/expiry fields, replacement/versioning, lifecycle events, and the restricted download API boundary.
- This part continues Phase P7 from `SAAS_WEBSITE_PRODUCTION_SAAS_FUTURE_PLAN.md`, specifically image dimension validation, thumbnail/responsive image metadata scaffolding, media picker improvements, and a storage download URL abstraction for future S3/GCS signed URLs.

## Backend changes completed

### Image validation and metadata

Added `apps/api/apps/documents/image_processing.py`.

Capabilities:

- Dependency-free image dimension detection for:
  - PNG
  - JPEG
  - WebP
  - SVG
  - ICO
- Configurable hard limits:
  - `MEDIA_MAX_IMAGE_WIDTH` default: 8000 px
  - `MEDIA_MAX_IMAGE_HEIGHT` default: 8000 px
  - `MEDIA_MAX_IMAGE_MEGAPIXELS` default: 48 MP
  - `MEDIA_REJECT_UNREADABLE_IMAGES` default: false, to preserve local/demo placeholder uploads while allowing strict production rollout later.
- Asset-type recommendations for:
  - logo
  - favicon
  - hero banner
  - gallery image
  - faculty photo
  - notice/disclosure image attachments
- Stores safe image metadata under `FileAsset.metadata.image`:
  - width
  - height
  - orientation
  - aspect ratio
  - megapixels
  - warnings
  - policy snapshot

### Responsive/thumbnail scaffolding

Added responsive derivative metadata without requiring Pillow/ImageMagick or background workers yet.

`FileAsset.metadata.responsive` now contains planned variants, including:

- thumbnail widths: 160, 320
- responsive widths: 320, 640, 960, 1280, 1600
- variant kind, width, height, format, status
- planned derivative storage path after `storage_path` is known
- public derivative URL for public assets

This is intentionally metadata-first. Production workers can later generate the actual files without changing API contracts.

### Upload guardrail integration

Updated `apps/api/apps/documents/lifecycle.py`:

- `validate_upload_guardrails()` now adds image metadata for image uploads.
- Existing malware/EICAR/MIME/extension/size checks remain intact.
- Upload policy payload now includes `image_dimension_policy`.
- Governance payload now includes:
  - `image`
  - `responsive`
  - `image_dimensions_status`

Updated upload and replacement flows:

- `apps/api/apps/documents/views.py`
- `apps/api/apps/documents/services.py`

Generic document uploads, media-manager uploads, and replacement uploads now finalize responsive derivative path metadata after the asset `storage_path` is known.

### Storage URL abstraction

Added `apps/api/apps/documents/storage_urls.py`.

Capabilities:

- Central `asset_access_url_payload()` boundary for local/S3/GCS download URL behavior.
- Local storage returns direct URL with `signed: false`.
- S3/GCS currently return a `signed_url_pending` marker instead of pretending a signed URL exists.
- Exposes TTL policy for the future provider integration.

Updated `FileAssetDownloadView` to use this abstraction and include:

- `provider_status`
- `expires_at`
- `expires_in_seconds`
- `disposition`
- `storage_backend`

### Media manager catalog and payloads

Updated `apps/api/apps/documents/media_manager.py`:

- Catalog now exposes `storage_policy`.
- Media asset extra payload now includes safe `image` and `responsive` metadata.

Updated `apps/api/apps/documents/serializers.py`:

- Public document metadata allowlist now includes safe `image` and `responsive` metadata.
- Public media payload includes image/responsive metadata.
- Public governance payload includes `image_dimensions_status`.

## Frontend changes completed

Updated `apps/web/src/lib/document-admin.ts`:

- Added TypeScript types for:
  - image metadata
  - responsive image variants
  - expanded governance payload
  - expanded download URL payload
  - media catalog storage policy

Updated `apps/web/src/lib/public-site.ts`:

- Public document assets now type safe image/responsive metadata and image dimension governance.

Updated `apps/web/src/components/MediaAssetPicker.tsx`:

- File input now uses MIME `accept` values from the media-manager purpose catalog.
- Picker list shows detected image dimensions.
- Picker list shows planned responsive variant count.
- Selected preview shows dimensions and responsive readiness where available.

Updated `apps/web/src/app/dashboard/documents/document-management-client.tsx`:

- Document cards show image dimensions and planned responsive variant counts.
- Governance chips show image dimension validation status.
- Download handler now handles future cloud `signed_url_pending` responses safely.

Updated `apps/web/src/components/public-site/PublicOptimizedImage.tsx`:

- Added optional `srcSet` prop so future generated responsive variants can be used by public rendering without changing the component API again.

## Tests added

Added `apps/api/tests/production_media_lifecycle/test_image_processing_and_storage_urls.py` covering:

1. Public image upload records dimensions and responsive scaffold metadata.
2. Oversized image is rejected via configurable dimension limit.
3. Image replacement refreshes dimension metadata.
4. Download payload uses storage URL abstraction.
5. Media-manager catalog exposes storage and image-dimension policies.

## Verification performed

Passed:

```bash
python -m compileall -q apps/api/apps apps/api/config apps/api/tests
```

Attempted Django tests:

```bash
python manage.py test tests.production_media_lifecycle --settings=config.settings.local_sqlite
```

Could not run in this sandbox because Django is not installed:

```text
ModuleNotFoundError: No module named 'django'
```

Attempted frontend checks:

```bash
npm run build
npx tsc --noEmit
```

Could not complete because frontend dependencies are not installed in this sandbox. `next`, React JSX runtime, and Node type declarations are missing.

## Recommended next work

Continue P7 with Part 04:

1. Add real owner/review/expiry controls in Document Manager rather than display-only lifecycle metadata.
2. Add document category picker backed by `DocumentCategory` rows instead of free-text metadata categories.
3. Add media-library usage warnings before archive/delete for homepage/page/notice/gallery/profile references.
4. Add public download counters and lightweight analytics for notices/documents.
5. Add background derivative worker abstraction for real thumbnail/WebP/AVIF generation when Pillow or cloud image processing is introduced.
6. Add provider-specific S3/GCS signed URL implementation behind `asset_access_url_payload()`.
