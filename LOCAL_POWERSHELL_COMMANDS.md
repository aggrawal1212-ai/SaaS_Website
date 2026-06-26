# SaaS Website Builder — Local PowerShell Commands

This file is the routine command sheet for running and testing the local project from Windows PowerShell.

Use these commands from the project root:

```powershell
cd D:\SaaS_Website
```

The project uses Docker Compose. Keep Docker Desktop running before executing these commands.

---

## 1. First run after extracting a new source ZIP

Run this section whenever you replace the source code with a newly provided ZIP.

```powershell
cd D:\SaaS_Website
```

Moves PowerShell into the project folder.

```powershell
docker compose up -d --build db redis
```

Starts PostgreSQL and Redis in the background. `--build` makes sure Docker rebuilds service images if the configuration changed.

```powershell
docker compose run --rm api python manage.py migrate
```

Applies Django database migrations. Run this after every source update because new backend fields or tables may have been added.

```powershell
docker compose run --rm api python manage.py seed_platform
```

Seeds platform-level catalogs such as modules, permissions, roles, website presets, disclosure definitions, page-type catalogs, and plans.

```powershell
docker compose run --rm api python manage.py seed_local_acceptance
```

Creates or refreshes deterministic local acceptance data: the demo public tenant, a platform admin login, and a tenant-admin login used by authenticated Playwright smoke tests. The default local credentials are `platform-admin@example.com / Demo@12345` and `demo-admin@example.com / Demo@12345`.

```powershell
docker compose run --rm api python manage.py verify_local_setup
```

Verifies that the local platform seed is complete.

```powershell
docker compose run --rm api python manage.py list_demo_blueprints --validate
```

Checks that demo/sample website blueprints are valid.

```powershell
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

Runs the feature-by-feature and page-by-page sample website completeness audit. It should finish without gaps.

```powershell
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

Creates or refreshes all local sample websites for the supported institution hierarchy.

```powershell
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
```

Checks whether the local system is ready for a pilot walkthrough.

```powershell
docker compose up -d --build api web
```

Builds and starts the API and frontend services.

```powershell
docker compose ps
```

Shows running containers and ports. Confirm that `api`, `web`, `db`, and `redis` are running.

---

## 2. Daily start command sequence

Run this when the source code is already prepared and you only want to start local work.

```powershell
cd D:\SaaS_Website
```

```powershell
docker compose up -d db redis api web
```

Starts existing containers without rebuilding.

```powershell
docker compose ps
```

Confirms the containers are running.

Open these in the browser:

```text
Frontend: http://localhost:3000
API:      http://localhost:8000
```

---

## 3. Daily start with rebuild

Use this when files changed or after applying a new patch/ZIP.

```powershell
cd D:\SaaS_Website
```

```powershell
docker compose up -d --build db redis api web
```

Rebuilds images and starts the complete local stack.

```powershell
docker compose run --rm api python manage.py migrate
```

Applies any new database migrations.

```powershell
docker compose run --rm api python manage.py seed_platform
```

Refreshes catalogs safely.

```powershell
docker compose run --rm api python manage.py seed_local_acceptance
```

Refreshes the deterministic local demo tenant and E2E logins.

```powershell
docker compose run --rm api python manage.py verify_local_setup
```

Verifies the local catalog state.

---

## 4. Essential backend checks

Run these after each source update.

```powershell
docker compose run --rm api python manage.py check --settings=config.settings.test
```

Runs Django system checks using the test settings.

```powershell
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Confirms that no migration files are missing.

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_local_acceptance_seed --settings=config.settings.test -v 2 --keepdb
```

Checks deterministic local acceptance seed accounts for platform and tenant-admin browser smoke tests.

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access --settings=config.settings.test -v 2 --keepdb
```

Checks platform-superuser institution hierarchy and feature-access rules.

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_sample_website_completeness --settings=config.settings.test -v 2 --keepdb
```

