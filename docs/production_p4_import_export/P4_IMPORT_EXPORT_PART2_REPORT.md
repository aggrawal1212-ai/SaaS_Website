# P4 Part 2 Report: Programme and Fee Structure XLSX Import/Export

## Scope

This part extends the P4 XLSX master-data workflow beyond departments and people. The workbook now supports additional academic data sheets for programmes and fee structures while preserving the existing CSV and Departments/People sheet behaviour.

This remains local-first and backend-first. It does not yet add the full frontend import wizard or rollback workflow.

## Implemented

### Workbook sheet expansion

The generated XLSX sample now includes:

- `Departments and People`
- `Programmes`
- `Fee Structures`
- `Instructions`

The current master-data export now includes:

- current departments and people
- current programmes
- current fee structures and fee components

### Programme import

The `Programmes` sheet supports:

- Department Code
- Department/Schools/centers
- Programme Name
- Programme Code
- Level
- Duration
- Mode
- Status

Programme rows can reference a department by Department Code or by Department/Schools/centers. Invalid department references are reported as row/column validation errors and are skipped.

### Fee-structure import

The `Fee Structures` sheet supports:

- Programme Code
- Academic Year
- Fee Head
- Amount INR
- Notes

Multiple fee rows with the same Programme Code and Academic Year are grouped into one `FeeStructure` record with multiple component rows. The total amount is calculated from the uploaded fee components.

### Validation behaviour

Added validation for:

- missing Programme Name
- missing Programme Code
- invalid programme level
- invalid programme mode
- missing programme references for fee rows
- invalid/missing fee amount
- invalid/missing fee head
- invalid/missing academic year

The import now allows valid rows to be committed even when unrelated rows have validation errors. Rows with validation errors are skipped and kept in the saved import report.

### Import-batch report extension

The result payload and saved batch report now include:

- `programmes_created`
- `programmes_updated`
- `fee_structures_created`
- `fee_structures_updated`

No database migration was needed for these counters because they are stored inside the existing JSON report payload.

### Dependency preflight

The P4 check script now fails with a clear dependency message if `openpyxl` is missing instead of allowing Django import to fail with `ModuleNotFoundError`.

## Files changed

- `apps/api/apps/academics/master_data.py`
- `apps/api/tests/production_import_export/test_master_data_xlsx_import_export.py`
- `infra/scripts/production_p4_import_check.sh`
- `docs/production_p4_import_export/P4_IMPORT_EXPORT_PART2_REPORT.md`
- `docs/production_p4_import_export/NEXT_PART_CONTEXT.md`

## Validation performed

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p4-import-check
```

Result:

```text
Ran 20 tests — OK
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

P2 tenant hardening tests also reached the Django test result successfully:

```text
Ran 75 tests — OK
```

However, the outer Make command was terminated by the tool timeout before its final shell echo completed, so this report records the Django test result rather than claiming a clean full shell command exit.

## Local dependency fix

If local SQLite/Django runserver fails with:

```text
ModuleNotFoundError: No module named 'openpyxl'
```

install the updated API requirements inside the active API virtual environment:

```powershell
cd D:\SaaS_Website\apps\api
.\.venv\Scripts\activate
python -m pip install -r requirements\local.txt
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py runserver 8000 --settings=config.settings.local_sqlite
```

For Docker flow:

```powershell
docker compose run --rm api python manage.py migrate --noinput
docker compose up -d --build
```

## Honest limitations

Not yet implemented:

- committees/cells import
- facilities import
- document/disclosure import
- import rollback
- frontend XLSX import wizard
- explicit preview-batch selection before import
- large-file async processing

The current import endpoint can preview and import directly; a stricter production flow should later require an import to reference a saved preview batch checksum so that users cannot accidentally import a different file than the one they previewed.
