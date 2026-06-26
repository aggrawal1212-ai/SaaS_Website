# P4 Part 8 Report — Import Retention, Cleanup, and Operational Controls

Date: 2026-06-14  
Project: SaaS_Website / HEI SaaS Platform

## Scope implemented

This part continued P4 after import reconciliation and kept the work bounded to import-batch retention and safe cleanup controls.

Implemented backend operational controls:

- Added a retention service for master-data import batch reports.
- Added a management command:

```bash
python manage.py cleanup_import_batches --older-than-days 30
```

- The command is dry-run by default.
- The default policy selects only preview / dry-run batches older than the configured age.
- Committed imports are preserved by default.
- Added filters:
  - `--older-than-days N`
  - `--tenant-slug <slug>`
  - `--mode preview|import|all`
  - `--status completed|failed|all`
  - `--include-committed`
  - `--delete`
  - `--json`
- Added tenant-safe deletion of individual preview batches through the existing batch-detail API:

```http
DELETE /api/v1/master-data/batches/<batch_id>/
```

- The delete endpoint refuses committed import batches.
- Cross-tenant batch deletion remains rejected by the tenant-scoped queryset.
- Added audit events for cleanup/deletion actions.

Implemented frontend controls:

- Added `deleteMasterDataImportBatch()` API-client helper.
- Added “Delete preview” control on the import-history page for preview/dry-run batches only.
- Added a confirmation prompt explaining that committed imports cannot be deleted from the history page and that the action deletes the report only.
- Reloads the current filtered batch list after successful deletion.

## Files changed or added

- `apps/api/apps/academics/import_retention.py`
- `apps/api/apps/academics/management/__init__.py`
- `apps/api/apps/academics/management/commands/__init__.py`
- `apps/api/apps/academics/management/commands/cleanup_import_batches.py`
- `apps/api/apps/academics/views.py`
- `apps/api/tests/production_import_export/test_master_data_xlsx_import_export.py`
- `apps/web/src/lib/master-data.ts`
- `apps/web/src/app/dashboard/master-data/imports/import-batch-history-client.tsx`
- `docs/production_p4_import_export/P4_PART8_IMPORT_RETENTION_CLEANUP_REPORT_20260614.md`
- `docs/production_p4_import_export/NEXT_PART_CONTEXT.md`

## Validation performed

Backend checks:

```bash
cd apps/api
../../.venv/bin/python manage.py check --settings=config.settings.test
../../.venv/bin/python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Result: passed. No migrations detected.

P4 import/export validation:

```bash
cd <project-root>
PYTHON_BIN=$PWD/.venv/bin/python make production-p4-import-check
```

Result: passed. 35 tests OK.

Regression validation:

```bash
PYTHON_BIN=$PWD/.venv/bin/python make production-p2-tenant-hardening-check
PYTHON_BIN=$PWD/.venv/bin/python make production-p3-auth-check
```

Results:

- P2 tenant hardening: 33 tests OK.
- P3 authentication/RBAC: 71 tests OK.

Frontend validation:

```bash
cd apps/web
npx tsc --noEmit
```

Result: passed.

Production build was not rerun in this part. Previous Part 7 build attempt reached the route summary but did not return before sandbox timeout.

## Migration notes

No database migration is required. The new retention behavior uses the existing `MasterDataImportBatch` model and deletes only selected batch report records.

## Retention policy recommendation

Local-first development:

- Keep committed import batches.
- Clean preview batches older than 7–14 days if the local database is used heavily.
- Suggested local command:

```bash
python manage.py cleanup_import_batches --older-than-days 14 --delete
```

Production default:

- Keep committed import batches for audit/reconciliation until a formal data-retention policy is approved.
- Clean preview/dry-run batches older than 30–90 days depending on storage and institutional audit requirements.
- Suggested production dry-run first:

```bash
python manage.py cleanup_import_batches --older-than-days 60 --json
```

Then execute only after reviewing the selected batches:

```bash
python manage.py cleanup_import_batches --older-than-days 60 --delete
```

Tenant-specific cleanup:

```bash
python manage.py cleanup_import_batches --tenant-slug demo --older-than-days 30 --delete
```

Committed import deletion:

- Do not routinely delete committed imports.
- The command can select committed imports only with `--include-committed`; this should be reserved for explicit data-retention operations after backup/export review.

## Security and tenant-isolation notes

- The API delete path uses `MasterDataImportBatch.objects.for_tenant(get_current_tenant(request))`, so direct IDs from another tenant return 404.
- The delete endpoint refuses committed import batches with HTTP 400.
- The management command supports tenant filtering and preserves committed imports by default.
- No GET/read endpoint writes or seeding behavior was added.

## Known limitations retained

- There is no archive state for import batches; cleanup is physical deletion of selected batch reports.
- Committed import rollback remains conservative and supports created-record deletion only.
- Import execution is still synchronous.
- There is no background scheduled job yet; cleanup is command-driven.
