# Local Pilot Feedback Package

Date: 2026-06-17
Phase: L7 Part 4 — local pilot feedback readiness

This package is for recording feedback during a local pilot walkthrough of the HEI SaaS Website Builder. It is intentionally local-first and does not add backend persistence, deployment work or ERP scope.

## Route

Open this page as the platform superadmin:

```text
http://localhost:3000/dashboard/platform/pilot-feedback
```

The page is platform-only and browser-local. It stores checklist progress and notes in the current browser's local storage. It does not write feedback to the backend database.

## When to use it

Use the feedback page during or immediately after the local walkthrough:

1. Run local readiness.
2. Open the Pilot Walkthrough.
3. Create or review an institution onboarding flow.
4. Login as institution master admin with email, password and institution access code.
5. Use Start Website with the complete sample website path.
6. Review sample-content guidance and public sample websites.
7. Record reviewer feedback in the Pilot Feedback page.

## Feedback sections

The checklist covers:

- local operator preparation;
- superadmin institution onboarding;
- university-admin login with institution access code;
- Start Website sample-vs-blank choice;
- sample-content replacement guidance;
- public website tour;
- final pilot decision.

## Exporting feedback

The page supports:

- copy markdown;
- download markdown;
- download JSON;
- reset local feedback.

Attach the downloaded feedback file to the next development cycle if you want a targeted L7 Part 5 patch based on real laptop/demo observations.

## Scope boundary

Do not use the feedback page to request full ERP features in the current local track. The current pilot remains a website-builder pilot only. Admissions remains informational: link, dates, notices, document links and contact information.

Do not expand:

- Student ERP;
- Faculty ERP;
- LMS;
- Hostel;
- Library;
- Exam Management;
- Attendance;
- Placement;
- Alumni;
- Grievance;
- Inventory;
- full Admission workflow;
- payments, verification, merit list or counselling.

## Recommended local command sequence

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Then open:

```text
http://localhost:3000/dashboard/platform/pilot-readiness
http://localhost:3000/dashboard/platform/pilot-walkthrough
http://localhost:3000/dashboard/platform/pilot-feedback
```

Optional browser smoke:

```cmd
docker compose run --rm web npm run e2e:dashboard
docker compose run --rm web npm run e2e:sample-sites
```

## Output expected after a pilot

At minimum, capture:

1. Overall decision: ready, needs fixes, or blocked.
2. The top three user-facing issues.
3. Any route that produced 400/401/403/404/500.
4. Any confusing field label or button label.
5. Any part where the reviewer expected ERP/admission workflow by mistake.
6. Any sample content that looks unrealistic or incomplete.
7. Any local command that failed.

