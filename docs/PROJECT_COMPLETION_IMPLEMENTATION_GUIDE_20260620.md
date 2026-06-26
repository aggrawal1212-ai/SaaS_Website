# SaaS Website Builder — Comprehensive Completion Implementation Guide

Date: 2026-06-20  
Source baseline: L8 Part 15 final public smoke handoff source  
Objective: complete the local-first HEI SaaS Website Builder before expanding into production/provider or ERP work.

## 1. Completion principles

1. Keep the product scope narrow: website builder for Indian HEIs.
2. Keep admissions informational only until the website-builder product is complete.
3. Do not build Exam ERP, Student ERP, Faculty ERP, LMS, hostel, library transaction, placement, alumni workflow, grievance or inventory now.
4. Do not start production deployment/provider work now.
5. Do not put progress/checklist/developer text on ordinary working pages.
6. Keep internal reports only on internal/platform/advanced pages or documentation.
7. Every implementation phase must produce:
   - changed-files-only ZIP;
   - full latest source ZIP;
   - context Markdown file;
   - exact local PowerShell/Docker test commands.

## 2. Target completion definition

The project can be considered locally complete when all of these are true:

- Platform superuser can create and edit institution records.
- Platform superuser can select institution category/subtype and allowed website-builder features.
- Institution access code policy works for first/admin login.
- Institution admin sees only allowed website-builder surfaces.
- Institution admin can start from sample website or blank website.
- Website builder can edit branding, homepage, pages, navigation/footer, notices, documents, gallery, disclosures, contact and admissions information.
- Public website renders cleanly for all supported institution types.
- Sub-admins can only see/edit assigned scopes.
- Backend rejects out-of-scope access even if manually posted.
- Local acceptance commands pass.
- Browser smoke routes pass.
- Ordinary pages stay free of developer/checklist/progress copy.

## 3. Phase-by-phase implementation plan

### Phase 16 — Dashboard route-context hardening

Status: **implemented in the first patch based on this guide**.

Goal:
Protect every dashboard working route with the correct tenant/platform route-context wrapper.

Work:

- Wrap unguarded tenant dashboard pages with `RouteScopeGuard mode="tenant"`.
- Wrap unguarded platform dashboard pages with `RouteScopeGuard mode="platform"`.
- Keep `/dashboard` itself unwrapped because `DashboardClient` handles platform vs tenant context.
- Add a source-level audit script to prevent future unguarded dashboard pages.
- Add the audit to local command documentation.

Validation:

```powershell
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run typecheck
```

### Phase 17 — Feature-aware dashboard and sub-admin-aware navigation

Goal:
Make the visible dashboard match the institution feature set selected by the platform superuser and the signed-in user's assigned sub-admin scope.

Backend work:

- Extend `/api/v1/auth/me/` or add a lightweight current-context endpoint with:
  - selected website-builder feature codes;
  - enabled feature surfaces;
  - whether current user is institution master admin or scoped sub-admin;
  - assigned sub-admin area keys;
  - assigned page IDs/slugs where applicable.
- Reuse `hierarchy_feature_access_payload()` and `SubAdminAccessProfile` logic instead of duplicating rules.
- Add tests for master admin vs sub-admin payload.

Frontend work:

- Add `fetchCurrentFeatureAccess()` or enrich `CurrentUser` typing.
- Filter dashboard cards:
  - Always show core website-builder surfaces.
  - Show admissions information only if `ADMISSIONS` selected.
  - Show disclosures/accreditation only if `ACCREDITATION` selected.
  - Show notification/communication surfaces only if `COMMUNICATION_GATEWAY` selected.
  - For sub-admins, show only assigned areas and pages.
- Show a clean access-denied screen if the user manually opens a route outside scope.

Validation:

```powershell
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run e2e:dashboard
```

### Phase 18 — Core website editor completion

Goal:
Make the main website builder editors feel finished and dependable.

Pages to complete:

- `/dashboard/website/setup`
- `/dashboard/website/branding`
- `/dashboard/website/homepage/sections`
- `/dashboard/website/pages`
- `/dashboard/website/navigation`
- `/dashboard/public-content`
- `/dashboard/documents`
- `/dashboard/gallery`
- `/dashboard/disclosures`
- `/dashboard/admissions`

Required work:

- Add consistent field-level validation messages.
- Add destructive-action confirmations.
- Normalize success/error banners.
- Improve loading and empty states.
- Ensure every save button disables during submission.
- Ensure form state resets only after successful save.
- Ensure backend validation errors are shown in human-readable form.
- Ensure public preview links are visible after publishing.
- Confirm upload/replace/delete flows for documents and gallery.

Validation:

- Manual browser walkthrough for each editor.
- API tests for create/update/delete where available.
- Typecheck and dashboard E2E.

### Phase 19 — Public site completeness for all institution types

Goal:
All sample sites should look complete and believable across public pages.

Supported sample routes:

- `sample-research-institute`
- `sample-central-university`
- `sample-state-university`
- `sample-affiliating-university`
- `sample-non-affiliating-university`
- `sample-deemed-university`
- `sample-government-college`
- `sample-autonomous-college`
- `sample-private-college`

Work:

- Review homepage content for all nine sample sites.
- Review structured pages generated by each blueprint.
- Ensure each sample has notices, documents, gallery, contact, disclosures and admissions information where feature-enabled.
- Fix weak or duplicate sample content.
- Confirm fictional sample content remains fictional and not copied from real institutions.

Validation:

```powershell
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm web npm run e2e:sample-sites
docker compose run --rm web npm run e2e:public-final
```

### Phase 20 — Public search, SEO and accessibility finish

Goal:
Public website pages should be usable, searchable and reasonably accessible.

Work:

- Validate search coverage for pages, notices, documents, disclosures and contacts.
- Confirm no private/unpublished content appears in public search.
- Confirm tenant sitemap and robots routes work.
- Review keyboard navigation and skip links.
- Review mobile menu and focus states.
- Validate empty states and 404 behavior.

Validation:

```powershell
docker compose run --rm web npm run e2e:public-site
docker compose run --rm web npm run e2e:public-final
```

### Phase 21 — Local acceptance closeout

Goal:
Run the full local acceptance suite and fix only actual failures.

Command sequence:

```powershell
cd D:\SaaS_Website
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:working-copy
docker compose run --rm web npm run audit:route-scope
docker compose run --rm web npm run e2e:public-final
docker compose run --rm web npm run e2e:dashboard
docker compose ps
```

### Phase 22 — Pilot package and user-facing documentation

Goal:
Prepare the product for a real guided pilot demo.

Work:

- Create a short platform-superuser guide.
- Create an institution-admin guide.
- Create a sub-admin guide.
- Create a local troubleshooting guide.
- Create a pilot demo sequence.
- Create a known-limits list clearly separating current website-builder scope from future ERP/payment modules.

### Phase 23 — Deferred production work

Start this only after local completion is stable.

Possible later work:

- Real domain provisioning and DNS verification.
- Storage provider setup.
- Email/SMS providers.
- Billing plans and payments.
- Production security hardening.
- Observability and support operations.
- Deployment pipeline.
- Legal/policy pages.

## 4. Immediate next development sequence

1. Complete Phase 16 route-scope hardening.  
2. Run local route-scope and working-copy audits.  
3. Move to Phase 17 feature-aware dashboard filtering.  
4. Then complete editor hardening phase-by-phase.  

