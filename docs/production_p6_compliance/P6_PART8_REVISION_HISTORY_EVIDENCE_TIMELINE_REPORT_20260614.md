# P6 Part 8 — Disclosure Revision History and Evidence Timeline Report

Date: 2026-06-14  
Project: SaaS Website Builder / HEI compliance engine

## Scope

This package adds authenticated, tenant-scoped revision history and evidence timeline support for disclosure items. It does not begin P7 document lifecycle work and does not add document expiry/replacement governance.

## Implemented

- Added authenticated item timeline endpoint:
  - `GET /api/v1/disclosures/items/<id>/timeline/`
- Added backend timeline payload service for one tenant-owned disclosure item.
- Added retained version history rows with:
  - version ID and number;
  - current-version marker;
  - status;
  - title;
  - change summary;
  - submitted, approved and published actor labels;
  - submitted, approved, published, created and updated timestamps;
  - document count;
  - document visibility summary.
- Added evidence timeline rows with:
  - disclosure document ID;
  - version ID and version number;
  - version status;
  - label and primary flag;
  - attached/created/updated timestamps;
  - file metadata: ID, filename, MIME type, size, visibility, public flag, public URL when public, category ID.
- Preserved private/restricted evidence safety:
  - private/restricted file storage paths are never returned;
  - `public_url` is returned only for public files;
  - anonymous public disclosure payloads still expose only public file assets.
- Updated P6 compliance audit inventory to mark revision history as implemented.
- Added regression tests for ordering, actor labels, private evidence safety, public evidence filtering, tenant isolation and permission rejection.

## Security and tenant-isolation notes

- Timeline access requires `disclosures.view`.
- The item is fetched through `TenantDisclosureItem.objects.for_tenant(current_tenant)`.
- A direct item UUID from another tenant returns 404.
- A tenant member without disclosure view permission receives 403.
- The authenticated timeline may show private/restricted evidence metadata to authorized users, but it does not reveal private storage paths or private URLs.
- Anonymous public disclosure APIs remain restricted to published/Not Applicable items and public file assets only.

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_compliance_engine tests.disclosures tests.compliance_review --settings=config.settings.test -v 1
```

Result: 63 tests OK.

Passed regression targets:

```bash
make production-p5-public-rendering-check   # 27 tests OK
make production-p4-import-check             # 38 tests OK
make production-p2-tenant-hardening-check   # 33 tests OK
make production-p3-auth-check               # 71 tests OK
```

Observed sandbox issue:

```bash
make production-p6-compliance-check
```

The P6 make target printed system check success, migration dry-run success, all 63 P6 tests OK, and the final success message, but the process did not return cleanly in this sandbox and had to be timed out. The direct equivalent commands above completed normally. No code failure was observed in the P6 checks themselves.

## Migration notes

No database migration is required for this part. The endpoint uses existing `TenantDisclosureVersion`, `TenantDisclosureDocument`, and `FileAsset` models.

## Remaining gap carried forward

Evidence document freshness, expiry, replacement, ownership, and retention governance are still not implemented. That belongs to the next bounded package and/or P7 document lifecycle work.
