# Phase P1 UX Simplification and Terminology Lock Report

## Scope completed in this patch

This patch implements the first production UX simplification work package for the SaaS Website Builder. The work is frontend-only and local-first. It does not add a migration, change authentication, or alter tenant isolation logic.

## Dashboard information architecture

The main dashboard has been reorganized around the production IA names:

1. Start Website
2. Branding
3. Homepage
4. Pages
5. Departments and People
6. Notices and Events
7. Media Library
8. Menus and Footer
9. Compliance and Disclosures
10. Sub-admins
11. Launch Centre
12. Activity Log

Advanced screens remain available, but they are separated under an explicit advanced section. This avoids mixing routine academic website tasks with developer or local-testing controls.

## Broken route fixed

The existing dashboard and branding screen linked to `/dashboard/website/media`, but that route did not exist. This patch adds a new user-facing Media Library landing page at:

`/dashboard/media`

The page links to the existing document manager and gallery manager, so no backend API change is required.

## Terminology lock applied in user-facing screens

The following production terminology has been introduced in the dashboard and major website-builder flows:

| Old / technical label | User-facing label |
|---|---|
| Tenant | Institution |
| Schema | Sheet Format |
| Payload | Content |
| JSON | Advanced Developer Format |
| Object Permission | Assigned Access |
| Publish Check | Readiness Check |
| File Asset | Media/File |
| Module | Website Area, where visible in the main dashboard |

Internal TypeScript names and backend API field names are intentionally unchanged in this patch to avoid unnecessary churn.

## Help and empty states

The main dashboard now includes:

- A “What this dashboard does” panel.
- A first-time setup checklist.
- Area cards with next-step guidance.
- Guided empty states for disclosures, website areas, public pages and departments.
- Advanced-screen separation for technical/local-testing routes.

## Validation performed

From `apps/web`:

```bash
npm ci --no-audit --no-fund
npx tsc --noEmit
```

Result: TypeScript validation passed.

`npm run build` started successfully but exceeded the execution timeout while creating the optimized production build. No source-level TypeScript error was reported before timeout.

## Files changed or added

- `apps/web/src/app/dashboard/dashboard-client.tsx`
- `apps/web/src/app/dashboard/media/page.tsx`
- `apps/web/src/lib/product-ux.ts`
- `apps/web/src/components/MediaAssetPicker.tsx`
- `apps/web/src/app/dashboard/public-content/public-content-client.tsx`
- `apps/web/src/app/dashboard/master-data/master-data-client.tsx`
- `apps/web/src/app/dashboard/documents/document-management-client.tsx`
- `apps/web/src/app/dashboard/site-settings/site-settings-client.tsx`
- `apps/web/src/app/dashboard/website/website-builder-client.tsx`
- `apps/web/src/app/dashboard/website/branding/branding-designer-client.tsx`
- `apps/web/src/app/dashboard/website/pages/structured-pages-client.tsx`
- `apps/web/src/app/dashboard/website/homepage/sections/homepage-section-editor-client.tsx`
- `apps/web/src/app/dashboard/website/review/website-review-client.tsx`
- `apps/web/src/app/dashboard/website/blocks/reusable-blocks-client.tsx`
- `apps/web/src/app/dashboard/users/user-role-management-client.tsx`
- `apps/web/src/app/dashboard/users/sub-admins/sub-admin-access-client.tsx`
- `apps/web/src/app/dashboard/audit/audit-activity-client.tsx`
- `apps/web/src/app/dashboard/disclosures/disclosures-client.tsx`
- `apps/web/src/app/dashboard/disclosures/[itemId]/disclosure-detail-client.tsx`
- `apps/web/src/app/dashboard/compliance/compliance-review-client.tsx`
- `apps/web/src/app/dashboard/gallery/gallery-management-client.tsx`
- `apps/web/src/app/auth/login/page.tsx`
- `docs/production_p1_ux/P1_UX_TERMINOLOGY_LOCK_REPORT.md`
- `docs/production_p1_ux/NEXT_PART_CONTEXT.md`
- `infra/scripts/production_p1_ux_check.sh`
- `Makefile`
