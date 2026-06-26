# P4 Part 5 — Import Batch Reconciliation and Created-Record Rollback

Date: 2026-06-14  
Project: SaaS_Website / HEI SaaS Platform

## Scope implemented

This part adds a backend-first foundation for safer import operations after the P4 XLSX import/export expansion.

Implemented items:

- Saved import batches now include a mutation log in `report.mutation_log` for records created or updated by a committed import.
- Saved import reports now include:
  - `reconciliation` summary;
  - `sheet_counters`;
  - `model_action_counters`.
- Added a tenant-scoped JSON error report endpoint for import batches:
  - `GET /api/v1/master-data/batches/<batch_id>/error-report.json`
- Added a tenant-scoped created-record rollback endpoint:
  - `POST /api/v1/master-data/batches/<batch_id>/rollback/`
- Repaired the P2/P3 validation harness so the intended Makefile targets run in this source:
  - added missing `infra/scripts/production_p2_tenant_hardening_check.sh`;
  - added `tests.production_tenant_hardening` package marker for P3 test discovery.

## Rollback policy

Rollback is intentionally conservative.

The rollback endpoint deletes only records that meet all of these conditions:

1. The record was created by the selected committed import batch.
2. The record still belongs to the current tenant.
3. The record still exists.
4. The record has not been modified after the import batch was saved.
5. The mutation type is registered as rollback-supported.

Updated records are reported in the mutation log but are not reverted. Reverting updates safely requires field-level before/after snapshots, which should be implemented in a later production phase if full rollback is required.

The rollback result is saved in `batch.report.rollback` so repeated rollback attempts are idempotent from the user’s point of view.

## Tenant isolation and safety behavior

- Batch detail, error report, and rollback endpoints all query through `MasterDataImportBatch.objects.for_tenant(current_tenant)`.
- A tenant cannot access or rollback another tenant’s import batch.
- Rollback checks each target record’s `tenant_id` before deletion.
- Cross-tenant mutation deletion is blocked and reported, not silently ignored.
- No GET/read endpoint was changed to perform catalog or system seeding writes.

## Validation coverage added

New tests cover:

- mutation log and reconciliation summary saved for committed imports;
- JSON error report endpoint returns validation errors and remains tenant-scoped;
- rollback deletes created records from the owning tenant;
- cross-tenant rollback attempts return 404.

## Migration notes

No database migration was added. The new report, reconciliation, and rollback metadata are stored in the existing `MasterDataImportBatch.report` JSON field.

## Validation run

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
cd <project-root>
PYTHON_BIN=$PWD/.venv/bin/python make production-p4-import-check
```

Result: 32 tests passed.

Passed after validation-harness repair:

```bash
cd <project-root>
PYTHON_BIN=$PWD/.venv/bin/python make production-p2-tenant-hardening-check
PYTHON_BIN=$PWD/.venv/bin/python make production-p3-auth-check
```

Results:

- P2: 33 tests passed.
- P3: 71 tests passed.
