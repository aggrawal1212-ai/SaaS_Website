# L8 Part 14 — Public Mobile/Responsive and Accessibility Polish

Date: 2026-06-20

## Source base

Started from:

`saas_website_source_20260620_l8_part13_public_detail_empty_error_states.zip`

This phase continued the public-facing SaaS Website Builder polish after L8 Part 13. Scope stayed strictly on public website presentation, responsive behavior and accessibility. No backend APIs, database models, hierarchy rules, tenant logic, feature scoping, access-code policy, sample-site generation, or sub-admin restrictions were changed.

## Objective

Improve the public HEI website experience on mobile and keyboard/screen-reader paths, especially for the public header, inner-page hero, public listing/detail pages, empty states, document/disclosure cards, long links, and search/filter controls.

## Changed areas

### Public shared components

- `apps/web/src/components/public-site/PublicSiteHeader.tsx`
  - Improved mobile menu summary affordance with a visible menu icon and accessible label.
  - Increased primary navigation, utility links, Search and Admin Login tap targets.
  - Improved focus-visible ring behavior for header links and navigation groups.
  - Reduced logo size slightly on small screens and kept larger size for `sm` and above.
  - Made header action buttons full-width on narrow screens and compact on larger screens.

- `apps/web/src/components/public-site/PublicPageShell.tsx`
  - Improved responsive hero padding and hero grid minimum width behavior.
  - Improved hero heading scaling across small, medium and large screens.
  - Added minimum tap height and focus rings to shared input/button classes.
  - Improved result heading layout on small screens.
  - Added safer minimum-width behavior to metadata grid.

- `apps/web/src/components/public-site/PublicAccessibility.tsx`
  - Kept skip link above sticky header layers with stronger z-index.
  - Added polite live-region behavior to public empty states.
  - Improved empty-state padding on small screens.
  - Improved back-link tap target.

- `apps/web/src/components/public-site/PublicDisclosureItemCard.tsx`
  - Improved disclosure card padding on small screens.
  - Added better scroll offset for anchor/permalink navigation under sticky headers.
  - Added long-text wrapping for structured values, public permalinks and external/document links.
  - Improved focus-visible behavior for disclosure links.

### Public pages

Updated public pages for better small-screen spacing, long-text handling, larger tap targets and safer stacked layouts:

- `apps/web/src/app/[tenantSlug]/page.tsx`
- `apps/web/src/app/[tenantSlug]/admissions/page.tsx`
- `apps/web/src/app/[tenantSlug]/contact/page.tsx`
- `apps/web/src/app/[tenantSlug]/disclosures/page.tsx`
- `apps/web/src/app/[tenantSlug]/disclosures/[code]/page.tsx`
- `apps/web/src/app/[tenantSlug]/documents/page.tsx`
- `apps/web/src/app/[tenantSlug]/gallery/page.tsx`
- `apps/web/src/app/[tenantSlug]/notices/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx`
- `apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx`
- `apps/web/src/app/[tenantSlug]/search/page.tsx`
- `apps/web/src/app/not-found.tsx`

Key UI changes:

- Public sections now use safer `px-4 sm:px-6` spacing.
- Document search form no longer risks horizontal squeeze on small screens.
- Category sidebars remain normal stacked blocks on mobile and sticky only on large screens where useful.
- Search filter and pagination controls have larger tap targets.
- Long document names, disclosure URLs, contact emails and public permalinks wrap instead of overflowing.
- Homepage hero and quick actions have better small-screen layout and tap target sizing.

### Global CSS

- `apps/web/src/app/globals.css`
  - Added reduced-motion support via `prefers-reduced-motion`.
  - Added `.overflow-wrap-anywhere` utility for long public strings.
  - Added `.public-scroll-x` utility for constrained custom public HTML.
  - Preserved text-size adjustment behavior on small screens.

### Browser smoke/accessibility tests

- `apps/web/e2e/helpers/accessibility-smoke.ts`
  - Added a conditional check that pages exposing a skip link also expose a visible `#main-content` target.

- `apps/web/e2e/public-site.smoke.spec.ts`
  - Added a mobile public-header smoke check.
  - Added a keyboard reachability check for the skip link.

## Validation performed in sandbox

Executed from `apps/web`:

```bash
node scripts/audit-working-page-copy.mjs
```

Result:

```text
Working-page copy audit passed.
```

Also parsed all TypeScript/TSX files under `src` and `e2e` using the TypeScript compiler API:

```text
Parsed 165 TS/TSX files successfully.
```

Attempted:

```bash
npm run typecheck
```

It could not complete in this sandbox because the extracted ZIP does not include `node_modules`, so dependencies such as `next`, `react`, `react/jsx-runtime`, and `@types/node` are unavailable. This is the same local-sandbox limitation as previous phases. Run Docker-based typecheck locally.

## Local PowerShell/Docker validation commands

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
docker compose run --rm web npm run e2e:public-site
docker compose run --rm web npm run e2e:sample-sites
```

## Next recommended phase

L8 Part 15 — Final Public Smoke Review and Handoff Packaging

Recommended scope:

- Re-run source-wide public page audit.
- Review ordinary public pages and ordinary dashboard pages for clean product copy.
- Ensure no diagnostic/progress/readiness/internal command panels leak into ordinary pages.
- Package a stable review ZIP and updated handoff/context for the next chat or local review.
