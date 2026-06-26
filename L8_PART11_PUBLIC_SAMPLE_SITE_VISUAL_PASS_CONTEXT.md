# L8 Part 11 — Public Sample Site Header and Homepage Visual Pass

Date: 2026-06-20
Project: SaaS Website Builder for Indian HEIs
Source baseline: `saas_website_source_20260620_l8_part10_professional_ui_finish.zip`

## Scope

This phase focused only on the public-facing sample/institution website presentation, especially the header and homepage. It did not change backend models, API contracts, institution hierarchy, feature access, access-code policy, tenant scoping, sample blueprint generation, or sub-admin authorization rules.

## Files changed

1. `apps/web/src/components/public-site/PublicSiteHeader.tsx`
2. `apps/web/src/app/[tenantSlug]/page.tsx`

## Public header changes

- Reworked the public header into a stronger institutional header using the tenant theme gradient.
- Improved the utility strip with clearer links to Notices, UGC disclosures, and Contact.
- Made the logo/title area link back to the public home page.
- Increased logo/avatar visual weight.
- Improved Search and Admin login button hierarchy.
- Improved primary navigation styling.
- Highlighted the Home link as a clear primary item.
- Kept the grouped More menu and mobile menu behavior intact.
- Preserved fallback navigation logic for Home, Admissions, UGC disclosures, Notices, Documents, Gallery, Contact, and Search.

## Public homepage changes

- Added a top notice strip below the header. It shows the urgent notice when present, otherwise the latest notice.
- Rebuilt the homepage hero into a more polished two-column institutional layout.
- Added themed gradient hero treatment, decorative background shapes, stronger CTA buttons, and quick public action cards.
- Added homepage summary metrics for public notices, UGC disclosure items, and public pages.
- Improved hero image/logo fallback handling.
- Improved section shell styling with stronger section headers and cleaner cards.
- Kept all content data-driven from the existing public-home payload.

## Logic preserved

- Public routes remain unchanged.
- Tenant slug routing remains unchanged.
- Public site data fetching remains unchanged.
- Navigation normalization and essential fallback routes remain unchanged in behavior.
- Admin login still points to `/auth/login`.
- Search still appears only when public search is enabled.
- UGC disclosures, notices, admissions, documents, gallery and contact routes remain the same.
- No ERP/admission workflow expansion was added.

## Validation performed in sandbox

From `apps/web`:

```bash
node scripts/audit-working-page-copy.mjs
```

Result:

```text
Working-page copy audit passed.
```

Full TypeScript check was not run in the sandbox because the extracted package does not include `node_modules`. Run Docker-based validation locally.

## Local validation commands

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

## Manual browser review routes

After local startup, review:

```text
http://localhost:3000/sample-research-institute
http://localhost:3000/sample-central-university
http://localhost:3000/sample-state-university
http://localhost:3000/sample-affiliating-university
http://localhost:3000/sample-non-affiliating-university
http://localhost:3000/sample-deemed-university
http://localhost:3000/sample-government-college
http://localhost:3000/sample-autonomous-college
http://localhost:3000/sample-private-college
```

Check specifically:

- Header looks institutional and professional.
- Menu links are visible and usable on desktop.
- Mobile Menu opens and shows primary/grouped links.
- Hero section displays title, summary, metrics, image/logo fallback, and action cards.
- Notice strip appears when public notices exist.
- No ordinary public page shows developer progress, command, handoff, setup, or local-testing content.

## Recommended next phase

L8 Part 12 — Public Listing Pages Visual Consistency Pass

Suggested scope:

- Polish public notices, documents, gallery, disclosures, contact, admissions and search pages.
- Standardize public page headers, filter cards, result cards, empty states and responsive spacing.
- Preserve all existing data fetching, routes and access rules.
