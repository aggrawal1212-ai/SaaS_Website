# P4 Part 9 — Export Closeout Report

Date: 2026-06-14  
Source baseline: `saas_website_source_20260614_120558.zip`

## Scope

This part closes two remaining P4 export gaps identified while checking the latest source against the production SaaS plan:

1. Page inventory export.
2. Tenant audit-log export.

No import logic, schema changes, public rendering changes, or unrelated phase work was included.

## Implemented Changes

### 1. Page Inventory sheet in master-data XLSX export

`GET /api/v1/master-data/export.xlsx` now includes a tenant-scoped `Page Inventory` sheet with:

- Page ID
- Title
- Slug
- Page Type
- Status
- Published At
- SEO Title
- SEO Description
- Summary
- Navigation Links count
- Created At
- Updated At

The helper is read-only and intentionally does not seed or update page-type catalogues from this GET/export path.

### 2. Audit log XLSX export

Added:

```text
GET /api/v1/audit-logs/export.xlsx
```

The endpoint:

- uses the same tenant-scoped audit filtering logic as the audit list/summary views;
- supports existing filters such as `action`, `category`, `risk`, `actor`, `object_type`, `object_id`, `start`, `end`, and `q`;
- does not accept a tenant ID or tenant slug from the client;
- requires `audit.view_tenant` permission;
- exports only the current tenant's audit logs.

### 3. Tests

Added tests proving:

- master-data XLSX export contains a `Page Inventory` sheet;
- page inventory export excludes another tenant's public pages;
- audit XLSX export is filterable;
- audit XLSX export excludes another tenant's audit logs;
- users without `audit.view_tenant` cannot export audit logs.

## Validation

Passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Observed results:

```text
P4 import/export checks: 38 tests OK
P2 tenant hardening checks: 33 tests OK
P3 authentication and RBAC checks: 71 tests OK
```

## Migration Notes

No database migration is required.

## Known Remaining P4 Limitations

P4 is now close to functionally complete for the current model set, but these items should remain tracked:

- Dedicated course/syllabus model import/export is not implemented because the latest source has Program and AcademicCalendar models but no separate Course/Syllabus model.
- Full rollback remains conservative: created records can be deleted, but updated records are not reverted.
- Frontend should add a visible audit-log export button in a later UI polish slice.
- Import-generated page review is supported indirectly through created/updated pages and import mutation logs, but there is not yet a dedicated generated-page review workflow.
