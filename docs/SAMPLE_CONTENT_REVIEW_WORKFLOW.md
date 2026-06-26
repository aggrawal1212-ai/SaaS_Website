# L6 Part 6 — Sample content review/replace workflow

This document describes the local-first workflow for clearing generated sample-content markers after a master admin reviews or replaces the demo website content.

## Purpose

A complete sample website is useful for onboarding, but it must not be mistaken for final institutional content. L6 Part 6 keeps the warning active until generated markers are cleared by one of two write-side actions:

1. the admin edits/replaces a generated sample item through existing editors; or
2. the admin explicitly marks a sample group reviewed from the website dashboard or local command.

This does not create any ERP records, admission applications, applicant accounts, merit lists, verification, payment, counselling, LMS, hostel, library, exam-management, attendance, placement, alumni, grievance or inventory workflow.

## What auto-clears markers

The following existing write paths now mark a generated sample item as reviewed/replaced:

- editing a sample public page through the website page builder;
- editing a sample public page through the public-content page endpoint;
- editing a sample homepage section;
- updating sample document metadata/governance;
- replacing a sample document placeholder file;
- editing a sample gallery image caption/order;
- replacing a sample gallery placeholder file.

Read-only dashboard, guidance, public route and report endpoints remain read-only.

## Explicit group review

The dashboard website overview card now has buttons to mark one group or all groups as reviewed. This is intended for cases where the sample content is retained after administrative review.

Backend endpoint:

```text
POST /api/v1/website/sample-content/review/
```

Payload:

```json
{
  "group_key": "pages",
  "reason": "Reviewed and approved by tenant admin."
}
```

Valid `group_key` values:

```text
pages
homepage_sections
documents
gallery
all
```

## Local command

Preview current acceptance status without changing records:

```cmd
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group all
```

Apply review markers:

```cmd
docker compose run --rm api python manage.py mark_sample_content_reviewed --tenant demo --group all --apply
```

Check acceptance:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --fail-on-open-sample
```

## Expected local acceptance

After all groups are reviewed/replaced, sample guidance should show zero open markers and publication readiness should no longer show the sample-content replacement warning.
