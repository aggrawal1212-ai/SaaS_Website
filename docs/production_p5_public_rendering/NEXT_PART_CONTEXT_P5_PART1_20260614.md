# Next Part Context after P5 Part 1

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Latest Completed Part

P5 Part 1 — Public Website Rendering Audit and Route Contract Hardening.

Implemented:

- Read-only public rendering inventory command:
  - `python manage.py audit_public_rendering --settings=config.settings.test`
- Generated inventory report:
  - `docs/production_p5_public_rendering/P5_PART1_PUBLIC_RENDERING_INVENTORY_20260614.md`
- Public route contract tests for:
  - site config;
  - homepage;
  - pages list/detail;
  - notices;
  - gallery;
  - contact;
  - documents;
  - disclosures;
  - search.
- Public GET hardening so public reads do not create fallback `TenantSettings`, `TenantTheme`, `WebsiteConfig`, or page-type-catalog rows.
- Public document and public search endpoints now respect disabled public sites and maintenance mode.
- Added validation script and Make target:
  - `infra/scripts/production_p5_public_rendering_check.sh`
  - `make production-p5-public-rendering-check`

Validation passed:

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

Frontend `npx tsc --noEmit` was not run because `apps/web/node_modules` was absent in the sandbox after extracting the latest source.

## Important Rules to Preserve

- Treat the latest patched working tree as source of truth.
- Do not seed catalogue/system data inside GET/read endpoints.
- Public endpoints must respect tenant status, `public_site_enabled`, and maintenance mode.
- Public document/search routes must not expose disabled or maintenance-mode sites.
- Public file URLs must remain public-only; private/restricted file assets must not be emitted publicly.
- Continue in bounded parts and package only changed/new files.

## Current P5 Audit Snapshot

- Default page types: 39
- Public route contracts checked: 9
- Missing frontend public route files: 0
- Specialized page renderers currently mapped: 4
  - `department_page`
  - `faculty_profile`
  - `staff_directory`
  - `authority_profile`
- Page types still using generic fallback: 35
- Recommended specialized-renderer gaps: 34

The generic renderer is safe and functional, but it is not enough for a polished production academic public website.

## Recommended Next Package

Start **P5 Part 2 — Statutory and Compliance Public Renderers**.

Keep it bounded. Do not rewrite all public templates at once.

Recommended scope:

1. Add specialized frontend renderers for these page types first:
   - `ugc_public_self_disclosure`
   - `disclosure_page`
   - `iqac_page`
   - `naac_page`
   - `nirf_page`
   - `aishe_page`
   - `rti_page`
   - `grievance_page`
   - `committee_page`
2. Add empty-state blocks for missing documents/members/links.
3. Add accessible headings and semantic sections.
4. Add frontend type-check validation if dependencies are installed.
5. Keep backend unchanged unless a route contract issue is found.

Suggested validation after next part:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npx tsc --noEmit
```
