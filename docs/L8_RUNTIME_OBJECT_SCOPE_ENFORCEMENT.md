# L8 Part 7 — Runtime Object-Scope Enforcement

## Purpose

This phase hardens sub-admin access after login. Earlier work filtered the visible sub-admin setup options; this phase enforces the same model at runtime so selected-page users cannot bypass the UI by calling API endpoints directly.

## Enforced hierarchy

Platform superuser controls institution subtype, selected website-builder features and access-code policy. Institute admin can create sub-admins only inside that enabled surface. Sub-admins are then constrained by assigned areas, pages and departments.

## Runtime scope rules

Full tenant admins and platform superusers remain unrestricted inside their allowed administrative surfaces.

Sub-admins created through the no-code sub-admin access screen are object-scoped:

- selected-page editors see and edit only assigned pages;
- page-related preview, publish-check, workflow and review endpoints are restricted to assigned pages;
- selected-page document access is limited to assets referenced by assigned pages and files uploaded by that user;
- gallery endpoints require a gallery/media scope;
- notice endpoints require notice/communication/admissions-information scope;
- disclosure endpoints require compliance scope;
- department/programme/people endpoints continue to respect assigned department scope.

A tenant user who is not a full admin and has no no-code sub-admin profile is treated as having no assigned website objects. This prevents broad manual roles from bypassing the assignment model.

## What was intentionally not added

No ERP modules were added. No admissions workflow was added. No payment, exam, LMS, hostel, library transaction, placement, alumni, grievance or inventory workflows were added.

## Local test command

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
```

## Related manual route

```text
http://localhost:3000/dashboard/users/sub-admins
```
