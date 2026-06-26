# HEI SaaS Website Builder

Local-first SaaS website-builder for Higher Education Institutions (HEIs).

This repository currently prioritizes the local product flow:

1. Platform superuser signs in.
2. Platform superuser creates an institution and first master-admin account.
3. Institution master admin signs in.
4. Institution master admin builds the public website through Start Website, branding, homepage, pages, navigation, footer, notices, documents, gallery/media, contact information and mandatory disclosures.
5. The public website is previewed locally.

Deployment/provider work and production hardening are intentionally paused until the local website-builder flow is stable.

## Current scope

In scope now:

- platform admin and institution onboarding;
- master-admin login and tenant dashboard;
- Start Website wizard;
- branding, homepage, pages, navigation and footer;
- notices, documents, gallery/media and contact information;
- mandatory disclosures;
- public website rendering and local smoke/manual QA.

Out of scope now:

- Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance, Inventory and full Admission Management;
- deployment/provider/P13-style work;
- production infrastructure settings unless needed for local correctness.

Admissions is informational only in the current scope: use public pages, notices, brochure/document links, dates, external admission URLs and contact details.

## Local Docker startup

From the repository root:

```bash
cp .env.example .env

docker compose up -d --build db redis

docker compose run --rm api python manage.py migrate

docker compose run --rm api python manage.py seed_platform

docker compose run --rm api python manage.py seed_local_acceptance

docker compose up -d --build api web
```

`seed_local_acceptance` creates the deterministic demo tenant plus local E2E accounts. Manual `createsuperuser` is still available if you need an additional custom admin.

Local URLs:

- Frontend: `http://localhost:3000`
- API: `http://localhost:8000`
- Login: `http://localhost:3000/auth/login`
- Demo public site after demo seed: `http://localhost:3000/demo`
- Demo tenant admin: `demo-admin@example.com` / `Demo@12345`

## Local validation commands

```bash
docker compose run --rm api python manage.py check --settings=config.settings.test

docker compose run --rm api python manage.py test tests --settings=config.settings.test -v 2 --keepdb

cd apps/web
npm ci
npm run typecheck
```

Optional smoke commands:

```bash
make sqlite-smoke
make sqlite-qa
make local-e2e-smoke
```

## Local documentation

Read these in order:

1. `docs/LOCAL_TESTING_GUIDE.md`
2. `docs/MASTER_ADMIN_USER_FLOW.md`
3. `docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md`


## Fresh local setup reliability check

After migrations and `seed_platform`, run the read-only verifier:

```bash
docker compose run --rm api python manage.py verify_local_setup
```

For the deterministic demo tenant:

```bash
docker compose run --rm api python manage.py seed_local_acceptance
docker compose run --rm api python manage.py verify_local_setup --include-demo
```

Convenience targets:

```bash
make verify-local
make demo
make verify-demo
```

A one-command Git Bash/bootstrap path is also available:

```bash
bash infra/scripts/local_setup.sh
```

Use `INCLUDE_DEMO=1 bash infra/scripts/local_setup.sh` when you want the demo tenant seeded and verified during bootstrap.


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
