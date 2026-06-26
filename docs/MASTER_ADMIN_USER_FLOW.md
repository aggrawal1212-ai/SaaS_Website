# Master Admin User Flow

This is the intended institution master-admin journey for the local website-builder scope.

## Preconditions

A platform superuser has already created:

- an institution record;
- the first master-admin user;
- active tenant membership and role assignment;
- platform catalog seed data through `seed_platform`.

## Flow

1. Open `http://localhost:3000/auth/login`.
2. Sign in as the institution master admin.
3. Confirm `/dashboard` shows the institution website-builder dashboard, not platform operations.
4. Open Welcome Checklist if available.
5. Run Start Website.
6. Configure branding: institution name, logo/media reference, colors and public identity.
7. Configure homepage sections.
8. Create or review public pages.
9. Configure navigation and footer.
10. Publish notices and contact information.
11. Upload documents and gallery images through Media Library.
12. Complete mandatory disclosures.
13. Open the public preview route `/{tenantSlug}`.
14. Run Launch Centre readiness checks only after the website content is usable locally.

## Admissions information in current scope

Admissions is public website information only. Use:

- a public page such as `/pages/admissions`;
- notices/notifications;
- important dates in page or notice content;
- brochure/document links from Media Library;
- external admission portal URL if required;
- contact information.

Do not use this phase for full application forms, applicant accounts, verification, merit lists, admission payments or admission ERP.

## Future modules

The following modules must not appear as completed local features:

- Student ERP;
- Faculty ERP;
- LMS;
- Hostel;
- Library;
- Exam Management;
- Attendance;
- Placement;
- Alumni;
- Grievance;
- Inventory;
- full Admission Management.

If they are visible in module configuration, they must be marked as future/not enabled.

## Platform handoff expectations before master-admin login

The platform operator should share only these details with the first master admin:

- login URL;
- master-admin email;
- initial password created during onboarding;
- public preview URL;
- dashboard/welcome checklist URL;
- starter package or handoff summary if required for local training.

The handoff API and markdown export do not return the password. Share the initial password through a local/offline administrative channel and ask the master admin to change it later when password-change UX is completed.

## L1 Part 2 first-login expectations

After a platform operator creates an institution and the first master-admin account, the master-admin login should behave as follows:

1. `/dashboard` resolves an institution context only when the API reports a current tenant or the account has exactly one active institution membership.
2. The tenant dashboard must show website-builder tools only, not platform operations.
3. Start Website must be visible as the primary first action in the dashboard header and welcome banner.
4. `/dashboard/welcome` is tenant-context guarded. Platform users without an institution context should not see the tenant checklist.
5. Checklist links should stay inside tenant-accessible routes. They must not point to `/dashboard/platform/...` screens.
6. The billing/plan item in the welcome checklist is informational only for the tenant; platform billing operations remain platform-only.
7. Academic directory items are basic public website directory content, not a full Student ERP or Faculty ERP workflow.

Recommended manual check:

```text
1. Login as platform superuser.
2. Confirm /dashboard shows only platform operations.
3. Create institution and first master admin.
4. Logout.
5. Login as the new master admin.
6. Confirm /dashboard shows Start Website prominently.
7. Open /dashboard/welcome.
8. Confirm each checklist Open button routes to an existing tenant dashboard page.
9. Confirm no checklist item opens /dashboard/platform/billing, /dashboard/platform/security, /dashboard/platform/support or /dashboard/platform/tenants.
```

## L2 Part 1 Start Website expectations

The Start Website wizard is the first real website-building step for a tenant master admin.

Expected local behavior:

1. `/dashboard/website/setup` must require an institution tenant context.
2. Opening the wizard must not seed or create tenant website records from a GET request.
3. The wizard should show current setup status: page count, active homepage sections and root menu count.
4. The master admin selects a wizard preset, design preset, public website features and homepage sections.
5. Preview must be generated before Apply. Preview is read-only.
6. Apply saves institution identity, selected design preset, languages, website config and starter content.
7. Pages remain draft unless “Publish pages immediately” is explicitly checked.
8. After apply, the master admin should open the public preview at `/{tenantSlug}` and continue to branding/pages.

Manual browser check:

```text
1. Login as a tenant master admin.
2. Open /dashboard/website/setup.
3. Confirm setup status loads without errors.
4. Enter website title, tagline, official email/phone and languages.
5. Select a preset and design preset.
6. Keep pages as draft for the first local smoke.
7. Click Preview and confirm record counts appear.
8. Click Apply.
9. Open the Public preview button and confirm /{tenantSlug} renders.
10. Open /dashboard/website/branding and /dashboard/website/pages from the success panel.
```

## L2 Part 2 navigation guidance

The public website should not expose every generated academic page as a top-level menu item. Use the website navigation screen to keep six to nine high-value primary items, then use grouped child links, footer columns and homepage quick links for detailed pages.

Recommended public header roots:

- Home
- About
- Academics
- Admissions
- UGC Disclosures
- Notices
- Documents
- Gallery or Contact

