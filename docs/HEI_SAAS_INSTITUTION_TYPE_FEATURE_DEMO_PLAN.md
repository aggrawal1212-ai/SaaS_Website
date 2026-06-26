# HEI SaaS Institution-Type Feature Access and Demo Website Plan

Date: 2026-06-17
Track: L6 — institution-type access profiles and complete sample website experience
Base source: `saas_website_source_20260617_l5_part4_browser_smoke_closeout.zip`

## Product decision

This remains an HEI SaaS Website Builder, not a full ERP. Super admin should control what the institution master admin can access at onboarding time. The master admin should then see either a complete sample website they can edit or a clean website-builder flow they can build from scratch.

Admissions remains informational only: admission link, dates, notices, brochure/document links and contact information. Do not add applicant accounts, application workflow, merit list, verification, payment, counselling, Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance, Inventory or other ERP workflows.

## L6 phases

### L6 Part 1 — institution-type feature access and login code foundation

Goal: add the access-control foundation to platform onboarding.

Implementation:
- Super admin selects institution type during onboarding.
- Super admin selects allowed local website-builder features for that institution type.
- Super admin enters an institution access code.
- Tenant master admin must enter email, password and institution access code at login when the tenant profile requires it.
- Backend stores only a hashed access code.
- Full ERP/future features are rejected during onboarding.
- Optional website features are applied through existing `TenantModule` rows.

Validation:
- Python syntax checks.
- Frontend typecheck.
- Local Docker checks should run after patch application.

### L6 Part 2 — complete demo blueprint model and catalog

Goal: define sample website blueprints per institution type before generating content.

Status: implemented in L6 Part 2.

Implementation:
- Created source-controlled blueprint definitions for university, private university, deemed university, autonomous college, affiliated college, college and general HEI.
- Each blueprint defines homepage sections, navigation, quick links, footer links, pages, notices, public document placeholders, gallery albums, contact directory, disclosure examples and informational admissions content.
- Added a read-only validation helper and local `list_demo_blueprints --validate` command.
- Added regression tests that enforce blueprint completeness and prevent ERP/admission-workflow terms from entering sample content.
- No database mutation was added to GET endpoints.

### L6 Part 3 — demo blueprint generator command/service

Goal: generate complete editable website content for a tenant.

Planned implementation:
- Add service/management command to apply a selected blueprint to a tenant.
- Generate pages, notices, documents, gallery sample records, contact entries, navigation, footer and homepage sections.
- Generated content must be ordinary tenant content, so the master admin can edit it.
- Add `force`/`dry_run` safeguards.

### L6 Part 4 — Start Website sample-vs-blank choice

Goal: let master admin choose how to begin.

Planned implementation:
- In Start Website wizard, show two options: “Edit complete sample website” and “Create my own website”.
- If sample is selected, apply the institution-type blueprint.
- If blank is selected, retain the current starter setup behavior.
- Show a preview summary of pages, notices, documents, gallery and disclosure content to be created.

### L6 Part 5 — public preview and acceptance smoke for all institution types

Goal: test the sample website experience end-to-end.

Planned implementation:
- Seed one sample tenant for each institution type or add a deterministic command to generate them locally.
- Browser smoke over core public routes for each institution type.
- Verify public content is editable from dashboard and public routes do not 404.

### L6 Part 6 — local closeout and handoff

Goal: close local bugs before any deployment/provider work resumes.

Planned implementation:
- Update local acceptance checklist and commands.
- Add final context file.
- Ensure ERP/future modules remain hidden/future-labelled.
- Resume deployment/provider planning only after this track is locally validated.

## Current L6 Part 2 scope

Implemented so far:
- L6 Part 1 backend institution feature profile allowlist.
- L6 Part 1 onboarding selected feature codes.
- L6 Part 1 onboarding institution access code hash.
- L6 Part 1 tenant login access-code validation.
- L6 Part 1 platform onboarding UI for feature selection and access code.
- L6 Part 1 login UI institution access-code field.
- L6 Part 2 complete demo blueprint catalog for all supported HEI institution types.
- L6 Part 2 blueprint validation helper, list command and regression tests.

Not implemented yet:
- Applying a blueprint to generate tenant-owned editable sample records.
- Start Website sample-vs-blank choice.
- Multi-institution-type seeded demo tenants.
- Browser smoke across all sample institution types.


## L6 Part 2 source files

```text
apps/api/apps/website_config/demo_blueprints.py
apps/api/apps/website_config/management/commands/list_demo_blueprints.py
apps/api/tests/local_access/test_l6_demo_blueprints.py
docs/DEMO_WEBSITE_BLUEPRINT_CATALOG.md
```

## L6 Part 2 validation command

```cmd
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprints --settings=config.settings.test -v 2 --keepdb
```

## L6 Part 3 status — generator service and command

Implemented in L6 Part 3:

- `apps.website_config.demo_blueprint_generator.apply_demo_blueprint_to_tenant` applies a selected blueprint to one tenant through an explicit write-side service.
- `python manage.py apply_demo_blueprint --tenant <slug>` previews the plan in dry-run mode.
- `python manage.py apply_demo_blueprint --tenant <slug> --apply` creates editable tenant content.
- The generator creates public website content only: pages, homepage sections, navigation, quick links, footer links, notices, document placeholders, gallery placeholders, contact entries, informational admissions page content and optional disclosure examples.
- GET/read endpoints remain read-only; the generator is not called from dashboard reads.

