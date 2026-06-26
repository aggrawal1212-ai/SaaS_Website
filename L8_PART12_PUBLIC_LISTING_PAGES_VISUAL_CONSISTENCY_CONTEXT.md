# L8 Part 12 — Public Listing Pages Visual Consistency Pass

Date: 2026-06-20

## Source base

Started from:

`saas_website_source_20260620_l8_part11_public_sample_site_visual_pass.zip`

This phase continues the SaaS Website Builder project for Indian HEIs. Scope remained local-first and website-builder-only. No ERP/admission workflow expansion was added.

## Objective

Improve visual consistency across public-facing listing and directory pages after the L8 Part 11 public homepage/header polish.

Targeted ordinary public pages:

- `/:tenantSlug/notices`
- `/:tenantSlug/documents`
- `/:tenantSlug/gallery`
- `/:tenantSlug/disclosures`
- `/:tenantSlug/contact`
- `/:tenantSlug/admissions`
- `/:tenantSlug/search`
- `/:tenantSlug/pages`

## Changes made

### 1. Added shared public page shell helpers

Added:

- `apps/web/src/components/public-site/PublicPageShell.tsx`

New reusable helpers:

- `PublicInnerHero` — themed inner-page hero with back link, title, description, optional search/action card, and optional metric cards.
- `PublicResultHeading` — consistent result-section heading and count/action row.
- `PublicSectionCard` — shared card shell for future public-page work.
- `publicInputClass`, `publicPrimaryButtonClass`, `publicSecondaryButtonClass` — shared public-page form/button styles.

### 2. Public notices visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/notices/page.tsx`

Changes:

- Replaced plain white header with themed `PublicInnerHero`.
- Kept notice search and notice-type filter in a clean hero-side form card.
- Added hero metrics for notice count, urgent count and category count.
- Replaced local result heading block with shared `PublicResultHeading`.

### 3. Public documents visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/documents/page.tsx`

Changes:

- Replaced plain white header with themed `PublicInnerHero`.
- Kept document search in a consistent hero-side form card.
- Added hero metrics for document and category counts.
- Replaced local result heading block with shared `PublicResultHeading`.

### 4. Public gallery visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/gallery/page.tsx`

Changes:

- Replaced plain white gallery header with themed `PublicInnerHero`.
- Added consistent album/image metrics.
- Preserved album cards and image rendering logic.

### 5. UGC disclosures visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/disclosures/page.tsx`

Changes:

- Replaced plain white header/metric grid with themed `PublicInnerHero`.
- Moved disclosure search, section filter and review-status filter into a consistent hero-side card.
- Kept public summary metrics in the hero.
- Replaced local result heading block with shared `PublicResultHeading`.
- Removed now-unused local `Metric` helper.

### 6. Contact page visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/contact/page.tsx`

Changes:

- Replaced plain white contact header with themed `PublicInnerHero`.
- Kept directory search and office filter in a consistent hero-side card.
- Added directory/office metrics.
- Replaced local result heading block with shared `PublicResultHeading`.

### 7. Admissions public-information visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/admissions/page.tsx`

Changes:

- Replaced plain white admissions header with themed `PublicInnerHero`.
- Added a compact public-action card for admission notices, brochures/documents and contact office.
- Preserved the explicit boundary that admissions is public-information-only and does not create applicant workflows.

### 8. Public search visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/search/page.tsx`

Changes:

- Replaced plain white search header with themed `PublicInnerHero`.
- Kept search form in a consistent hero-side card.
- Preserved source-type filtering and pagination.

### 9. Public pages index visual pass

Updated:

- `apps/web/src/app/[tenantSlug]/pages/page.tsx`

Changes:

- Replaced older gradient page header with shared `PublicInnerHero`.
- Added published-page count metric.
- Preserved page cards and empty-state fallback.

## Logic preserved

No changes were made to:

- Backend APIs.
- Tenant resolution.
- Public route generation.
- Public site data fetching.
- Institution hierarchy/type logic.
- Feature scoping.
- Access-code policy.
- Sub-admin runtime object scope.
- Sample blueprint generation.
- Admissions workflow scope.

This phase is presentation-only.

## Validation performed in sandbox

From `apps/web`:

```bash
node --check scripts/audit-working-page-copy.mjs
node scripts/audit-working-page-copy.mjs
```

Result:

```text
Working-page copy audit passed.
```

Also attempted:

```bash
npm run typecheck
```

It could not complete in the sandbox because the extracted ZIP does not include `node_modules`, so Next/React/Node type packages are unavailable. This is expected for the sandbox package. Run the Docker-based typecheck locally after extracting the source.

## Changed files

- `apps/web/src/components/public-site/PublicPageShell.tsx`
- `apps/web/src/app/[tenantSlug]/notices/page.tsx`
- `apps/web/src/app/[tenantSlug]/documents/page.tsx`
- `apps/web/src/app/[tenantSlug]/gallery/page.tsx`
- `apps/web/src/app/[tenantSlug]/disclosures/page.tsx`
- `apps/web/src/app/[tenantSlug]/contact/page.tsx`
- `apps/web/src/app/[tenantSlug]/admissions/page.tsx`
- `apps/web/src/app/[tenantSlug]/search/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/page.tsx`

## Recommended local test commands

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run e2e:sample-sites
```

## Suggested next phase

L8 Part 13 — Public Detail Pages and Empty/Error States Polish

Recommended scope:

- Public structured page detail header/sidebar consistency.
- Disclosure detail page consistency.
- Public gallery unavailable/error state polish.
- Empty-state link/action consistency across public pages.
- Keep changes presentation-only.