Generated academic-feature pages are now placed under parent menu categories where possible. Existing older tenants with too many root links are still rendered safely by the public header through a compact `More` menu.

## L3 Part 1 page-builder expectations

The page builder is the standard way for a master admin to create public institutional pages.

Expected behavior:

1. The editor should favor normal form fields over JSON editing.
2. The slug should be generated from the title for new pages but remain editable.
3. Duplicate slugs in the same institution should be rejected clearly.
4. Pages should remain draft until the master admin intentionally publishes them.
5. The publish button should run readiness checks before changing public status.
6. The public page index `/{tenantSlug}/pages` should list published pages only.
7. Public page detail routes should use the same public header/navigation as the homepage.
8. Draft pages must not be available on public routes.

Manual review should focus on whether a non-technical HEI staff member can create an About, Department, Programme, Contact, or Admissions Information page without editing JSON.

## L3 Part 2 — Publishing notices, documents and gallery

Use the Media hub as the content-control centre for public files:

- `/dashboard/media` gives quick access to Documents, Gallery and Notice Attachments.
- `/dashboard/documents` is for reusable public/private files such as brochures, syllabus, circular PDFs, statutory documents and forms.
- `/dashboard/public-content` is for public notices and contact entries. A notice can now select an existing media-library document as its attachment. When that notice is published, the attachment is made public so visitors can open it.
- `/dashboard/gallery` is for image albums. Publishing an album makes attached images public when required.

Public visitors should use:

- `/{tenantSlug}/notices` for current published notices.
- `/{tenantSlug}/documents` for public downloads.
- `/{tenantSlug}/gallery` for published image albums.

Keep full ERP modules disabled or labelled as future modules. Admission-related content must remain simple public information: dates, notices, brochures, links and contact information.

## L4 Part 1 admissions information workflow

Use `/dashboard/admissions` for the current local scope. The page creates or updates the public `admissions` page and keeps the workflow limited to website content.

Recommended order:

1. Upload brochure/prospectus and fee-structure documents in `/dashboard/documents` and make them public.
2. Open `/dashboard/admissions`.
3. Enter the admission session, admission notice/overview and optional external admission portal link.
4. Add important dates using one line per date.
5. Select public brochure and fee documents.
6. Add admission notices/help links, such as `/{tenantSlug}/notices?type=admission`.
7. Add admission office contact details.
8. Save draft, then publish when the public information is ready.
9. Check `/{tenantSlug}/admissions` or `/{tenantSlug}/pages/admissions`.

Do not create applicant accounts, admission forms, verification workflow, merit lists, payment orders or admission ERP steps in this phase.

## L4 Part 2 — Contact and mandatory disclosure flow

The master admin should maintain two public information surfaces before final review:

1. Official institution contact details: maintained through branding/identity and tenant setup fields, then visible on `/{tenantSlug}/contact`.
2. Public contact directory: maintained through `/dashboard/public-content` under the Contact tab, then visible on `/{tenantSlug}/contact`.
3. UGC public self-disclosure: maintained through `/dashboard/disclosures`, then visible on `/{tenantSlug}/disclosures` and individual disclosure permalink pages.

Disclosures remain workflow-controlled. Draft, submitted, and approved-but-unpublished disclosure records must not appear publicly. Only published items and items explicitly marked Not Applicable are public.

## L5 Part 1 final local public-site smoke

Before deployment or provider work resumes, the master-admin journey should pass one complete local smoke test.

For the seeded demo tenant, the public website should expose homepage, page index, About page, admissions information, notices, documents, gallery, contact, disclosures, search, `robots.txt` and `sitemap.xml` without 400/401/403/404/500 responses.

For a newly onboarded institution, the intended journey is:

1. platform superuser creates the institution and first master-admin account;
2. master admin signs in and lands on the website-builder dashboard;
3. master admin completes Start Website Preview and Apply;
4. master admin publishes one regular page, one notice, one document, one gallery item, admissions information, contact information and disclosure content as applicable;
5. public visitors can open the public website routes for that institution slug.

Admissions must remain informational. The public admissions route may show admission session, external link, dates, notices, brochure/document links, fee/prospectus references and contact details. It must not expose applicant accounts, application forms, merit list, verification, payment, counselling or admission ERP workflow.

Public navigation expectations:

- Header Contact should route to `/{tenantSlug}/contact`.
- Admissions should route to `/{tenantSlug}/admissions` or to the published admissions information page.
- Public search should use the same compact public header.
- Detailed academic pages should remain accessible without crowding the top header.

## L5 Part 2 — Local closeout notes

The public website builder now normalizes essential public navigation links at render time. If old local data contains a stale Contact or Admissions URL, the public header should still route visitors to the current tenant's `/{tenantSlug}/contact` and `/{tenantSlug}/admissions` pages.

For local review, the master admin should avoid adding ERP-style Admissions links. Use `/dashboard/admissions` only for public information: admission session, external admission link, important dates, notices, brochure/document links and contact details.

