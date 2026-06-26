# L6 Demo Blueprint Generator

The L6 demo blueprint generator converts a source-controlled sample website blueprint into normal editable tenant content. It is meant for local-first onboarding and review: the master admin can inspect a complete public website, then edit the generated pages and records or build a blank website later.

## Scope

The generator creates only website-builder/public-site content:

- website config metadata;
- homepage sections;
- public navigation;
- quick-link groups and links;
- footer columns and links;
- published public pages;
- published notices;
- public document placeholders;
- gallery albums and generated local SVG placeholders;
- contact directory entries;
- informational admissions page content;
- selected published disclosure examples when the UGC checklist is available.

It does not create applicant accounts, admission workflow, payment workflow, counselling workflow, student ERP, faculty ERP, LMS, hostel, library, exam-management, attendance, placement, alumni, grievance or inventory records.

## Local command

Dry-run first:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --format markdown
```

Apply to a tenant:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --apply --format markdown
```

Use a specific blueprint:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --blueprint state_university_complete_demo --apply
```

Force sample records to update if they already exist:

```cmd
docker compose run --rm api python manage.py apply_demo_blueprint --tenant demo --blueprint state_university_complete_demo --apply --force-update-existing
```

By default the generated content uses the tenant name, city, state, email and phone. For a platform-owned showcase tenant, pass `--use-blueprint-identity` to use the sample institution identity contained in the blueprint.

## Review path after applying

Open:

```text
http://localhost:3000/{tenantSlug}
http://localhost:3000/{tenantSlug}/pages/about
http://localhost:3000/{tenantSlug}/admissions
http://localhost:3000/{tenantSlug}/notices
http://localhost:3000/{tenantSlug}/documents
http://localhost:3000/{tenantSlug}/gallery
http://localhost:3000/{tenantSlug}/contact
http://localhost:3000/{tenantSlug}/disclosures
http://localhost:3000/{tenantSlug}/search?q=admissions
```

The content remains ordinary tenant-owned website content and can be edited from the existing dashboard screens.

## Start Website integration

L6 Part 4 connects the generator to the tenant Start Website wizard.

The wizard payload accepts:

```json
{
  "starter_mode": "sample",
  "demo_blueprint_key": "state_university_complete_demo"
}
```

`starter_mode=sample` applies the selected complete demo blueprint as editable public website records. `starter_mode=blank` keeps the earlier custom setup behavior.

Preview remains read-only. Actual generation happens only through the explicit Start Website apply POST or the management command from L6 Part 3.
