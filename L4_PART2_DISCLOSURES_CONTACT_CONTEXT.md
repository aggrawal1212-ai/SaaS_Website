# L4 Part 2 — Disclosures and Contact Information Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l4_part1_admissions_information.zip`

## Scope completed

This patch focused on public HEI contact information and mandatory disclosure rendering.

Implemented:

1. Added public `/[tenantSlug]/contact` page.
2. Public contact page renders:
   - official institution email,
   - phone,
   - address/city/state/country,
   - public contact directory entries,
   - search and office filter.
3. Public contact API now includes `country` and `address_display` in the public contact payload.
4. Public header contact links now route to `/[tenantSlug]/contact` instead of anchoring only to the homepage contact section.
5. Public disclosures list now uses the compact public header.
6. Public disclosures list now supports visitor-side filtering by query, section and review freshness.
7. Public disclosure detail pages now use the compact public header.
8. Disclosure detail pages now show a clear due-soon/overdue review note without hiding published content.
9. Added backend regression tests for:
   - public contact payload and ordered directory,
   - public disclosure due-soon/overdue summary behavior.
10. Updated local testing, master-admin flow and final audit docs.

## Explicitly not implemented

- No grievance workflow.
- No admission helpdesk workflow.
- No ticketing system.
- No student/faculty ERP.
- No full compliance automation beyond existing disclosure workflow.
- No deployment/provider changes.

## Next phase

L5 Part 1 — Public website final local smoke.

Suggested focus:

1. Fresh local setup.
2. Platform superuser creates institution.
3. Master admin builds website.
4. Publish/preview public routes.
5. Verify `/tenantSlug`, `/pages`, `/notices`, `/documents`, `/gallery`, `/admissions`, `/contact`, `/disclosures`, `/search`, `/sitemap.xml`, and `/robots.txt`.
