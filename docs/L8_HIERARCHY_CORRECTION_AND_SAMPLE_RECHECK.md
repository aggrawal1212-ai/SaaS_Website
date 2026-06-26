# L8 Part 4 — Hierarchy Correction and Sample Website Recheck

## Purpose

This part corrects the institution hierarchy so the platform superuser controls the full creation and correction path:

1. Select institution category.
2. Select institution subtype.
3. Select only the website-builder features associated with that subtype.
4. Assign or rotate the institution access code.
5. Edit these controls later for any created institution.

Institution admins cannot self-enable hidden features or workflow/ERP modules.

## Explicit hierarchy

- Research Institute
  - Research institute
- University
  - Central university
  - State university
  - Affiliating university
  - Non-affiliating university
- College
  - Government college
  - Autonomous college
  - Private college
- Deemed University
  - Deemed university

Legacy values such as `university`, `college`, `affiliated_college`, `private_university` and `other` remain accepted for older local data, but the platform onboarding UI now uses the explicit hierarchy above.

## Feature access rules

Website-builder feature codes currently allowed are:

- `ADMISSIONS`: informational admissions content only.
- `ACCREDITATION`: IQAC/accreditation/disclosure public website support.
- `COMMUNICATION_GATEWAY`: public notices/contact/announcement-readiness hooks only.

`government_college` does not receive `COMMUNICATION_GATEWAY` by default and the API rejects it if selected for that subtype. ERP/workflow modules remain blocked.

## Platform correction endpoint

```http
PATCH /api/v1/platform/tenants/{tenant_slug}/feature-access/
```

Example payload:

```json
{
  "institution_type": "state_university",
  "selected_feature_codes": ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  "admin_access_code_required": true,
  "admin_access_code": "MCBU-2026",
  "notes": "Corrected by platform superuser after hierarchy review."
}
```

If `admin_access_code` is omitted and access-code login is already enabled, the existing hash is preserved. The API never returns the access code.

## Recheck commands

```cmd
python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
```

## Scope guard

This part does not add applicant accounts, full admission workflow, student ERP, faculty ERP, LMS, hostel workflow, library transaction workflow, exam management, attendance, placement workflow, alumni portal, grievance workflow, inventory, or payments.
