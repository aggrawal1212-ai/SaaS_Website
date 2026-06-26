# Next Part Context — After P4 Part 8

Date: 2026-06-14  
Project: SaaS_Website / HEI SaaS Platform

## Current completed point

P4 Part 8 has been implemented after P4 Part 7 import reconciliation and frontend polish.

Confirmed working in this source:

- P4 Part 4 document/disclosure XLSX support remains present.
- P4 Part 5 mutation tracking, reconciliation, JSON error-report endpoint, and conservative created-record rollback remain present.
- P4 Part 6 import wizard remains present at `/dashboard/master-data`.
- P4 Part 7 import-history and batch-detail routes remain present:
  - `/dashboard/master-data/imports`
  - `/dashboard/master-data/imports/[batchId]`
- P4 Part 8 now adds:
  - management command `cleanup_import_batches`;
  - dry-run-first cleanup policy;
  - default preview/dry-run-only retention cleanup;
  - tenant slug, status, mode, JSON, and execution flags;
  - tenant-safe `DELETE /api/v1/master-data/batches/<batch_id>/` for preview batches only;
  - frontend “Delete preview” control on the import-history page.

## Files changed in P4 Part 8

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

## Validation commands that passed

```bash
cd apps/api
../../.venv/bin/python manage.py check --settings=config.settings.test
../../.venv/bin/python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

```bash
cd <project-root>
PYTHON_BIN=$PWD/.venv/bin/python make production-p4-import-check
PYTHON_BIN=$PWD/.venv/bin/python make production-p2-tenant-hardening-check
PYTHON_BIN=$PWD/.venv/bin/python make production-p3-auth-check
```

Results:

- P4: 35 tests passed.
- P2: 33 tests passed.
- P3: 71 tests passed.

```bash
cd apps/web
npx tsc --noEmit
```

Result: TypeScript validation passed.

## Build validation note

`npm run build` was not rerun in Part 8. The earlier Part 7 build attempt reached the Next.js route summary but did not return before the sandbox timeout. Rerun locally for a clean exit code when needed.

## Rule to preserve

Do not add catalog/system seeding writes to GET/read endpoints. Any seeding must remain in migrations, management commands, setup scripts, or explicit write/admin flows only.

## Recommended next implementation part

P4 Part 9 — Background Import Job Scaffold and Progress Polling Foundation.

Suggested bounded scope:

1. Add an import job model or lightweight job-report abstraction if compatible with current architecture.
2. Keep execution local/synchronous by default, but shape the API so a background worker can be plugged in later.
3. Add job status fields/payloads such as queued, running, completed, failed, cancelled.
4. Add a polling endpoint for import job status.
5. Add tests for tenant-scoped job visibility and safe status transitions.
6. Optionally add frontend progress UI placeholders without requiring Celery/Redis yet.

Alternative if avoiding new model/migration in the next part:

P4 Part 9 can instead add richer workbook row preview per sheet before introducing async jobs.

## Remaining P4 limitations

- Import execution is still synchronous.
- Rollback still deletes created records only and does not revert updates.
- The import detail UI summarizes issues but is not a full spreadsheet-like row viewer.
- Cleanup is command/API driven; there is no scheduled retention job yet.