Checks sample website completeness rules.

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
```

Checks sub-admin feature-aware assignment rules.

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
```

Checks runtime object-scope enforcement for sub-admin pages, documents, and gallery access.

---

## 5. Essential frontend checks

```powershell
docker compose run --rm web npm run typecheck
```

Runs TypeScript validation for the frontend.

```powershell
docker compose run --rm web npm run audit:working-copy
```

Checks that ordinary working pages do not expose internal progress, checklist, command or handoff copy.

```powershell
docker compose run --rm web npm run audit:route-scope
```

Verifies that dashboard working pages are protected by the correct tenant/platform access wrapper.

```powershell
docker compose run --rm web npm run audit:dashboard-access
```

Verifies that tenant dashboard routes and cards have explicit permission, feature and sub-admin scope metadata.

```powershell
docker compose run --rm web npm run audit:editor-completion
```

Checks that core website editor pages keep shared validation, feedback banners, field-level errors and confirmation safeguards wired in.

```powershell
docker compose run --rm web npm run audit:content-manager-completion
```

Checks that content-manager editors keep validation, feedback and confirmation safeguards wired in.

```powershell
docker compose run --rm web npm run audit:content-manager-e2e
```

Checks that authenticated content-manager Playwright coverage exists for the core editor route matrix.

```powershell
docker compose run --rm web npm run e2e:dashboard
```

Runs authenticated dashboard Playwright smoke tests.

```powershell
docker compose run --rm web npm run e2e:content-manager
```

Runs authenticated tenant-admin content-manager Playwright smoke tests. The local Docker defaults use `demo-admin@example.com / Demo@12345` after `seed_local_acceptance` has been run.

```powershell
docker compose run --rm web npm run audit:local-acceptance
docker compose run --rm web npm run audit:playwright-docker
```

Checks that the local acceptance seed command, Docker-internal E2E base URL, Playwright browser image, and final E2E script are wired.

```powershell
docker compose run --rm web npm run e2e:local-acceptance
```

Runs the full local frontend acceptance chain: working-copy audits, route/access/editor/content-manager audits, public E2E, authenticated dashboard E2E, and authenticated content-manager E2E.

```powershell
docker compose run --rm web npm run e2e:sample-sites
```

Runs Playwright smoke tests for the sample public websites.

The Docker web image now uses the Playwright browser base image, so browser binaries are included after rebuilding `web`. Docker Compose runs browser tests against `http://web:3000` inside the Compose network. If a root `.env` contains `E2E_BASE_URL=http://127.0.0.1:3000`, Docker E2E still uses `E2E_DOCKER_BASE_URL` to avoid connection-refused errors from inside the test container. If running outside Docker or using an old image and Playwright browser binaries are missing, run:

```powershell
docker compose run --rm web npm run e2e:install
```

Then rerun the E2E command.

---

## 6. Full local acceptance sequence

Use this before sharing a build for review.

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
docker compose run --rm api python manage.py list_demo_blueprints --validate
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
docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
```

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
```

```powershell
docker compose up -d --build api web
```

```powershell
docker compose run --rm web npm run typecheck
```

```powershell
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run audit:editor-completion
docker compose run --rm web npm run audit:content-manager-completion
docker compose run --rm web npm run audit:content-manager-e2e
```

```powershell
docker compose run --rm web npm run e2e:dashboard
docker compose run --rm web npm run e2e:content-manager
```

```powershell
docker compose run --rm web npm run e2e:sample-sites
```

---

## 7. Useful browser URLs

