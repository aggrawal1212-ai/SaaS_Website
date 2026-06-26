# P4 Part 3 Report: Committees/Cells and Facilities XLSX Import/Export

## Scope

This part extends the P4 academic master-data workbook beyond departments, people, programmes, and fee structures. The workbook now supports governance/statutory committee data and central facility/infrastructure pages.

This is still backend-first and local-first. It does not add the full frontend import wizard, rollback, async imports, or document/disclosure import.

## Implemented

### Workbook sheet expansion

The generated XLSX sample now includes:

- `Departments and People`
- `Programmes`
- `Fee Structures`
- `Committees and Cells`
- `Facilities`
- `Instructions`

The XLSX export now includes current:

- departments and people
- programmes
- fee structures
- committees/cells and their members
- central facility public pages

### Committees and Cells import

The `Committees and Cells` sheet supports:

- Committee Code
- Committee/Cell Name
- Committee Type
- Description
- Member Name
- Member Role
- Member Email
- Member Employee Code
- Sequence
- Status

The import creates or updates `Committee` records by tenant + committee code. If member fields are supplied, it creates or updates a matching `PeopleProfile` and links it through `CommitteeMember`.

Supported committee type mappings include governance, statutory, grievance, anti-ragging, ICC, IQAC, finance, academic, and other.

### Facilities import

The `Facilities` sheet supports:

- Facility Code
- Facility Name
- Facility Category
- Description
- Location
- Contact Person
- Contact Email
- Contact Phone
- Status

Because the current local-first codebase does not have a separate Facility model, facility imports create or update `PublicPage` records with:

- `page_type_key = central_facility_page`
- slug pattern `facility-<facility-code-or-name>`
- structured content containing facility details
- draft/published/archived status mapping

This avoids a database migration while still giving Master Admins import/export support for public facilities.

### Validation behaviour

Added validation for:

- missing Committee/Cell Name
- invalid Member Email
- missing Facility Name
- invalid Contact Email

Invalid committee/facility rows are skipped and reported with sheet, row, column, and reason. Valid rows in other sheets still import.

### Import-batch report extension

The result payload and saved batch report now include:

- `committees_created`
- `committees_updated`
- `committee_members_created`
- `committee_members_updated`
- `facilities_created`
- `facilities_updated`

No database migration was needed because these counters are stored inside the existing JSON report payload.

## Files changed

- `apps/api/apps/academics/master_data.py`
- `apps/api/tests/production_import_export/test_master_data_xlsx_import_export.py`
- `docs/production_p4_import_export/P4_IMPORT_EXPORT_PART3_REPORT.md`
- `docs/production_p4_import_export/NEXT_PART_CONTEXT.md`

## Validation performed

```bash
PYTHON_BIN=/mnt/data/saas_latest/.venv/bin/python make production-p4-import-check
```

Result:

```text
Ran 24 tests — OK
P4 import/export checks passed.
```

P3 regression:

```bash
PYTHON_BIN=/mnt/data/saas_latest/.venv/bin/python make production-p3-auth-check
```

Result:

```text
Ran 71 tests — OK
P3 authentication and RBAC checks passed.
```

P2 regression:

```bash
PYTHON_BIN=/mnt/data/saas_latest/.venv/bin/python make production-p2-tenant-hardening-check
```

Result:

```text
Ran 75 tests — OK
P2 tenant hardening checks passed.
```

## Honest limitations

Not yet implemented:

- document/disclosure import
- import rollback
- stricter preview-to-import confirmation
- frontend XLSX import wizard
- large-file/background import processing
- separate facility domain model

The facility import currently uses structured public pages, which is appropriate for this local-first phase because the existing product already renders facilities as academic public pages. A separate Facility model can be added later only if the product needs richer facility inventory management.
