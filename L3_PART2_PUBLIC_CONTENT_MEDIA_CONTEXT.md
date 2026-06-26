# L3 Part 2 — Public Content, Documents, Gallery and Media Route Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l3_part1_page_builder.zip`
Output source: `saas_website_source_20260617_l3_part2_public_content_media.zip`

## Scope completed

This patch stabilizes the local public-content path for notices, documents, gallery and the media hub. It stays within the corrected HEI SaaS website-builder scope and does not expand ERP modules.

## Backend changes

1. Notice attachments are now made public when a notice is published.
   - When a notice has a `file_asset` and the notice status becomes `published`, the backend calls the existing document visibility transition service.
   - This prevents public notices from showing missing/private attachments.

2. Public notice category counts now count only published and non-expired notices.
   - Draft and expired notices no longer inflate public category counts.

3. Public notices now support a visitor query parameter `q`.
   - Search covers notice title, body and category name.

4. Public documents already supported backend search; a regression test was added for public-only document search behavior.

## Frontend changes

1. Public documents, notices and gallery pages now use the reusable compact public header introduced in L2 Part 2.
   - This keeps public navigation consistent across homepage, pages, notices, documents and gallery.

2. Public documents page now includes visitor search.
   - Search preserves category filters.
   - Result count and selected-category text are clearer.

3. Public notices page now includes visitor search and notice-type filtering.
   - Search preserves category filters.
   - Urgent-count and result-count badges are shown.

4. Media dashboard now links three working public-content surfaces:
   - Document Library
   - Gallery / Images
   - Notice Attachments

5. Public-content admin notice form now supports selecting an attachment from the existing media/document library.
   - The admin uploads the file in `/dashboard/documents` first.
   - Then the admin selects it in `/dashboard/public-content` when creating/editing a notice.

## Tests added

New test file:

- `apps/api/tests/public_site/test_public_content_media.py`

Covered behavior:

1. Publishing a notice with an attached private file makes the file public and exposes it in the public notices endpoint.
2. Public notice category counts include only published and current notices.
3. Public documents search returns public matching documents and excludes private documents.

## Validation performed

Backend static validation:

```bash
cd apps/api
python -m py_compile apps/public_site/views.py apps/public_site/serializers.py tests/public_site/test_public_content_media.py
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Result: passed; no migration changes detected.

Frontend validation:

```bash
cd apps/web
npm ci
npx tsc --noEmit --pretty false
```

Result: passed.

Targeted Django test command was executed:

```bash
python manage.py test tests.public_site.test_public_content_media --settings=config.settings.test -v 1 --keepdb
```

The test runner printed `Ran 3 tests ... OK`; the sandbox wrapper later timed out after output preservation, so locally it should be rerun through Docker as listed below.

## Local commands to run after applying patch

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose up -d --build api web
```

Targeted backend checks:

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.public_site.test_public_content_media --settings=config.settings.test -v 2 --keepdb
```

Frontend check:

```cmd
cd apps\web
npm ci
npx tsc --noEmit --pretty false
```

Manual smoke:

1. Login as tenant master admin.
2. Open `/dashboard/media`; confirm Documents, Gallery and Notice Attachments are visible.
3. Open `/dashboard/documents`; upload a PDF as private.
4. Open `/dashboard/public-content`; create a published notice and select that PDF as attachment.
5. Confirm `/{tenantSlug}/notices` lists the notice and opens the attachment.
6. Confirm the attached file is now public in `/dashboard/documents`.
7. Open `/{tenantSlug}/documents`; search and filter documents.
8. Open `/dashboard/gallery`; create/publish an album with an image.
9. Open `/{tenantSlug}/gallery`; confirm the new compact public header and the gallery content render.

## Next phase

Continue with L4 Part 1 — Informational admissions page.

Admissions must remain basic website information only: admission link, dates, notices/notifications, brochure/document links and contact details. Do not build full admission ERP.
