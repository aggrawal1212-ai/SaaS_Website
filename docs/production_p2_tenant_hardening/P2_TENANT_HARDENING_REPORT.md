# Phase P2 Tenant Hardening Report

## Scope covered so far

P2 has been implemented in two backend-focused work packages while keeping the project local-first.

### Part 1: tenant-owned API boundary hardening

Completed earlier:

- Added standard `for_tenant()` managers to tenant-referenced models that lacked the shared tenant queryset helper.
- Fixed `FileAssetDetailView.patch()` so document category updates validate against the current institution.
- Added direct-ID regression tests for tenant-owned pages, notices, departments, and documents.
- Added cross-tenant document-category update regression coverage.

### Part 2: localhost migration guard and page-adjacent object scoping

This part first addressed the reported localhost crash:

```text
ProgrammingError at /api/v1/departments/
column academics_department.extra_data does not exist
```

The root cause is an existing local PostgreSQL volume that had not been migrated to the current source schema. The `Department.extra_data` model field and migration already exist in source, but the running database did not have the column. To reduce this recurring local failure mode:

- Added a local API container entrypoint that runs `python manage.py migrate --noinput` before starting the Django dev server.
- Added a PostgreSQL healthcheck to `docker-compose.yml` so the API waits for the database to accept connections before running migrations.
- Added `make local-repair-db` for manually repairing an older local database volume.

This does not add a new migration and does not alter production settings.

## Backend hardening completed in Part 2

### Selected-page sub-admin scoping for page-adjacent records

The existing page list/detail/preview/publish/workflow endpoints were already scoped through `filter_pages_for_subadmin()`. This part closes an adjacent bypass risk:

- `ContentVersionListView` now filters public-page versions through the same selected-page scope.
- `ContentTranslationListCreateView` now filters public-page translations through the same selected-page scope.
- `ContentTranslationDetailView` now filters direct-ID access through the same selected-page scope.
- `ContentTranslationPublishView` now filters direct-ID publishing through the same selected-page scope.
- Translation creation for `content_type="public_page"` now confirms the target page is visible to the current user.

This prevents a selected-page sub-admin from seeing or creating translations/versions for unassigned pages by using generic content endpoints.

### Reorder and relation-isolation tests

New regression tests now cover:

- Homepage reorder rejects another institution's homepage section UUID.
- Navigation reorder rejects another institution's navigation item as parent.
- Footer-link creation rejects another institution's footer column.
- Quick-link creation rejects another institution's link group.

## Files changed in this P2 continuation

- `docker-compose.yml`
- `Makefile`
- `apps/api/scripts/local_api_entrypoint.sh`
- `infra/scripts/local_repair_database.sh`
- `apps/api/apps/website_config/views.py`
- `apps/api/tests/production_tenant_hardening/test_tenant_api_isolation.py`
- `docs/production_p2_tenant_hardening/P2_TENANT_HARDENING_REPORT.md`
- `docs/production_p2_tenant_hardening/NEXT_PART_CONTEXT.md`

## Validation performed

```bash
cd apps/api
../../.venv/bin/python manage.py check --settings=config.settings.test
../../.venv/bin/python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Result:

```text
System check identified no issues.
No changes detected.
```

P2 hardening check:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 57 tests — OK
P2 tenant hardening checks passed.
```

Additional targeted regression checks:

```bash
cd apps/api
../../.venv/bin/python manage.py test tests.website_config --settings=config.settings.test --verbosity 1
../../.venv/bin/python manage.py test tests.accounts_rbac --settings=config.settings.test --verbosity 1
```

Result:

```text
website_config: Ran 45 tests — OK
accounts_rbac: Ran 10 tests — OK
```



### Part 3: disclosure, audit-filter, and media-path hardening

This part continued P2 after the localhost migration issue was separated from product work.

Completed:

- Hardened the public disclosure endpoint so it only exposes documents attached to the current public version when the underlying `FileAsset` belongs to the same institution and has `visibility="public"`.
- Preserved the correct behavior where an already published disclosure remains visible while a newer revision is under review.
- Added direct-ID regression coverage for disclosure items from another institution.
- Added regression coverage that a disclosure draft cannot attach another institution's file asset.
- Tightened document upload category parsing so a supplied category UUID/key must belong to the current institution; invalid or cross-tenant categories now return a validation error instead of silently uploading as uncategorized.
- Added media storage-path tests proving uploaded file paths are tenant-scoped and sanitized against path traversal filenames.
- Added audit-filter regression coverage proving `object_id` and `action` filters cannot reveal another institution's audit rows.

Files changed in Part 3:

