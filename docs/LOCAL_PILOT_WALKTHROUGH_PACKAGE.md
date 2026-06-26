# L7 Part 3 — Local Pilot Walkthrough Package

Date: 2026-06-17
Scope: local-first HEI SaaS Website Builder pilot demonstration.

This package gives the platform operator a repeatable local script for demonstrating the current product without entering deployment/provider work and without expanding ERP scope.

## 1. Product scope lock for the walkthrough

The demo must stay inside the HEI website-builder scope:

- platform superadmin onboarding;
- institution type selection;
- feature access selection;
- institution login access code handoff;
- master-admin Start Website flow;
- complete sample website editing;
- sample-content review/replacement guidance;
- public website pages, notices, documents, gallery, admissions information, contact, disclosures, search, sitemap and robots.

Do not demonstrate or promise full Admission ERP, applicant accounts, merit list, verification, payment, counselling, Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory.

## 2. Pre-demo local commands

From `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Optional browser smoke:

```cmd
docker compose run --rm web npm run e2e:sample-sites
```

If Playwright browsers are missing:

```cmd
docker compose run --rm web npm run e2e:install
docker compose run --rm web npm run e2e:sample-sites
```

## 3. Browser walkthrough route

Open this as platform superadmin:

```text
http://localhost:3000/dashboard/platform/pilot-walkthrough
```

The page provides:

- copyable pre-demo commands;
- platform-superadmin demo steps;
- university-admin demo steps;
- sample-content review steps;
- public website route sheet for all sample institution types.

## 4. Demonstration sequence

### Act 1 — Operator readiness

Open:

```text
http://localhost:3000/dashboard/platform/pilot-readiness
```

Confirm:

- no critical blocker;
- seven sample sites are prepared;
- Start Website sample mode is available;
- commands are visible if preparation is missing.

Talking point: the report is read-only. It does not silently seed data or mutate tenant records.

### Act 2 — Platform superadmin creates an institution

Open:

```text
http://localhost:3000/dashboard/platform/tenants
```

Show:

- institution type selection;
- allowed website-builder feature selection;
- institution access code field;
- master-admin handoff details after creation.

Talking point: the superadmin chooses what the institution can access. The institution is not given every feature by default.

### Act 3 — University admin starts the website

Sign in as the institution master admin using:

- email;
- password;
- institution access code.

Open:

```text
http://localhost:3000/dashboard/website/setup
```

Show:

- Edit a complete sample website;
- Create my own website;
- recommended blueprint for the institution type;
- preview and apply.

Talking point: the complete sample website prevents a blank-start problem for non-technical university staff.

### Act 4 — Review and replace sample content

Open:

```text
http://localhost:3000/dashboard/website
```

Show:

- sample-content warning card;
- guidance to replace pages, homepage sections, documents and gallery placeholders;
- Mark reviewed buttons for acceptable groups.

Optional command:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --format markdown
```

Talking point: sample content is not hidden. The dashboard makes it visible until reviewed or replaced.

### Act 5 — Public website tour

Open one or more sample sites:

```text
http://localhost:3000/sample-research-institute
sample-state-university
http://localhost:3000/sample-private-university
http://localhost:3000/sample-deemed-university
http://localhost:3000/sample-autonomous-college
http://localhost:3000/sample-affiliated-college
http://localhost:3000/sample-college
http://localhost:3000/sample-general-hei
```

For each sample site, verify:

```text
/pages/about
/admissions
/notices
/documents
/gallery
/contact
/disclosures
/search?q=admissions
/sitemap.xml
/robots.txt
```

## 5. Evidence checklist

Record the result of these checks before calling the local pilot complete:

- `check_local_pilot_readiness --fail-on-blockers` exits successfully.
- All seven sample sites exist.
- Browser opens `/dashboard/platform/pilot-walkthrough`.
- Browser opens `/dashboard/platform/pilot-readiness`.
- Platform superadmin can open institution onboarding.
- Tenant master admin can login with the institution access code.
- Start Website sample mode can preview and apply a complete sample website.
- Sample-content warning appears after sample apply.
- Public sample sites open core routes without 4xx/5xx errors.

## 6. Next local step

After this walkthrough package is verified on the laptop, the next local slice should be based on actual user feedback from the demo. Deployment/provider/P13 work should remain paused until the local pilot is accepted.
