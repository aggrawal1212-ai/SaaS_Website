# L8 Sample Website Completeness Audit

This document records the L8 Part 3 sample-site completion pass. The goal is to verify every complete sample website feature-by-feature and page-by-page before moving into sub-admin access work.

## Scope

The sample websites remain public website-builder content only. They are not ERP modules. Admissions remains an information page with links, dates, notices, brochures and contact details only. No applicant login, admission workflow, payment, counselling, examination, LMS, hostel, library-transaction, placement, alumni, grievance or inventory workflow is introduced.

## What is audited

The audit checks every demo blueprint for:

- core public routes: home, pages, notices, documents, gallery, admissions, contact, disclosures, search, sitemap and robots;
- homepage sections and quick links;
- navigation, child menus, footer links and internal page-link resolution;
- required page slugs for institution profile, administration, governance, academics, departments, programmes, academic calendar, admissions, support, IQAC, facilities, library, downloads, RTI, policies, notices board, tenders/recruitment and NAAC/NIRF/AQAR;
- research-specific pages where applicable: research, central facilities, innovation/incubation;
- college-specific activities page;
- page-type catalog compatibility;
- editor-schema readiness for every sample page;
- notices, document placeholders, galleries, contacts, disclosure examples and admissions metadata;
- forbidden ERP/admission-workflow terminology.

## Command

```cmd
python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

JSON output:

```cmd
python manage.py audit_demo_sample_websites --format json --fail-on-gaps
```

## Expected local result

The command should report `Status: ready`, all blueprints ready, and zero critical failures.

## Current blueprint depth

The catalog now includes eight sample sites:

- research institute;
- state university;
- private university;
- deemed university;
- autonomous college;
- affiliated college;
- college;
- general HEI.

Every blueprint includes at least 20 public pages, 12 notices, 21 document placeholders, 3 gallery albums, 12 gallery images, 8 contact entries and 8 disclosure examples. Research-oriented samples include 23 pages.

## Page schema correction

L8 Part 3 fixed an important hidden gap: older sample pages used blueprint-only page-type keys such as `academic_programmes`, `admission_information`, `governance_bodies`, `schools_departments_centres`, `iqac` and `downloads`. These are now aligned to actual editor page-type keys such as `program_page`, `admission_page`, `committee_page`, `department_page`, `iqac_page` and `download_page`.

This means the institute admin should be able to open the sample pages in the page builder with schema-compatible structured fields instead of generic or unknown editor schemas.
