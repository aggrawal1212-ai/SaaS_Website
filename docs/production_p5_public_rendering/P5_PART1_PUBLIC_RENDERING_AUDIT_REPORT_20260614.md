# P5 Part 1 — Public Website Rendering Audit and Route Contract Hardening

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Scope

This part starts Phase P5 without rewriting the whole public website. It audits the current public rendering surface, adds a repeatable inventory command, and hardens public route behavior where the audit found safety gaps.

## Implemented

### 1. Public rendering inventory command

Added a read-only command:

```bash
python manage.py audit_public_rendering --settings=config.settings.test
```

Supported options:

```bash
--format markdown|json
--output <path>
--fail-on-missing-route
```

The command reports:

- public API route contracts;
- corresponding frontend route/source files;
- system page type defaults;
- page types with dedicated frontend renderers;
- page types still using the generic structured renderer;
- recommended specialized-template gaps for P5.

Generated inventory:

```text
docs/production_p5_public_rendering/P5_PART1_PUBLIC_RENDERING_INVENTORY_20260614.md
```

### 2. Public route contract tests

Added tests for these public API surfaces:

- site config;
- homepage payload;
- published page list;
- published page detail;
- notices;
- gallery;
- contact;
- public document library;
- disclosures;
- search.

The tests verify stable payload keys, tenant scoping, and no accidental exposure of another tenant's public pages.

### 3. Read-only public GET hardening

Fixed public GET paths so they no longer create fallback settings/theme/website-config rows just by being read.

Relevant changes:

- `TenantSettings` fallback is now returned without `get_or_create()` from public reads.
- `TenantTheme` fallback is now returned without `get_or_create()` from public reads.
- public website config payload can now be built from unsaved defaults when a tenant does not yet have a `WebsiteConfig` row.
- public page detail can now render schema defaults without seeding `PageTypeCatalog` from a public GET.

This preserves the existing local-first rule: read endpoints should not perform catalogue/system seeding writes.

### 4. Public availability enforcement expanded

The audit found that public documents and public search were not using the same public-site availability gate as pages, notices, gallery, contact, and disclosures.

Fixed:

- `GET /api/v1/public/<tenant>/documents/` now rejects disabled or maintenance-mode sites.
- `GET /api/v1/public/<tenant>/search/` now rejects disabled or maintenance-mode sites.

This keeps public availability behavior consistent across public website modules.

### 5. P5 validation script and Make target

Added:

```text
infra/scripts/production_p5_public_rendering_check.sh
```

Added Make target:

```bash
make production-p5-public-rendering-check
```

## Current audit result

The current source has:

- 39 default page types;
- 9 public route contracts checked;
- 0 missing public frontend route files;
- 4 specialized page renderers currently mapped:
  - `department_page`
  - `faculty_profile`
  - `staff_directory`
  - `authority_profile`
- 35 page types still rendered by the generic structured renderer;
- 34 page types where a specialized renderer is recommended for the production public website.

The generic renderer remains a safe fallback. The gap is public-site polish and academic specificity, not a route-breaking defect.

## Validation

Passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Results:

```text
P5 public rendering checks: 6 tests OK
P4 import/export checks: 38 tests OK
P2 tenant hardening checks: 33 tests OK
P3 authentication and RBAC checks: 71 tests OK
```

Frontend type-check was not run because `apps/web/node_modules` was not present in this sandbox after the latest source extraction.

## Migration notes

No database migration is required.

## Remaining P5 gaps

Recommended next implementation order:

1. P5 Part 2 — specialized statutory/compliance public renderers:
   - UGC public self-disclosure;
   - disclosure page;
   - IQAC;
   - NAAC;
   - NIRF;
   - AISHE;
   - RTI;
   - grievance;
   - committee/cell.
2. P5 Part 3 — specialized academics/student renderers:
   - about institution;
   - programme;
   - syllabus;
   - academic calendar;
   - timetable;
   - admission;
   - examination;
   - library;
   - student services.
3. P5 Part 4 — public search UX and result grouping.
4. P5 Part 5 — accessibility and no-content empty-state pass over public frontend templates.
