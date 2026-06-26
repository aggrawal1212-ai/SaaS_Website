# Browser E2E and Accessibility Smoke Checks

P12 Part 2 adds Playwright-based browser smoke coverage for release confidence. The goal is not exhaustive UI testing yet. The goal is to catch release-blocking failures that backend tests and TypeScript compilation cannot detect: broken route rendering, inaccessible first screens, missing labels, server errors in public routes, and dashboard pages that fail after authentication.

## Scope

The browser suite includes these core specs:

| Spec | Purpose | Auth required |
| --- | --- | --- |
| `apps/web/e2e/public-site.smoke.spec.ts` | Root marketing page, public tenant homepage, notices, documents, disclosures, and search route smoke. | No |
| `apps/web/e2e/institution-type-sample-sites.smoke.spec.ts` | Institution-type sample-site route matrix, public navigation, robots and sitemap smoke. | No |
| `apps/web/e2e/public-final-smoke.spec.ts` | Final public detail-route, disclosure-detail and clean 404 state smoke. | No |
| `apps/web/e2e/onboarding.smoke.spec.ts` | Public activation request intake page smoke and form-label check. | No |
| `apps/web/e2e/dashboard-authenticated.smoke.spec.ts` | Dashboard and tenant-admin welcome checklist smoke. | Yes |
| `apps/web/e2e/platform-admin.smoke.spec.ts` | Platform tenant, security, billing, and support pages smoke. | Yes |
| `apps/web/e2e/content-manager-dashboard.smoke.spec.ts` | Tenant-admin content-manager route matrix for website, branding, homepage, pages, navigation, notices, documents, gallery, disclosures and admissions editors. | Yes |

The accessibility helper performs dependency-free smoke assertions. It checks that a page has a visible `<h1>`, links and buttons have names, images use an `alt` attribute, and form controls expose labels/ARIA labels/placeholders. This is not a full WCAG audit; it is a fast release-safety gate.

## Local commands

Before authenticated browser checks, run from the repository root:

```bash
docker compose run --rm api python manage.py seed_local_acceptance
```

From `apps/web`:

```bash
npm ci
npm run build
npm run e2e:install
npm run e2e:public
```

Final public smoke command:

```bash
npm run e2e:public-final
```

This command runs the public-site smoke, institution-type sample-site smoke and final public detail/404 smoke together.

For Docker-based local acceptance, rebuild the web image after pulling/applying patches; the image includes Playwright browser binaries.

Combined local browser acceptance command:

```bash
npm run audit:playwright-docker
npm run e2e:local-acceptance
```

This command runs the public final suite, authenticated dashboard suite and authenticated tenant-admin content-manager suite.

For authenticated smoke tests, run the frontend against a seeded backend and provide credentials:

```bash
E2E_BASE_URL=http://127.0.0.1:3000 \
E2E_PUBLIC_TENANT_SLUG=demo \
E2E_ADMIN_EMAIL=platform-admin@example.com \
E2E_ADMIN_PASSWORD='Demo@12345' \
npm run e2e:dashboard
```

Tenant-admin content-manager route matrix:

```bash
E2E_BASE_URL=http://127.0.0.1:3000 \
E2E_TENANT_ADMIN_EMAIL=demo-admin@example.com \
E2E_TENANT_ADMIN_PASSWORD='Demo@12345' \
npm run e2e:content-manager
```

From repository root, source-only scaffolding validation is available without installing browsers:

```bash
P12_E2E_SOURCE_ONLY=1 bash infra/scripts/production_p12_browser_e2e_check.sh
```

Full browser validation from repository root:

```bash
P12_INSTALL_PLAYWRIGHT_BROWSERS=1 bash infra/scripts/production_p12_browser_e2e_check.sh
```

Public-only browser validation:

```bash
P12_E2E_PUBLIC_ONLY=1 bash infra/scripts/production_p12_browser_e2e_check.sh
```

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `E2E_BASE_URL` | `http://127.0.0.1:3000` | Frontend base URL used by host/manual Playwright runs. |
| `E2E_DOCKER_BASE_URL` | `http://web:3000` | Frontend base URL used inside Docker Compose when `E2E_SKIP_WEB_SERVER=1`; this avoids `127.0.0.1` pointing at the test container. |
| `E2E_DOCKER` | `1` in Docker Compose | Marks the web container as a Docker E2E runtime so Playwright can choose the Docker-internal base URL safely. |
| `E2E_PUBLIC_TENANT_SLUG` | `demo` | Tenant slug used for public-site smoke checks. |
| `E2E_ADMIN_EMAIL` | `platform-admin@example.com` | Authenticated platform dashboard user email for local acceptance. |
| `E2E_ADMIN_PASSWORD` | `Demo@12345` | Authenticated platform dashboard user password for local acceptance. |
| `E2E_TENANT_ADMIN_EMAIL` | `demo-admin@example.com` | Tenant-admin email for authenticated content-manager route smoke. |
| `E2E_TENANT_ADMIN_PASSWORD` | `Demo@12345` | Tenant-admin password for authenticated content-manager route smoke. |
| `E2E_SKIP_WEB_SERVER` | empty | When set, Playwright will not start `npm run start`; use it against an already-running server. |
| `P12_E2E_SOURCE_ONLY` | `0` | Validate only scaffolding files and scripts. |
| `P12_E2E_PUBLIC_ONLY` | `0` | Run only public/onboarding specs. |
| `P12_INSTALL_PLAYWRIGHT_BROWSERS` | `0` | Install Playwright browsers inside the script before running tests. |

## CI behavior

The default CI workflow includes `browser-e2e-source-check`, which validates the Playwright scaffolding without requiring browser binaries. The actual browser job `browser-e2e-smoke` is opt-in and runs only when the repository variable `RUN_BROWSER_E2E` is set to `true`.

This keeps normal pull-request CI lightweight while still making browser evidence available for staging or release branches.

## Release evidence

Before production promotion, attach the Playwright report or terminal output for:

1. Public website smoke against a seeded staging tenant.
2. Activation request page smoke.
3. Authenticated tenant-admin dashboard smoke.
4. Authenticated platform-admin smoke, if the release changes platform operations.

The P12 release confidence command includes browser E2E source readiness and browser matrix status:

```bash
cd apps/api
python manage.py p12_release_confidence_check --browser-e2e-only --pretty --settings=config.settings.test
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

## P12 Part 3 local runner

Use `bash infra/scripts/local_e2e_smoke.sh` to start the local SQLite-backed API and Next.js frontend together, seed the deterministic demo smoke data, run Playwright public and authenticated smoke tests, and copy `playwright-report` plus `test-results` into `artifacts/p12`. For Docker Compose local acceptance, keep the default `E2E_DOCKER_BASE_URL=http://web:3000`; `127.0.0.1` is only correct for host-side Playwright runs.
