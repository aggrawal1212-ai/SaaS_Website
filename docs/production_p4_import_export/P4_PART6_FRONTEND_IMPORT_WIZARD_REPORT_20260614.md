# P4 Part 6 — Frontend Import Wizard and Batch Detail UI

Date: 2026-06-14  
Project: SaaS_Website / HEI SaaS Platform

## Scope implemented

This part adds a frontend-first import operations UI on the existing dashboard master-data page. It uses the P4 backend endpoints already introduced for XLSX sample/export, import previews, saved batch reports, JSON error reports, and conservative rollback.

Implemented items:

- Expanded the dashboard import center at `apps/web/src/app/dashboard/master-data/master-data-client.tsx`.
- Added Excel workbook download support alongside the legacy CSV sample download.
- Added current institution XLSX export download.
- Updated upload control to accept `.csv` and `.xlsx` files.
- Added visible workbook coverage for:
  - Departments and people;
  - Programmes;
  - Fee Structures;
  - Committees and Cells;
  - Facilities;
  - Document Categories;
  - Documents;
  - Disclosure Items;
  - Disclosure Attachments.
- Added stronger Import Preview behavior:
  - preview message distinguishes clean preview vs validation errors;
  - commit button is disabled when preview has validation errors;
  - preview/import result panels show P4 counters beyond departments/people.
- Added saved import batch list.
- Added selected batch detail panel with:
  - status, mode, upload time, row counts, and validation count;
  - validation errors, warnings, skipped rows;
  - sheet counters;
  - model action counters;
  - reconciliation summary.
- Added JSON error report download button.
- Added rollback button when a committed batch has rollback-supported created records.
- Added clear rollback safety warnings in the UI.

## Frontend API additions

Updated `apps/web/src/lib/master-data.ts` with typed helpers for:

- `downloadMasterDataSampleXlsx()`
- `downloadMasterDataExportXlsx()`
- `fetchMasterDataImportBatches()`
- `fetchMasterDataImportBatch(id)`
- `fetchMasterDataErrorReport(id)`
- `downloadMasterDataBatchErrorReport(id)`
- `rollbackMasterDataImportBatch(id)`

Also expanded import result types to include P4 counters for programmes, fee structures, committees, facilities, documents, disclosures, mutation log, reconciliation, and batch report data.

## Safety behavior preserved

- No new GET/read endpoint writes were added.
- The frontend continues to use backend tenant resolution and does not send tenant IDs.
- Rollback is displayed only as a conservative created-record rollback, not as a full database restore.
- The UI states that document/disclosure XLSX import handles metadata and mappings only; binary uploads remain in the document library.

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

Passed:

```bash
cd <project-root>
PYTHON_BIN=$PWD/.venv/bin/python make production-p2-tenant-hardening-check
PYTHON_BIN=$PWD/.venv/bin/python make production-p3-auth-check
```

Results:

- P2: 33 tests passed.
- P3: 71 tests passed.

Passed:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Partially validated:

```bash
cd apps/web
npm run build
```

The Next.js build compiled successfully, TypeScript passed, and static pages were generated. In this sandbox the command did not return control before the execution timeout after printing the route summary, so it is recorded as partial rather than a clean completed build command.

## Migration notes

No database migration was added in this part. This is a frontend/API-client update using existing backend endpoints and existing `MasterDataImportBatch.report` JSON data.
