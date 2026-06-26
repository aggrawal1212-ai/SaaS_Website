# L6 Demo Website Blueprint Catalog

Date: 2026-06-17
Track: L6 — institution-type access profiles and complete sample website experience

## Purpose

The demo blueprint catalog defines complete sample public websites for each supported HEI institution type. These are source-controlled, data-only definitions. They do not create tenant records, seed database content from read endpoints, or introduce ERP/admission-workflow behavior.

Later L6 phases will generate ordinary editable tenant content from these blueprints so a master admin can either:

1. edit a complete sample website; or
2. start from a cleaner blank/starter setup.

## Implemented in L6 Part 2

Added `apps/api/apps/website_config/demo_blueprints.py` with complete sample definitions for:

- research institute;
- state/public university;
- private university;
- deemed university;
- autonomous college;
- affiliated college;
- standard college;
- general HEI/other.

After L8 Part 2, each blueprint contains a richer pilot-ready public website structure:

- homepage sections;
- public navigation;
- quick links;
- footer columns and footer links;
- at least 15 public pages;
- at least 8 notices;
- at least 12 public document placeholders;
- 3 gallery albums with 12 sample image placeholders;
- at least 8 contact directory entries;
- at least 8 disclosure examples;
- informational admissions content;
- editing guidance for the master admin.

## Scope guardrails

The catalog remains strictly website-builder focused.

It does not include:

- applicant accounts;
- full admission workflow;
- merit list workflow;
- verification workflow;
- payment workflow;
- counselling workflow;
- Student ERP;
- Faculty ERP;
- LMS;
- Hostel;
- Library Management;
- Exam Management;
- Attendance;
- Placement;
- Alumni;
- Grievance workflow;
- Inventory.

Admissions content remains informational only: external link, dates, public notices, brochure/fee document placeholders, instructions and contact details.

## Developer validation helper

The module exposes:

```python
validate_demo_blueprint_catalog()
```

This returns a list of catalog problems without mutating database state.

A local management command was added:

```cmd
python manage.py list_demo_blueprints --validate
```

This command lists all blueprint summaries and fails if the catalog is incomplete or contains out-of-scope workflow/ERP phrases.

## Next phase

L6 Part 3 should add a generator service/management command to apply a selected blueprint to a tenant. Generated content must be ordinary tenant-owned records so the master admin can edit or delete everything from the dashboard.


## L8 Part 2 update

The catalog now supports a dedicated `research_institute` institution type and the `research_institute_complete_demo` blueprint. The sample website is fictional, but its structure follows common Indian HEI public website patterns: academic units, research and innovation pages, central facilities, admissions information, notices, public documents, gallery, contacts and mandatory disclosure links.

The generated sample tenants now cover eight institution-type routes, including:

```text
sample-research-institute
sample-state-university
sample-private-university
sample-deemed-university
sample-autonomous-college
sample-affiliated-college
sample-college
sample-general-hei
```
