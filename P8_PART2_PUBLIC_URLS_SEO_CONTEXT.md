# P8 Part 2 Context: Domain-aware Public URLs, SEO, and Host Rewrites

## Completed in this slice

This slice continues Phase P8 after domain management. It hardens public URL generation so custom domains are reflected consistently in SEO files, metadata, public links, and launch-centre status.

### Backend

Added `apps/api/apps/public_site/public_urls.py` with a domain-aware public URL service:

- normalises forwarded/current public hosts safely
- resolves verified custom domains and platform subdomains
- chooses the tenant primary verified domain as canonical when available
- keeps local development on `FRONTEND_BASE_URL/{tenantSlug}`
- generates canonical homepage, robots.txt, sitemap.xml, and route URLs
- exposes a reusable `tenant_public_url(...)` helper for public payload links

Updated public SEO generation:

- `robots.txt` now points to the tenant's canonical sitemap URL
- `sitemap.xml` now emits canonical custom-domain URLs when a verified custom domain is primary
- SEO status now includes domain-aware route examples and public URL metadata
- maintenance mode still returns `noindex, nofollow` and blocks sitemap generation

Added public host resolution:

- `GET /api/v1/public/resolve-host/?host=<hostname>`
- resolves only active tenants and verified domains
- returns tenant slug and route strategy for frontend middleware rewrites
- does not resolve pending/unverified domains

Updated public payload URL generation:

- public structured page detail payloads now use domain-aware `page.public_url`
- disclosure public URLs now use domain-aware canonical URLs
- search index public URLs now use domain-aware URLs
- compliance matrix public links now use the same helper
- Launch Centre now reports canonical public URL, route strategy, robots URL, and sitemap URL based on the primary verified domain

### Frontend

Added `apps/web/src/middleware.ts`:

- rewrites verified custom-domain requests from `/path` to `/{tenantSlug}/path`
- supports root custom domains, `/robots.txt`, and `/sitemap.xml`
- derives platform subdomain tenant slugs without a backend call
- resolves custom domains through `/api/v1/public/resolve-host/`
- avoids rewriting dashboard/auth/static/internal paths

Updated public metadata:

- home metadata uses backend-provided canonical base URL
- listing pages fetch site config and use canonical custom-domain URLs
- structured pages use domain-aware `page.public_url`
- disclosure detail metadata uses domain-aware disclosure permalink
- public metadata applies `noindex,nofollow` when the public site is disabled or in maintenance mode

Updated public SEO file proxying:

- Next.js robots/sitemap route handlers now forward the public host/proto to the API
- API can therefore generate correct host-aware canonical SEO output where the request domain is verified

### Tests added

Added `apps/api/tests/production_launch/test_p8_part2_public_urls.py` covering:

- verified custom host resolution for frontend rewrites
- unverified custom host rejection
- custom-domain canonical sitemap and robots URLs
- public site config `public_urls` payload
- page detail/search-index domain-aware URLs
- maintenance robots noindex behavior on a custom domain
- Launch Centre domain-aware public status URLs

## Validation attempted

Available in this sandbox:

```bash
python -m py_compile apps/api/apps/public_site/public_urls.py apps/api/apps/public_site/seo.py apps/api/apps/public_site/views.py apps/api/apps/public_site/urls.py apps/api/apps/website_config/services.py apps/api/apps/disclosures/views.py apps/api/apps/search/services.py apps/api/tests/production_launch/test_p8_part2_public_urls.py
```

Passed.

Not runnable in this sandbox because dependencies are not installed:

```bash
python manage.py check --settings=config.settings.test
python manage.py test tests.production_launch.test_p8_part2_public_urls --settings=config.settings.test -v 2 --keepdb
cd apps/web && npx tsc --noEmit
```

`python manage.py check` fails here with `ModuleNotFoundError: No module named 'django'`. `npx tsc --noEmit` fails here because `node_modules` is absent, so Next/React/Node type packages are unavailable.

## Suggested next slice: P8 Part 3

Continue with public operations/readiness hardening:

1. Add a backend launch operations service for broken-link checks, draft/unpublished checks, stale disclosure checks, and missing contact checks as one public-operations report.
2. Add an API endpoint for the operations report and wire it into Launch Centre stages.
3. Add frontend Launch Centre panels for operations blockers with direct action links.
4. Add tests for stale disclosures, unpublished navigation targets, missing contact details, and launch blocking behavior.
