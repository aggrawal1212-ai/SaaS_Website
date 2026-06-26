# L8 Part 8 — Main Working Page Cleanup

## Goal

Normal working pages must look like product screens, not development/progress dashboards. This pass removes visible progress/checklist/instruction blocks from the login page, main dashboards and high-traffic website-builder screens.

Diagnostic, pilot, readiness and walkthrough material remains available only in dedicated internal pages/docs where it belongs.

## Cleaned screens

- `/auth/login`
- `/dashboard`
- `/dashboard/website`
- `/dashboard/website/setup`
- `/dashboard/website/branding`
- `/dashboard/website/homepage`
- `/dashboard/website/homepage/sections`
- `/dashboard/website/pages`

## Main changes

- Removed demo credentials and demo-role quick buttons from the login screen.
- Removed welcome/progress/checklist sections from the main institution dashboard.
- Simplified the platform dashboard to institution access cards and a collapsed internal tools section.
- Removed first-time checklist content from normal product cards.
- Removed sample-content marker/progress panels from the Website Builder landing page.
- Removed readiness/onboarding/handoff panels from the Website Builder landing page.
- Removed progress/stat rows from Start Website and homepage editor pages.
- Simplified preview/apply pages so they show actions and selected options rather than long generated-record summaries.
- Removed branding readiness panels and issue lists from the branding editor.
- Renamed page publish-check labels to neutral validation language.

## Preserved dedicated pages

The following remain available because they are intentionally diagnostic or launch-focused:

- `/dashboard/platform/pilot-readiness`
- `/dashboard/platform/pilot-walkthrough`
- `/dashboard/platform/pilot-feedback`
- `/dashboard/website/launch`
- `/dashboard/website/review`

## Scope limits

This pass does not change backend access-control logic, tenant hierarchy, sample website generation, migrations, sub-admin rules or deployment settings.