Next phase should connect this generator to the Start Website/dashboard flow so the master admin can choose between an editable sample website and a blank/manual website.

## L6 Part 4 — Start Website sample-vs-blank choice

The Start Website wizard now supports two explicit master-admin starter modes:

1. **Edit a complete sample website** — applies the selected demo blueprint as normal editable website-builder content. This is the recommended path for most institutions because it lets the admin see a realistic university/college website first, then replace sample text, notices, documents, gallery images, contact entries and disclosure examples.
2. **Create my own website** — preserves the previous custom wizard path using the selected design preset, selected public website features and selected homepage sections.

Sample mode is available only through explicit POST preview/apply actions. Catalog/read endpoints remain read-only and do not seed tenant content.

Sample mode remains informational website content only. It does not create applicant accounts, admission workflows, merit lists, verification, payment, counselling, student/faculty ERP, LMS, hostel, library, exam management, attendance, placement, alumni, grievance or inventory functionality.


## L6 Part 5 sample website guidance check

After applying a complete sample website through Start Website, run this read-only local check to confirm whether generated sample content still needs replacement:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo
```

Use `--fail-on-open-sample` in local acceptance scripts when you want the command to fail until sample page/document/gallery markers have been reviewed or replaced.

## L6 Part 6 status — sample review/replace closeout

L6 Part 6 adds the operational closeout step after a complete sample website is generated. Sample records now remain visible as sample-generated until the tenant admin edits/replaces them or explicitly marks the relevant content group reviewed.

Implemented review groups:

- pages;
- homepage sections;
- documents;
- gallery;
- all tracked sample markers.

This phase intentionally remains within website-builder content only. It does not add admission workflows, applicant accounts, ERP modules, LMS, examination management, payments, counselling, student/faculty modules, hostel, library, placement, alumni, grievance or inventory functionality.


## L6 Part 7 status — institution-type sample acceptance smoke

L6 Part 7 adds a deterministic local acceptance path for all supported HEI institution types.

Implemented:

- `prepare_institution_type_sample_sites` service and command.
- One local sample tenant per supported institution type.
- Dry-run by default; `--apply` is required to create/update tenants and public website content.
- Public website browser smoke for all generated sample tenants through `npm run e2e:sample-sites`.
- Tenant-scoped route checks for homepage, pages, admissions, notices, documents, gallery, contact, disclosures, search, robots.txt and sitemap.xml.

This remains local-first website-builder acceptance only. It does not add deployment/provider work or expand ERP/admission workflow scope.

## L6 Part 8 status — local closeout and handoff

L6 Part 8 consolidates the local acceptance path for institution-type access and complete sample website generation.

Implemented:

- `docs/L6_LOCAL_CLOSEOUT_AND_HANDOFF.md` as the L6 closeout/handoff document.
- `infra/scripts/local_l6_acceptance.sh` for Docker-based L6 local validation from Git Bash/WSL/Linux/macOS.
- `infra/scripts/local_l6_acceptance.ps1` for Windows PowerShell.
- `make local-l6-acceptance` shortcut.

The closeout script runs migrations, platform seed, setup verification, blueprint validation, sample-site preview/apply, targeted backend L6 tests and frontend typecheck. Browser smoke remains opt-in through `RUN_BROWSER_SMOKE=1` so local first-time Playwright installation does not block non-browser checks.

No deployment/provider/P13 work is resumed in this phase.

## L7 Part 1 — Local pilot-readiness reporting

Status: completed.

Purpose: provide a read-only pilot-readiness report and consolidated local commands after L6.

Delivered:

- `check_local_pilot_readiness` management command;
- `apps/api/apps/website_config/pilot_readiness.py` read-only report service;
- local shell and PowerShell pilot-readiness scripts;
- `make local-l7-pilot-readiness` shortcut;
- `docs/L7_LOCAL_PILOT_READINESS.md` pilot walkthrough and command guide;
- regression tests for blocked/missing sample-site state and ready sample-site state.

Scope remains unchanged: HEI website-builder only, no ERP/admission workflow expansion and no deployment/provider/P13 work.


## L7 Part 2 — User-facing local pilot polish

Status: completed.

The read-only pilot-readiness report is now available in the platform dashboard at `/dashboard/platform/pilot-readiness`. This gives the platform super-admin a clear view of institution-type sample site readiness, blockers, commands and public sample URLs without using only CLI output. The endpoint behind the screen is platform-only and read-only.


## L7 Part 3 status — local pilot walkthrough package

Completed as a documentation and platform-dashboard polish slice. The implementation adds a platform-only walkthrough page at `/dashboard/platform/pilot-walkthrough`, a reusable walkthrough data catalog in the frontend, a public sample-site route sheet, and `docs/LOCAL_PILOT_WALKTHROUGH_PACKAGE.md`.

The walkthrough keeps the product scope limited to HEI website building: institution onboarding, institution type/feature selection, login access code, Start Website sample-vs-blank flow, sample-content review and public website tour. ERP and full admission workflow remain outside the local pilot scope.


## L7 Part 4 status — local pilot feedback readiness

L7 Part 4 adds a platform-only local feedback page at `/dashboard/platform/pilot-feedback`. The page is browser-local and does not write to the backend. It helps the operator capture feedback from the local pilot walkthrough across superadmin onboarding, institution access-code handoff, Start Website sample-vs-blank choice, sample replacement guidance and public website review.

Use this phase to export markdown or JSON feedback before asking for another local-polish implementation slice.
