# P3 Part 5 Closeout: RBAC and Object-Permission Completion

## Scope

This part closes the remaining local-first P3 gap: sub-admins created through the no-code access workflow must not be able to browse or mutate dashboard areas they were not assigned, even when they hold the base `website.view` permission.

P2 already covered cross-tenant isolation. P3 Part 5 focuses on same-tenant, valid-user negative cases.

## Implemented hardening

### Dashboard area read-gates

The following dashboard/admin read paths now require the same area-specific permissions already required for write operations:

- Homepage builder:
  - `website.homepage.manage`
- Navigation/menu builder:
  - `website.navigation.manage`
- Footer builder:
  - `website.footer.manage`
- Quick-link group/link builder:
  - `website.navigation.manage`
- Website media picker:
  - `documents.view_private`
- Notices:
  - `notices.create`
- Gallery:
  - `gallery.manage`

This prevents a selected-page editor from reading homepage, navigation, footer, notices, or gallery screens merely because the profile receives base `website.view`.

### Preserved intended access

- Master Admin / Tenant Admin remains unrestricted by no-code sub-admin area gates.
- Page editors retain assigned page and media access.
- Homepage managers can read homepage sections but not menus/notices.
- Navigation managers can manage menus, footer, and quick-link groups/links.
- Notice managers can draft notices but cannot publish without `notices.publish`.
- Media managers can upload private media but cannot make documents public without `documents.publish`.
- Compliance assistants can prepare and submit disclosure content but cannot publish without `disclosures.publish`.

## Tests added

New file:

`apps/api/tests/production_auth/test_subadmin_object_permission_closeout.py`

Coverage includes:

1. Selected-page editor cannot read unassigned builder areas.
2. Selected-page editor keeps media access.
3. Homepage manager can read homepage only.
4. Navigation manager can read/manage navigation, footer, and quick-link groups, but not homepage/media.
5. Notice manager can create draft notices but cannot publish notices.
6. Media manager can upload tenant-private files but cannot publish files.
7. Compliance assistant can prepare and submit disclosure content but cannot publish disclosure content.
8. Tenant Admin remains unrestricted.

## Validation

Commands run:

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p3-auth-check
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p2-tenant-hardening-check
cd apps/api && /mnt/data/saas_work/.venv/bin/python manage.py test tests.website_config --settings=config.settings.test --verbosity 1
cd apps/api && /mnt/data/saas_work/.venv/bin/python manage.py test tests.gallery tests.public_site tests.documents --settings=config.settings.test --verbosity 1
```

Results:

- P3 authentication/RBAC check: 71 tests passed.
- P2 tenant hardening check: 75 tests passed.
- Website config focused tests: 45 tests passed.
- Gallery/public-site/document focused tests: 21 tests passed.

## Database impact

No migration was added in this part.

## Honest status

P3 is now acceptable for the current local-first codebase. The implementation covers authentication hardening, password reset, invitation/email verification, JWT session revocation, optional local-first 2FA scaffold, user suspend/restore lifecycle, tenant isolation regression tests, and the remaining sub-admin area-boundary read/write tests.

Items deliberately deferred to later phases:

- Production-grade encrypted/KMS storage for TOTP secrets: P10.
- Full refresh-token rotation/blacklist table if required by deployment policy: P10.
- Cloud signed/private media URLs: P7/P10.
- Advanced support impersonation workflow: P9/P10.
- External penetration-testing checklist closure: P10.

## Recommended next phase

Proceed to P4: Data Import/Export and Master Data Productionization.
