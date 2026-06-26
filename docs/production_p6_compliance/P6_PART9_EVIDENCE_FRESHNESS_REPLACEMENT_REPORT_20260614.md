# P6 Part 9 — Evidence Document Freshness and Replacement Policy

Date: 2026-06-14  
Project: SaaS Website Builder / HEI compliance engine

## Scope

This package adds a bounded compliance-evidence lifecycle layer for disclosure evidence documents. It intentionally stores lifecycle metadata on the `TenantDisclosureDocument` mapping, not on the reusable `FileAsset`, so the same uploaded file can still be reused safely elsewhere until the broader P7 media/document lifecycle is designed.

## Implemented

### Data model

Added evidence lifecycle fields to `TenantDisclosureDocument`:

- `evidence_review_due_at`
- `evidence_expires_at`
- `replacement_status`
  - `active`
  - `replacement_recommended`
  - `superseded`
  - `archived`
- `replaced_by`
- `lifecycle_notes`
- `lifecycle_updated_by`
- `lifecycle_updated_at`

Migration added:

```text
apps/api/apps/disclosures/migrations/0005_disclosure_evidence_lifecycle.py
```

### API and service layer

Added evidence lifecycle policy and classification logic:

- `current`
- `unknown`
- `review_due_soon`
- `review_overdue`
- `expiring_soon`
- `expired`
- `replacement_recommended`
- `superseded`
- `archived`

Added tenant-scoped lifecycle endpoint:

```text
GET/PATCH/PUT /api/v1/disclosures/items/<item_id>/evidence/<document_id>/lifecycle/
```

The endpoint:

- requires `disclosures.view` for `GET`;
- requires `disclosures.edit` for `PATCH`/`PUT`;
- only accepts evidence documents belonging to the current tenant and the selected disclosure item;
- rejects replacement targets from another tenant or another item;
- rejects self-replacement;
- records `disclosure.evidence_lifecycle_updated` when lifecycle metadata changes.

### Timeline/dashboard payloads

Updated `GET /api/v1/disclosures/items/<id>/timeline/` to include:

- evidence lifecycle classification per evidence row;
- lifecycle reasons;
- replacement metadata;
- lifecycle updater label;
- evidence lifecycle summary counters;
- replacement-recommended counter;
- policy metadata.

Updated `GET /api/v1/disclosures/dashboard/` to include:

- evidence policy;
- evidence lifecycle summary;
- action-required evidence list;
- evidence-related dashboard card.

### Security and privacy

Preserved existing public/private safety:

- public disclosure APIs still expose only public file assets;
- private/restricted evidence URLs and storage paths are not returned;
- authenticated timeline can show private/restricted metadata to authorized tenant users, but no private URL or storage path;
- cross-tenant item access still returns 404;
- cross-tenant replacement document IDs are rejected.

### Audit inventory

Updated `audit_compliance_engine` to mark evidence freshness and replacement policy as implemented, while keeping the broader P7 FileAsset lifecycle as a separate future phase.

## Tests added

Added:

```text
apps/api/tests/production_compliance_engine/test_evidence_freshness_replacement_policy.py
```

Coverage includes:

- expired evidence classification;
- dashboard evidence action summary;
- lifecycle update endpoint;
- replacement target assignment;
- cross-tenant replacement rejection;
- private/restricted evidence URL safety;
- edit-permission rejection;
- cross-tenant item lifecycle rejection.

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_compliance_engine tests.disclosures tests.compliance_review --settings=config.settings.test -v 1
```

Result:

```text
Ran 69 tests — OK
```

Regression validation passed:

```bash
make production-p5-public-rendering-check
```

Result:

```text
Ran 27 tests — OK
```

```bash
python manage.py test tests.production_import_export tests.academic_master --settings=config.settings.test -v 1
```

Result:

```text
Ran 38 tests — OK
```

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 33 tests — OK
```

```bash
make production-p3-auth-check
```

Result:

```text
Ran 71 tests — OK
```

## Validation limitations

`make production-p6-compliance-check` printed test progress but was terminated by the sandbox timeout before a clean make-process exit. The direct equivalent P6 command above completed normally with 69 tests passing.

A combined long command chain for P4/P2/P3 can also hit sandbox timeout. Affected suites were run separately and passed.

Frontend checks were not run because this part did not change frontend code.

## Migration notes

Run after applying the patch:

```bash
cd apps/api
python manage.py migrate --settings=config.settings.local_sqlite
```

No platform/RBAC seed is required for this package because no permission catalog row was added.

## Remaining gap deliberately left for P7

This part does not implement global document versioning, signed/private document delivery, storage lifecycle, virus scanning, CDN policy, or file replacement at the `FileAsset` layer. Those belong to P7.
