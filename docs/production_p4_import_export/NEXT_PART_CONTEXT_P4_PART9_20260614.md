# Next Part Context after P4 Part 9

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Latest Completed Part

P4 Part 9 — Export Closeout.

Implemented:

- Tenant-scoped `Page Inventory` sheet in `GET /api/v1/master-data/export.xlsx`.
- Tenant-scoped `GET /api/v1/audit-logs/export.xlsx`.
- Tests for page inventory export, audit export filtering, cross-tenant isolation, and permission rejection.

Validation passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Results:

```text
P4 import/export checks: 38 tests OK
P2 tenant hardening checks: 33 tests OK
P3 authentication and RBAC checks: 71 tests OK
```

## Important Rules to Preserve

- Treat the latest source ZIP or patched working tree as the only source of truth.
- Do not seed catalogue/system data in GET/read/export endpoints.
- Patch ZIPs must include only changed/new files with relative paths.
- Continue in bounded parts.
- Keep local-first behavior stable unless explicitly entering production/cloud hardening.

## Recommended Next Package

Start **P5 Part 1 — Public Website Rendering Audit and Template Gap Map**.

Do not immediately rewrite the whole public website. First inspect:

- current public routes and renderers;
- page types supported by `website_config`;
- public page serializers and structured content output;
- search indexing behavior;
- empty-state behavior;
- accessibility basics in frontend public templates.

Then implement a bounded slice, preferably:

1. Add public-rendering inventory/check command or test helper.
2. Add route-level tests for public homepage, pages, notices, gallery, contact, and disclosure URLs.
3. Add no-content/empty-state hardening where missing.
4. Add a report listing which specialized academic renderers still need work.

## Known Remaining Items from P4

- Dedicated Course/Syllabus import/export remains blocked by missing Course/Syllabus domain models.
- Import rollback does not revert updates; it only deletes safely tracked created records.
- Frontend audit export button is not yet added.
- A dedicated generated-page review workflow is still future work.