- `apps/api/apps/disclosures/views.py`
- `apps/api/apps/documents/views.py`
- `apps/api/tests/production_tenant_hardening/test_tenant_api_isolation.py`
- `docs/production_p2_tenant_hardening/P2_TENANT_HARDENING_REPORT.md`
- `docs/production_p2_tenant_hardening/NEXT_PART_CONTEXT.md`

Validation performed in Part 3:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 64 tests — OK
P2 tenant hardening checks passed.
```

Additional disclosure/document/audit regression validation:

```bash
cd apps/api
../../.venv/bin/python manage.py test tests.disclosures tests.documents tests.audit_activity tests.production_tenant_hardening --settings=config.settings.test --verbosity 1
```

Result:

```text
Ran 56 tests — OK
```

## Honest limitations

- Docker itself is not available in this execution environment, so `docker compose config` and actual container startup could not be executed here.
- The full `tests` suite still exceeds the available execution timeout when run as one command. Relevant app groups and the P2 suite pass individually.
- P2 is stronger now, but not fully closed. Remaining tenant hardening should continue with disclosure document/public URL checks, audit-log filter hardening, and media path/storage assertions.

### Part 4: public launch-state and department-assignment hardening

This part continued P2 from the disclosure/media hardening checkpoint.

Completed:

- Added predictable public-site availability gates to slug-based public endpoints:
  - suspended/non-active institutions remain unavailable through public slug lookup;
  - institutions with `TenantSettings.public_site_enabled=False` return a controlled public 404;
  - institutions in `WebsiteConfig.maintenance_mode=True` return a controlled 503 maintenance response.
- Applied the same public availability gate to public disclosure output so disclosure pages do not remain publicly available while the institution website is disabled or under maintenance.
- Hardened public notice file output so `file_url` is returned only when the attached `FileAsset` is explicitly public. Published notices with tenant-private/restricted attachments no longer leak local media paths.
- Added object-level department assignment helpers for no-code sub-admins:
  - assigned department IDs are resolved from `SubAdminAccessProfile.department_assignments`;
  - Master Admin/platform/full-website roles remain unrestricted;
  - department-area sub-admins with no assigned departments see no department-owned records.
- Applied department assignment boundaries to:
  - departments;
  - programmes;
  - fee structures;
  - people/faculty/staff profiles.
- Department-scoped sub-admins cannot create new departments, cannot access unassigned department/programme/fee/person records by direct UUID, and cannot create programme/fee/person records under unassigned departments.
- Performed the generated P2 audit again. Remaining `REVIEW` rows are global/system models without direct tenant relation (`User`, `PaymentGateway`, `MembershipRole`, `PublicPageTemplateField`), not tenant-owned data tables missing `for_tenant()`.

Files changed in Part 4:

- `apps/api/apps/accounts/subadmin_access.py`
- `apps/api/apps/academics/views.py`
- `apps/api/apps/people/views.py`
- `apps/api/apps/public_site/views.py`
- `apps/api/apps/disclosures/views.py`
- `apps/api/tests/production_tenant_hardening/test_tenant_api_isolation.py`
- `docs/production_p2_tenant_hardening/P2_TENANT_HARDENING_REPORT.md`
- `docs/production_p2_tenant_hardening/NEXT_PART_CONTEXT.md`

Validation performed in Part 4:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 75 tests — OK
P2 tenant hardening checks passed.
```

Additional targeted validation:

```bash
cd apps/api
timeout 90 ../../.venv/bin/python manage.py test tests.public_site --settings=config.settings.test --verbosity 1
timeout 90 ../../.venv/bin/python manage.py test tests.disclosures --settings=config.settings.test --verbosity 1
timeout 90 ../../.venv/bin/python manage.py test tests.documents --settings=config.settings.test --verbosity 1
../../.venv/bin/python manage.py test tests.academic_master --settings=config.settings.test --verbosity 1
```

Results:

```text
public_site: Ran 4 tests — OK
disclosures: Ran 13 tests — OK
documents: Ran 14 tests — OK
academic_master: Ran 9 tests — OK
```

## P2 closeout assessment

P2 is now materially stronger and suitable to move to the next phase after user-side local testing. The major tenant-isolation paths now have regression coverage: direct-ID access, public slug lookup, document/category isolation, disclosure attachments and public output, audit filters, homepage/navigation/footer/quick-link cross-tenant relations, media path isolation, public launch-state controls, and department-scoped sub-admin object boundaries.

Remaining items are intentionally deferred to later production phases because they require product/infrastructure decisions rather than local-first P2 patches:

- custom-domain SSL/verification and full domain launch workflow belongs to P8;
- signed/private file URLs and cloud object storage belong to P7;
- broader identity/session hardening belongs to P3/P10;
- deeper database constraint expansion should be done only when a real missing invariant is found during P4/P5 feature work.