```text
Main frontend:                         http://localhost:3000
Login:                                 http://localhost:3000/auth/login
Platform institution setup:             http://localhost:3000/dashboard/platform/tenants
Platform pilot readiness:               http://localhost:3000/dashboard/platform/pilot-readiness
Platform pilot walkthrough:             http://localhost:3000/dashboard/platform/pilot-walkthrough
Institute dashboard:                    http://localhost:3000/dashboard
Website builder:                        http://localhost:3000/dashboard/website
Start website:                          http://localhost:3000/dashboard/website/setup
Sub-admin access:                       http://localhost:3000/dashboard/users/sub-admins
Sample research institute:              http://localhost:3000/sample-research-institute
Sample central university:              http://localhost:3000/sample-central-university
Sample state university:                http://localhost:3000/sample-state-university
Sample affiliating university:          http://localhost:3000/sample-affiliating-university
Sample non-affiliating university:      http://localhost:3000/sample-non-affiliating-university
Sample deemed university:               http://localhost:3000/sample-deemed-university
Sample government college:              http://localhost:3000/sample-government-college
Sample autonomous college:              http://localhost:3000/sample-autonomous-college
Sample private college:                 http://localhost:3000/sample-private-college
```

---

## 8. Logs and troubleshooting

```powershell
docker compose logs api --tail=100
```

Shows recent backend logs.

```powershell
docker compose logs web --tail=100
```

Shows recent frontend logs.

```powershell
docker compose logs db --tail=100
```

Shows recent database logs.

```powershell
docker compose restart api web
```

Restarts API and web containers without rebuilding.

```powershell
docker compose down
```

Stops all containers but keeps named volumes/data.

```powershell
docker compose down -v
```

Stops all containers and deletes Docker volumes. Use only when you intentionally want a fresh database.

---

## 9. Recommended routine

For normal daily work:

```powershell
cd D:\SaaS_Website
docker compose up -d db redis api web
docker compose ps
```

After receiving a new source ZIP:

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
```

## Dashboard route-scope audit

```powershell
docker compose run --rm web npm run audit:route-scope
```

Verifies that dashboard working pages are protected by the correct tenant/platform access wrapper.

```powershell
docker compose run --rm web npm run audit:dashboard-access
docker compose run --rm web npm run audit:editor-completion
docker compose run --rm web npm run audit:content-manager-completion
docker compose run --rm web npm run audit:content-manager-e2e
```

Verifies that tenant dashboard routes and cards have explicit permission, feature and sub-admin scope metadata.

## L8 Part 26 - Navigation, resume editing, error cleanup and speed check

After applying L8 Part 26, run:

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

Manual checks:

```powershell
# Dashboard underscore path should redirect to the hyphen route:
Start-Process "http://localhost:3000/dashboard/master_data"

# Institution editor should show quick navigation:
Start-Process "http://localhost:3000/dashboard/website/setup"
```

## L8 Part 27 quick verification

After applying the membership/listing fix, rebuild and verify the two corrected workflows:

```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py test tests.local_access.test_l8_institution_membership_selection --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

Manual checks:

```powershell
Start-Process "http://localhost:3000/dashboard"
Start-Process "http://localhost:3000/dashboard/platform/tenants"
```

Expected result: a tenant user with more than one institution sees institution choices instead of a dead-end access page, and the platform page shows created institutions or a clear recoverable error instead of silently showing nothing.


## L8 Part 28 notes

- Dashboard pages now show Dashboard, Continue website and Logout floating actions.
- Docker/local web runs use `NEXT_PUBLIC_API_URL=auto`: host browser calls `http://localhost:8000`, while Docker E2E served from `http://web:3000` calls `http://api:8000`.
- The web Docker command uses Next.js Turbo dev mode for smoother local navigation.
- The platform institution list now falls back safely when onboarding detail or activation request APIs are temporarily unavailable.

## L8 Part 29 local acceptance note

The local API container now auto-seeds deterministic acceptance data when `LOCAL_AUTO_SEED_ACCEPTANCE=1` (the Docker Compose default). This prepares the `demo` tenant and all institution-type sample public websites used by Playwright. You may still run the command manually before E2E for an explicit refresh:

```powershell
docker compose run --rm api python manage.py seed_local_acceptance
```
