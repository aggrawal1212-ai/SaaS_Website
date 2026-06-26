# P8 Part 1 Context: Domain Management and Launch Readiness

## Completed in this slice

This slice starts Phase P8: Launch, Domain, SEO, and Public Operations, focusing on the first missing production area: tenant domain management.

### Backend

- Extended `TenantDomain` with production launch fields:
  - verification method/status/token/attempts
  - last checked and verified timestamps
  - failure reason
  - expected CNAME target
  - SSL status and SSL failure tracking
  - redirect mode (`none`, `apex_to_www`, `www_to_apex`)
  - HTTPS enforcement flag
  - provider status JSON
- Added migration `apps/api/apps/tenants/migrations/0002_domain_launch_fields.py`.
- Added `apps/api/apps/tenants/domain_management.py` with:
  - domain normalization and validation
  - automatic tenant subdomain fallback creation
  - DNS TXT/CNAME instruction generation
  - custom-domain creation
  - domain verification using observed DNS values or optional `dnspython`
  - primary-domain promotion only after verification
- Replaced the previous read-only domain list endpoint with full tenant-scoped domain management:
  - `GET /api/v1/tenant-domains/`
  - `POST /api/v1/tenant-domains/`
  - `GET/PATCH/DELETE /api/v1/tenant-domains/<id>/`
  - `POST /api/v1/tenant-domains/<id>/verify/`
- Added audit events for domain request/update/delete/verification.
- Integrated domain checks into Launch Centre readiness:
  - primary verified domain
  - custom domain connected
  - SSL readiness
  - www/non-www redirect review
- Added P8 domain settings to `config/settings/base.py`:
  - `DOMAIN_CNAME_TARGET`
  - `DOMAIN_TXT_RECORD_PREFIX`
  - `DOMAIN_VERIFICATION_ALLOW_OBSERVED_VALUES`
  - `DOMAIN_SSL_PROVIDER`

### Frontend

- Expanded `apps/web/src/lib/site-settings.ts` with domain DTOs and API methods.
- Added domain management UI to `/dashboard/site-settings`:
  - displays automatic subdomain fallback
  - creates custom-domain requests
  - shows exact DNS records to add
  - verifies custom domains
  - makes verified domains primary
  - deletes custom domains
- Updated Launch Centre type definitions and UI to show:
  - primary domain
  - verified custom-domain count
  - link to domain/DNS management

### Tests added

Added `apps/api/tests/tenant_isolation/test_domain_management.py` covering:

- automatic verified subdomain fallback creation
- custom-domain request and DNS instructions
- RBAC denial for disclosure officer
- custom-domain verification with observed TXT value
- verified domain promotion to primary
- unverified domain primary promotion rejection
- tenant-scoped domain visibility

## Validation run

The following checks passed in the sandbox:

```bash
python manage.py check --settings=config.settings.test
python manage.py test tests.tenant_isolation.test_domain_management --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_launch_center_rolls_up_readiness_and_launch_actions tests.website_config.test_website_config_api.WebsiteConfigApiTests.test_launch_action_can_toggle_maintenance_and_indexing --settings=config.settings.test -v 2 --keepdb
cd apps/web && npx tsc --noEmit
```

Note: `npm run lint` could not be used because the existing project script calls `next lint`, which is not valid in the installed Next.js CLI version. TypeScript compilation was used instead.

## Suggested next slice: P8 Part 2

Continue with SEO/public operations hardening:

1. Strengthen custom-domain aware public URL generation across metadata, sitemap, robots, canonical URLs, Open Graph URLs, and Launch Centre.
2. Add custom-domain host resolution tests for verified custom domains.
3. Add a domain-aware public URL service so frontend/backend do not hard-code only `/{tenantSlug}`.
4. Add no-index pre-launch behavior to public metadata and robots output based on launch/maintenance state.
5. Add tests for sitemap and robots output under launched, no-index, and maintenance modes.
