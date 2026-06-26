# L8 Part 9 — Second Working-Page Cleanup Audit

Date: 2026-06-20
Project: SaaS Website Builder for Indian HEIs
Source baseline: `saas_website_source_20260619_new_chat_handoff_after_l8p8.zip`

## Scope completed

This part continued immediately after L8 Part 8 and focused only on a second source-wide cleanup audit for visible copy on login/dashboard/ordinary working pages.

Normal working pages should now avoid development/progress/diagnostic language such as checklist, readiness, handoff, score, blocker, local testing, Docker, Django, command, sample marker and generated-record wording. Diagnostic/reporting content remains appropriate only on internal pages such as pilot readiness, pilot walkthrough, feedback, launch/review, platform operations pages, or docs.

## Main changes

1. Added a frontend copy audit command:
   - `apps/web/scripts/audit-working-page-copy.mjs`
   - package script: `npm run audit:working-copy`

2. Cleaned platform institution setup page:
   - Removed visible handoff/status-step cards from ordinary institution cards.
   - Renamed handoff-facing UI wording to access/institution language.
   - Removed onboarding score/launch-blocker/billing summary from institution cards.
   - Kept core actions: preview, login, edit access, apply sample, access sheet, starter files, mark ready, activate, reopen.

3. Cleaned institution welcome page:
   - Removed progress metrics and first-login checklist/status rows.
   - Replaced them with action-first website action cards.
   - Removed visible handoff wording from success messages.

4. Cleaned documents page:
   - Removed provider setup checklist, P7 closeout, production media audit, governance SLA, lifecycle/billing diagnostics from the ordinary documents page.
   - Removed visible worker command text.
   - Reworded local/cloud implementation copy into clean product-facing storage/upload copy.

5. Cleaned admissions information page:
   - Removed the publish-readiness panel from the ordinary admissions-information editor.
   - Kept the page limited to public admissions information only.

6. Cleaned disclosure/compliance copy:
   - Renamed visible “checklist” language to disclosure register/items where it is normal product copy.
   - Removed “local API” wording from disclosure working pages.

7. Cleaned minor leftover working-page terms:
   - Gallery local-testing text was reworded.
   - Workflow queue checklist link/copy was reworded to disclosure/task-list wording.
   - Payment route now shows a future-module notice instead of a payment-readiness workflow.
   - Start Website generated-record wording was reworded to starter-content wording.

## Changed files

- `apps/web/package.json`
- `apps/web/scripts/audit-working-page-copy.mjs`
- `apps/web/src/app/dashboard/admissions/admissions-information-client.tsx`
- `apps/web/src/app/dashboard/compliance/compliance-review-client.tsx`
- `apps/web/src/app/dashboard/disclosures/disclosures-client.tsx`
- `apps/web/src/app/dashboard/disclosures/[itemId]/disclosure-detail-client.tsx`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
- `apps/web/src/app/dashboard/gallery/gallery-management-client.tsx`
- `apps/web/src/app/dashboard/payments/page.tsx`
- `apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`
- `apps/web/src/app/dashboard/website/setup/setup-wizard-client.tsx`
- `apps/web/src/app/dashboard/welcome/welcome-client.tsx`
- `apps/web/src/app/dashboard/workflow/workflow-queue-client.tsx`
- `L8_PART9_SECOND_WORKING_PAGE_CLEANUP_AUDIT_CONTEXT.md`

## Validation performed in sandbox

Passed:

```bash
cd apps/web
node scripts/audit-working-page-copy.mjs
```

Result:

```text
Working-page copy audit passed.
```

Attempted:

```bash
cd apps/web
npm run typecheck
```

The sandbox attempt could not complete because `node_modules` is not present in the extracted ZIP environment, so Next/React/Node type declarations are unavailable. The errors were dependency-resolution errors such as missing `next`, `react/jsx-runtime`, and `@types/node`, not a project-specific runtime check. Run the Docker command below in the normal local project folder where dependencies are installed through the container build.

## Exact local test commands

From Windows PowerShell:

```powershell
cd D:\SaaS_Website
```

After extracting this updated source ZIP:

```powershell
docker compose up -d --build db redis
```

```powershell
docker compose run --rm api python manage.py migrate
```

```powershell
docker compose run --rm api python manage.py seed_platform
```

```powershell
docker compose run --rm api python manage.py verify_local_setup
```

```powershell
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

```powershell
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

```powershell
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
```

```powershell
docker compose up -d --build api web
```

```powershell
docker compose run --rm web npm run typecheck
```

```powershell
docker compose run --rm web npm run audit:working-copy
```

Recommended browser checks:

```text
http://localhost:3000/auth/login
http://localhost:3000/dashboard
http://localhost:3000/dashboard/platform/tenants
http://localhost:3000/dashboard/welcome
http://localhost:3000/dashboard/website
http://localhost:3000/dashboard/website/setup
http://localhost:3000/dashboard/admissions
http://localhost:3000/dashboard/documents
http://localhost:3000/dashboard/disclosures
http://localhost:3000/dashboard/users/sub-admins
```

Optional E2E checks after the stack is running:

```powershell
docker compose run --rm web npm run e2e:dashboard
```

```powershell
docker compose run --rm web npm run e2e:sample-sites
```

## Next recommended phase

Proceed to L8 Part 10 — professional UI finish pass:

- Improve visual hierarchy, spacing, headers and action grouping.
- Keep dashboards and editors action-first.
- Avoid internal/progress/diagnostic content on ordinary working pages.
- Keep admissions informational only.
- Do not start production/deployment/provider work unless explicitly requested.
