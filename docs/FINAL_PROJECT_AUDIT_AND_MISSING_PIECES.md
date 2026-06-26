# Final Project Audit and Missing Pieces

Status after L0 Part 2: local flow stabilization and fresh local setup verification are in place. Production/deployment/provider work remains paused.

## Correct product stage

The current product is an HEI SaaS Website Builder. It is not a full ERP in this stage.

## Stabilized in L0 Part 1

- Added `/dashboard/media` as a media hub for Documents and Gallery.
- Split dashboard behavior so a platform superuser with no tenant context sees platform operations only.
- Tenant website-builder links are hidden when there is no tenant context.
- Platform-only screens are guarded for platform staff.
- Module configuration labels ERP-style modules and full Admission Management as future/not enabled.
- Admissions and Exam Management dashboard routes no longer present themselves as active local modules.
- Added local-first docs referenced by the Makefile.
- Removed tenant-module GET backfill mutation; module rows are now created from explicit seed/setup/write paths.


## Stabilized in L0 Part 2

- `seed_platform` now also seeds website template presets and page-type catalogs, so fresh local setup does not depend on website-builder GET endpoints mutating data.
- Added read-only `verify_local_setup` management command for platform catalog verification after `migrate` + `seed_platform`.
- Added optional `--include-demo` verification for deterministic demo tenant completeness.
- `seed_demo_local` now creates tenant security controls, privacy purpose inventory and a local demo subscription row.
- Updated `smoke_local` so disabled future ERP modules returning `403` is accepted as correct local-first behavior.
- Added `infra/scripts/local_setup.sh` and Makefile targets for local init and verification.


## Stabilized in L4 Part 1

- `/dashboard/admissions` now provides a dedicated Admissions Information editor instead of a full Admission Management dashboard.
- The editor creates/updates the public `/pages/admissions` structured page with admission link, dates, notices/help links, brochure/prospectus, fee document and contact details.
- Public shortcut `/{tenantSlug}/admissions` redirects to `/{tenantSlug}/pages/admissions` for easier public access.
- The admission page type is explicitly informational and does not require or expose applicant forms, merit lists, verification, admission payments or full Admission ERP workflow.

## Still to verify locally

- Fresh Docker database initialization should now run `migrate`, `seed_platform`, then `verify_local_setup`.
- Platform-superuser institution creation.
- Master-admin login and tenant context detection.
- Start Website wizard on a clean institution.
- Public route rendering after setup.
- Documents and Gallery workflow through `/dashboard/media`.
- Mandatory disclosure workflow.
- Local frontend typecheck and backend tests.

## Known remaining phases

- L0 Part 2: fresh local setup reliability. Completed at patch level; user local run still needs confirmation.
- L1 Part 1: platform superuser to institution onboarding.
- L1 Part 2: master-admin first login and welcome flow.
- L2 Part 1: Start Website wizard completion.
- L2 Part 2: branding, homepage, navigation and footer.
- L3 Part 1: page builder and content publishing.
- L3 Part 2: notices, documents, gallery and media route verification.
- L4 Part 1: informational admissions page.
- L4 Part 2: disclosures and contact information.
- L5 Part 1: complete local public-site smoke.
- L5 Part 2: local bug-fix closeout.

## Non-negotiable constraints

- Keep read/report endpoints read-only.
- Do not seed from GET endpoints.
- Do not expand ERP modules during local website-builder completion.
- Do not convert admissions into full admission ERP.
- Do not resume deployment/provider/P13 work until local flow is proven.

## L1 Part 2 update — master-admin first-login flow

Status: patched for local validation.

Closed in this slice:

- Tenant context fallback is now stricter on the frontend: a dashboard route uses a membership fallback only when the account has exactly one active institution membership.
- `/dashboard/welcome` is tenant-guarded before loading tenant welcome APIs.
- Start Website is promoted as the primary first action on the institution dashboard and welcome page.
- Welcome checklist tenant action links no longer point to platform-only billing screens.
- Platform users without tenant context remain outside tenant welcome/checklist APIs.

Still to verify manually:

- Create a fresh institution from the platform onboarding screen.
- Login with the new master-admin credentials.
- Confirm every welcome checklist button opens an existing tenant page.
- Run Start Website and continue into L2 Part 1 fixes if the wizard exposes API or UI errors.

## L2 Part 1 update — Start Website wizard

Status: patched for local validation.

Closed in this slice:

- `/dashboard/website/setup` is tenant-context guarded.
- Start Website catalog GET now uses non-persisted defaults for missing tenant settings/config and does not create tenant setup records.
- The wizard exposes a setup-state summary so the master admin can see whether starter website records already exist.
- Preview remains read-only and must be generated before Apply in the UI.
- Apply saves the selected design preset into `WebsiteConfig.default_template_key`, even when the admin chooses not to apply the full design preset records.
- Apply returns a usable public preview URL and tests verify the public site config/homepage endpoints respond after setup.

Still to verify manually:

- Fresh tenant created through platform onboarding.
- Master-admin Start Website preview/apply in browser.
- Public homepage rendering at `/{tenantSlug}`.
- Whether generated draft pages need copy/label refinement before L3 page-builder work.

## L3 Part 1 closeout note

Page builder and public page rendering have been stabilized for local testing:

- public page creation supports automatic slug generation from title;
- duplicate tenant slugs return a controlled 400 response;
- public page index route `/{tenantSlug}/pages` exists;
- public page detail now uses the same public website header/navigation as the homepage;
- draft pages remain excluded from public routes.

Remaining later local checks include broader browser QA across all page types and content modules, plus final polish after user review.

## L3 Part 2 completion note

The notices/documents/gallery public-content slice now has a more coherent local flow:

- Public documents and notices support visitor search from the public page.
- Public notices, documents and gallery use the same compact public header introduced during L2 Part 2.
- Publishing a notice with an attached file makes that file public, preventing broken public notice attachments.
- Notice-category public counts now count only published, non-expired notices.
- The media hub now links documents, gallery and notice attachments together.

Remaining local-first work should continue with informational admissions, disclosures/contact, and full local smoke. Do not resume production/provider work yet.

## L4 Part 2 closeout note

L4 Part 2 adds a public contact page and improves the public disclosure pages with the same compact public header, public search/filter controls, and clearer review-status messaging. Official contact information and the public directory are still informational website content only. This phase does not add grievance, ticketing, admission helpdesk, student ERP, or full compliance automation beyond the existing disclosure workflow.
