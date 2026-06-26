# HEI SaaS hierarchy and complete sample-site plan

## Decision

The current product must follow this hierarchy before expanding any other scope:

1. **Platform superuser / developer** creates an institution.
2. The platform superuser selects the **institution type**, the **website-builder features** allowed for that institution, and the **institution-only access code**.
3. The institution master admin logs in with email/password plus the access code and sees only the enabled institution website-builder surfaces.
4. The institution master admin creates sub-admins with scoped page/department/content access.
5. Sub-admins can only work on the pages/areas assigned by the master admin.

## Correction made in L8 Part 1

Earlier L6 work stored selected feature codes and generated sample websites. The important gap was that selected website-builder features were not fully separated from backend workflow modules. In particular, `ADMISSIONS` must mean **admissions information on the public website**, not the full admissions application workflow.

L8 Part 1 therefore makes the hierarchy explicit:

- `ADMISSIONS` remains a selected website-builder feature but does not enable the full `ADMISSIONS` workflow module.
- `PAYMENTS`, `EXAM_MANAGEMENT`, ERP, LMS, hostel, library, placement, alumni, grievance and inventory modules remain blocked for this local website-builder pilot.
- Institution admins cannot toggle tenant feature modules. Feature access remains controlled by the platform superuser.
- A read-only hierarchy report shows selected features, backend modules, public/admin surfaces and blockers.

## Sample website direction

Real institution websites such as IIT Delhi, IIT Bombay, Delhi University, Kanpur University and autonomous college websites are useful as **information-architecture references** only. The demo product should not copy their names, logos, documents or text unless the institution gives permission.

The safe implementation pattern is:

- use realistic but fictional institution names;
- build sample pages that resemble common HEI website structure;
- include complete placeholder notices, documents, gallery captions, contact entries, disclosures and admissions information;
- make every item editable by the institution admin;
- clearly mark sample content until reviewed/replaced.

## Revised phase plan

### L8 Part 1 — hierarchy access hardening and E2E hotfix

Completed in this slice.

### L8 Part 2 — richer sample website blueprints

Enhance every blueprint with more realistic complete content:

- research-institution sample similar in structure to IIT-type websites, but fictional;
- state/central university sample similar in structure to DU/Kanpur-type public websites, but fictional;
- autonomous college sample with IQAC, departments, notices and statutory information;
- affiliated/general college samples;
- more complete pages, documents, notices, gallery albums and contact directory entries.

### L8 Part 3 — tenant admin feature-surface dashboard

Add a clear institution-admin page showing exactly what the platform superuser enabled, what is hidden, and which sub-admin templates are available.

### L8 Part 4 — sub-admin scope polish

Make sub-admin creation clearer: selected pages, department assignment, review/publish flags and visible routes should be easy for a non-technical master admin.

### L8 Part 5 — final local hierarchy acceptance

Run platform superuser -> institution admin -> sub-admin -> public sample website acceptance with commands and browser checks.

### L8 Part 2 — richer realistic complete sample website blueprints

Status: completed.

This phase expands the sample-site layer from basic demonstrator content to richer pilot content while keeping every sample fictional and editable. It adds a dedicated `research_institute` institution type and a complete `research_institute_complete_demo` blueprint for IIT-like / national research-institute demonstrations without copying any real institution name, logo, document or text.

Enhanced sample content now includes:

- at least 15 public pages per blueprint;
- research-oriented pages where applicable;
- governance, programmes, academic calendar, student-support, library-information and downloads pages;
- 8 notices per blueprint;
- 12 document placeholders per blueprint;
- 3 gallery albums with 12 generated image placeholders;
- 8 contact directory entries;
- 8 disclosure examples mapped where possible to the UGC disclosure checklist;
- richer homepage sections, quick links and footer links.

Scope remains unchanged: admissions is public information only, and ERP/workflow modules remain blocked for the local website-builder pilot.


## L8 Part 3 sample completeness audit

Run this after generating sample sites and before sub-admin testing:

```cmd
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

This checks all sample website blueprints feature-by-feature and page-by-page, including page-type schema compatibility and internal public links.

## L8 Part 5 — sub-admin feature-aware access assignment

Status: completed.

This phase makes sub-admin creation tenant-feature-aware. Institution master admins can create sub-admins only for the website-builder areas enabled by the platform superuser for that institution subtype. The backend enforces the same restrictions that the UI displays.

Key behaviour:

- sub-admin catalog is filtered by the tenant's selected platform feature codes;
- admissions information access is visible only when `ADMISSIONS` is selected and remains public-information-only;
- accreditation/compliance access is visible only when `ACCREDITATION` is selected;
- communication-gateway access is visible only when `COMMUNICATION_GATEWAY` is selected;
- page assignment rejects admissions/IQAC/NAAC/NIRF pages when the corresponding platform feature is not selected;
- no-code sub-admin roles do not grant platform, ERP, payment, exam-management or full-admissions workflow permissions.

Run:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
```
