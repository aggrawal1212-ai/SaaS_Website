# L8 Part 6 — Dashboard and Page Cleanup

## Purpose

This part responds to the review note that several dashboard and page areas exposed internal instructions, checks, local-testing language and developer-facing wording in places intended for normal users.

The goal is not to remove useful tools. The goal is to separate them from routine workflows so that institute admins and reviewers see a clean product surface first.

## Scope completed

- Platform dashboard now focuses on institution access setup.
- Pilot, support, billing and security pages are moved behind an internal-tools toggle.
- Institution dashboard copy is simplified from checklist/local-testing language to website-workspace language.
- Website Builder header now shows only the common actions first: start/edit sample, pages, homepage, documents/gallery, menus, launch and public site.
- Website Builder advanced links are under a “More tools” toggle.
- Sample-site guidance is shorter and less technical.
- Login, public error states and welcome page copy no longer mention Django, API ports or command sequences.
- Module Configuration is renamed in user-facing copy to Feature Access Overview.
- Platform onboarding copy is simplified around institution type, feature access and access code.

## What remains intentionally available

The following are still available, but no longer shown as primary routine cards:

- Pilot Readiness
- Pilot Walkthrough
- Pilot Feedback
- Platform Support
- Platform Billing
- Platform Security
- Feature Library
- Reusable Blocks
- Review Queue

These are useful for platform administration, pilot reviews and later production work, but should not dominate the everyday dashboard.

## Scope intentionally not changed

- No backend model changes.
- No backend endpoint changes.
- No access-control relaxation.
- No new ERP, admissions workflow, payment, exam, LMS, hostel, library transaction, placement, alumni, grievance or inventory features.
- No deployment/provider/P13 work.

## Validation

Sandbox validation performed:

```bash
cd apps/web
npm install --prefer-offline --no-audit --no-fund
./node_modules/.bin/tsc --noEmit --pretty false
npm run e2e:dashboard -- --list
npm run e2e:sample-sites -- --list
```

Docker/browser runtime checks should still be run locally after extracting the full source ZIP.
