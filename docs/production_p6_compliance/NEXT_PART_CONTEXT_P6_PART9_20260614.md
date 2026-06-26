# Next Part Context — After P6 Part 9

Date: 2026-06-14  
Project: SaaS Website Builder / HEI compliance engine

## Current completed state

P6 Part 9 added evidence document freshness and replacement policy for disclosure evidence mappings.

Implemented:

- `TenantDisclosureDocument` lifecycle fields:
  - `evidence_review_due_at`
  - `evidence_expires_at`
  - `replacement_status`
  - `replaced_by`
  - `lifecycle_notes`
  - `lifecycle_updated_by`
  - `lifecycle_updated_at`
- Migration:
  - `disclosures.0005_disclosure_evidence_lifecycle`
- Tenant-scoped evidence lifecycle endpoint:
  - `GET/PATCH/PUT /api/v1/disclosures/items/<item_id>/evidence/<document_id>/lifecycle/`
- Timeline evidence lifecycle classification.
- Dashboard evidence summary and action-required evidence list.
- Audit event:
  - `disclosure.evidence_lifecycle_updated`
- P6 audit inventory now marks evidence freshness/replacement policy implemented.

## Important constraints preserved

- GET/read endpoints remain read-only.
- Evidence lifecycle metadata is stored on `TenantDisclosureDocument`, not on global `FileAsset`.
- Private/restricted evidence URLs and storage paths are not exposed.
- Anonymous public disclosure APIs expose only public file assets.
- Replacement targets must belong to the same tenant and same disclosure item.
- No P7 global media/document lifecycle was started.

## Validated commands

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_compliance_engine tests.disclosures tests.compliance_review --settings=config.settings.test -v 1
```

Direct P6 result:

```text
Ran 69 tests — OK
```

Regression suites also passed individually:

```bash
make production-p5-public-rendering-check
python manage.py test tests.production_import_export tests.academic_master --settings=config.settings.test -v 1
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

## Migration command for local testing

```bash
cd apps/api
python manage.py migrate --settings=config.settings.local_sqlite
```

No `seed_platform` run is required for this part.

## Next recommended package

P6 Part 10 — Compliance Admin UI Closeout for Assignment, Timeline and Evidence Lifecycle.

Recommended scope:

1. Add dashboard/admin UI affordances for:
   - item assignment editing;
   - item timeline viewing;
   - evidence lifecycle editing.
2. Use the existing backend endpoints:
   - `/api/v1/disclosures/items/<id>/assignment/`
   - `/api/v1/disclosures/items/<id>/timeline/`
   - `/api/v1/disclosures/items/<id>/evidence/<document_id>/lifecycle/`
3. Keep the UI no-code and academic-admin friendly.
4. Do not add email/SMS reminders yet.
5. Do not start P7 global FileAsset lifecycle yet.
6. Preserve tenant scoping and private evidence safety.

After P6 Part 10, consider moving to P7 Part 1: Document Lifecycle Audit and Storage Safety Gap Map.
