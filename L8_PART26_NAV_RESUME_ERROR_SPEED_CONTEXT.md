# L8 Part 26 - Navigation, Resume Editing, Error Cleanup and Speed Pass

## User-reported corrections handled

1. Institution users need a direct Dashboard button so they do not have to click browser back repeatedly.
2. Website setup/sample-site editing should preserve work and allow the institution admin to continue later.
3. Dashboard pages were showing raw Django debug/error HTML in the browser.
4. Platform superuser must clearly see created institutions and be able to edit institution subtype, feature access and unique access key.
5. Portal loading should feel smoother and faster.

## Source changes

### Dashboard navigation
- Added `apps/web/src/app/dashboard/layout.tsx` with fixed quick links:
  - Dashboard
  - Continue website
- Added explicit Continue editing action to the institution dashboard header and workspace tile in `dashboard-client.tsx`.

### Resume editing
- Added browser-side autosave/restore for the guided website setup form in `website/setup/setup-wizard-client.tsx`.
- The setup wizard restores the saved draft on return and clears it after successful apply.
- Added visible Continue website and Dashboard links in the setup wizard header.

### Raw error cleanup
- Hardened `apps/web/src/lib/api-client.ts` so HTML/Django debug responses are not displayed raw inside React pages.
- Added legacy dashboard path redirects in `apps/web/src/middleware.ts`, including `/dashboard/master_data` -> `/dashboard/master-data`.

### Platform institution management visibility
- Improved copy in `platform-tenant-onboarding-client.tsx` to make the created-institutions edit surface more obvious.
- Renamed the action button to “Edit type / key”.

### Loading/speed
- Disabled React dev StrictMode double-invocation in `apps/web/next.config.ts` for smoother local pilot operation and fewer duplicate client API calls.
- Added short-lived `auth/me` client cache in `apps/web/src/lib/auth.ts` to avoid repeated current-user calls during quick dashboard navigation.

## Validation run in sandbox

- `node scripts/audit-working-page-copy.mjs` passed.
- `node scripts/audit-dashboard-route-guards.mjs` passed.
- `node scripts/audit-dashboard-access-metadata.mjs` passed.
- `node scripts/audit-editor-completion.mjs` passed.
- `node scripts/audit-content-manager-completion.mjs` passed.
- `node scripts/audit-content-manager-e2e.mjs` passed.
- `node scripts/audit-local-acceptance-readiness.mjs` passed.
- `node scripts/audit-playwright-docker.mjs` passed.

Full Docker typecheck and Playwright E2E must be run locally.

## Next local commands

```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run audit:editor-completion
docker compose run --rm web npm run audit:content-manager-completion
docker compose run --rm web npm run audit:playwright-docker
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```
