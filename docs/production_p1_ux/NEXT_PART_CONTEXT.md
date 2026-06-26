# Next Part Context After Phase P1 UX Simplification

## Current state

Phase P0 produced baseline audit/inventory artifacts. Phase P1 now introduces the production dashboard information architecture and user-facing terminology lock.

The product remains local-first. No database migration was created in P1. No backend API contract was changed.

## P1 changes to remember

1. Dashboard is now organized around the production IA:
   - Start Website
   - Branding
   - Homepage
   - Pages
   - Departments and People
   - Notices and Events
   - Media Library
   - Menus and Footer
   - Compliance and Disclosures
   - Sub-admins
   - Launch Centre
   - Activity Log

2. New route:
   - `/dashboard/media`

3. Shared UX constants:
   - `apps/web/src/lib/product-ux.ts`

4. Technical terminology is reduced in routine screens, while internal code names remain unchanged.

5. `npx tsc --noEmit` passed after `npm ci --no-audit --no-fund`.

## Known limitations after P1

1. Some advanced/local-testing screens still expose technical concepts because they are not yet production-facing flows.
2. `npm run build` started but exceeded the execution timeout during optimized production build generation.
3. Product UX simplification is not a replacement for real RBAC/object-permission hardening. That belongs to P2/P3.
4. The Media Library landing page is a frontend IA fix. It does not yet implement cloud storage, malware scanning, document lifecycle, or private signed URLs.

## Recommended next part

Proceed to Phase P2: Production Multi-Tenancy Hardening.

Suggested first P2 work package:

1. Identify all tenant-owned ViewSets and querysets.
2. Add a reusable tenant-scoped queryset/permission helper if missing.
3. Add cross-tenant negative tests for the highest-risk APIs first:
   - public pages
   - notices
   - documents/media
   - disclosures
   - departments/people
   - audit logs
4. Do not modify production deployment settings yet.
5. Keep changes small and testable.

## Validation command for current P1 frontend state

```bash
make production-p1-ux-check
```
