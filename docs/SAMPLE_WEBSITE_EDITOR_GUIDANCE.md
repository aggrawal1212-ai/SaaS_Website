# L6 Sample Website Editor Guidance

This document covers the local-first sample website guidance added after the Start Website wizard can apply complete demo blueprints.

## Purpose

When a tenant master admin chooses **Edit a complete sample website**, the system generates ordinary editable public website records. The generated content is useful as a realistic starting point, but it must not be treated as final institutional content.

The guidance layer now marks generated sample content and shows the master admin what should be reviewed or replaced before public launch.

## What is tracked

The system records sample-site metadata on `WebsiteConfig.sample_content_metadata` and marks generated records where a safe metadata field already exists:

- public pages through `PublicPage.structured_content.sample_content_status`;
- homepage sections through `HomepageSection.content.sample_content_status`;
- document placeholders through `FileAsset.metadata.sample_content_status`;
- gallery placeholder images through `FileAsset.metadata.sample_content_status`;
- generated navigation and quick-link records through non-public admin metadata fields.

Notices, contact directory entries and disclosure rows are also listed for manual review, but they are not treated as fully automatic edit markers because those models do not yet have a dedicated metadata column.

## Master-admin guidance locations

The guidance appears in:

- `/dashboard/website/setup` after a sample site is applied;
- `/dashboard/website` as a visible warning card;
- publication readiness as the `sample_content_replaced` warning criterion.

## Local acceptance command

From `D:\SaaS_Website`:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo
```

To make the command fail while sample markers remain open:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --fail-on-open-sample
```

JSON output:

```cmd
docker compose run --rm api python manage.py check_sample_website_acceptance --tenant demo --format json
```

## Scope guard

This is still only website-builder content. It does not create applicant accounts, admission workflow, online forms, merit lists, verification, payment, counselling, student ERP, faculty ERP, LMS, hostel, library, exam management, attendance, placement, alumni, grievance or inventory modules.
