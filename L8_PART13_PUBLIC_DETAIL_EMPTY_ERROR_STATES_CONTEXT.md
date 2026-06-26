# L8 Part 13 — Public Detail Pages and Empty/Error States Polish

Date: 2026-06-20  
Source base: `saas_website_source_20260620_l8_part12_public_listing_pages_visual_consistency.zip`  
Output source: `saas_website_source_20260620_l8_part13_public_detail_empty_error_states.zip`

## Scope

This phase continues the SaaS Website Builder project for Indian HEIs. It remains local-first and website-builder-only.

The work is limited to public-facing detail pages and public empty/error states:

- public structured page detail route: `/{tenantSlug}/pages/{slug}`;
- public UGC disclosure detail route: `/{tenantSlug}/disclosures/{code}`;
- public pages index empty state;
- reusable public empty-state and metadata helpers;
- global not-found page.

No ERP functionality, admissions workflow, applicant workflow, payment workflow, student ERP, faculty ERP, LMS, hostel/library transactions, placement, grievance workflow, or inventory workflow was added.

## Files changed

- `apps/web/src/components/public-site/PublicAccessibility.tsx`
- `apps/web/src/components/public-site/PublicPageShell.tsx`
- `apps/web/src/app/[tenantSlug]/disclosures/[code]/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx`
- `apps/web/src/app/[tenantSlug]/pages/page.tsx`
- `apps/web/src/app/[tenantSlug]/admissions/page.tsx`
- `apps/web/src/app/not-found.tsx`
- `L8_PART13_PUBLIC_DETAIL_EMPTY_ERROR_STATES_CONTEXT.md`

## What changed

### Public detail pages

The structured public page detail screen was reworked to use the shared public inner hero pattern introduced in the previous phase. It now has:

- consistent gradient hero treatment;
- page type/status/field count summary;
- institution/section/language metadata card;
- cleaner action sidebar;
- polished fallback when a page is published but detailed content is absent.

The UGC disclosure detail screen was reworked to match the same public visual language. It now has:

- shared themed hero;
- disclosure code/section/status stats;
- institution and review metadata card;
- cleaner review-status notice;
- consistent action buttons for section/contact/search.

### Empty states

The shared `PublicEmptyState` component was polished for a more professional public-site presentation and now supports left/center alignment.

The structured page renderer's local empty state was also polished so section-level empty cards are visually consistent.

Public detail renderer text was cleaned so public visitors do not see admin-facing wording such as “from the dashboard” or “from the page editor.” Empty-state text now reads as public-facing availability/status copy.

`RecordGrid` now shows a clean empty state instead of leaving blank “Additional details” sections when no public data is available.

### Error/not-found state

A global `apps/web/src/app/not-found.tsx` page was added with a clean public message and links to the main site and admin login.

## Validation performed in sandbox

Executed from `apps/web`:

```bash
node scripts/audit-working-page-copy.mjs
```

Result:

```text
Working-page copy audit passed.
```

A full local `npm run typecheck` was not completed in the sandbox because the extracted ZIP does not include `node_modules`, so Next/React/Node type packages are absent. Run the Docker typecheck locally after extracting the full source ZIP.

## Local test commands

From Windows PowerShell:

```powershell
cd D:\SaaS_Website
```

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

```powershell
docker compose run --rm web npm run e2e:sample-sites
```

## Suggested next phase

L8 Part 14 — Public Mobile/Responsive and Accessibility Polish.

Recommended scope:

- public site mobile spacing and tap-target pass;
- public header mobile navigation review;
- detail/list page keyboard focus pass;
- empty/not-found state mobile review;
- no backend or ERP expansion.
