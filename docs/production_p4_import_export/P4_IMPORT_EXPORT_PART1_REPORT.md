# P4 Part 1 Report: XLSX Master-Data Import/Export Foundation

## Scope

This part starts Phase P4 by converting the existing CSV-only academic master-data workflow into a native Excel-compatible workflow for the first stable data set: departments and people/faculty/staff profiles.

The implementation intentionally remains local-first and backend-first. It does not yet attempt the full P4 scope for programmes, courses, committees, facilities, disclosures, rollback, or multi-step frontend import wizard.

## Implemented

### Native XLSX template download

Added:

- `GET /api/v1/master-data/sample.xlsx`

The generated workbook contains:

- `Departments and People` sheet with current configured column labels.
- sample rows derived from configured/system columns.
- `Instructions` sheet with preview/import rules.

CSV template compatibility remains available:

- `GET /api/v1/master-data/sample.csv`

### Native XLSX upload preview/import

Existing endpoints now accept both `.csv` and `.xlsx`:

- `POST /api/v1/master-data/preview/`
- `POST /api/v1/master-data/import/`

The XLSX parser supports normal workbook uploads and ignores helper sheets named `Instructions`, `Readme`, or `Help`.

### Validation report improvements

The import result now includes:

- `source_format`
- `import_batch_id`
- `validation_errors`
- row/sheet/column level validation messages
- duplicate warnings for repeated departments or likely duplicate employees

Validation currently covers:

- missing required department column/header
- missing department value in a row
- invalid email values
- invalid number values
- invalid URL values

Rows with validation errors are not imported.

### Saved import batch reports

Added model:

- `academics.MasterDataImportBatch`

Each preview/import creates a tenant-scoped report row containing:

- uploader
- source format
- original filename
- preview/import mode
- dry-run flag
- counters
- warnings
- validation errors
- skipped rows
- preview rows
- full result report

Added endpoints:

- `GET /api/v1/master-data/batches/`
- `GET /api/v1/master-data/batches/<uuid>/`

Batch access is tenant-scoped.

### Current master-data export

Added:

- `GET /api/v1/master-data/export.xlsx`

The export workbook contains current departments and people profiles using the active configured sheet columns.

### Audit logging

Preview/import actions now record audit events:

- `master_data.previewed`
- `master_data.imported`

## Files changed

- `apps/api/requirements/base.txt`
- `apps/api/apps/academics/models.py`
- `apps/api/apps/academics/migrations/0005_masterdataimportbatch.py`
- `apps/api/apps/academics/master_data.py`
- `apps/api/apps/academics/serializers.py`
- `apps/api/apps/academics/views.py`
- `apps/api/apps/academics/urls.py`
- `apps/api/apps/core/management/commands/local_mvp_report.py`
- `apps/api/tests/production_import_export/test_master_data_xlsx_import_export.py`
- `infra/scripts/production_p4_import_check.sh`
- `Makefile`

## Validation performed

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p4-import-check
```

Result:

```text
Ran 15 tests — OK
P4 import/export checks passed.
```

Also validated:

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p3-auth-check
```

Result:

```text
Ran 71 tests — OK
P3 authentication and RBAC checks passed.
```

## Honest limitations

This is P4 Part 1, not full P4.

Not yet implemented:

- programme/course XLSX import
- committee/cell XLSX import
- facilities import
- document/disclosure import
- import rollback
- frontend import wizard for XLSX preview mapping
- user-configurable per-upload column mapping screen beyond the existing configured column/alias workflow
- large-file streaming/chunked background processing

The existing configured-column + alias mapping provides a safe first step, but a full production import wizard should later allow uploaded header-to-field mapping before import.
