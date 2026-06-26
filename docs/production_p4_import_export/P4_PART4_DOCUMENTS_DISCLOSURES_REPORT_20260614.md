# P4 Part 4 — Documents and Disclosures Import/Export Foundation

Date: 2026-06-14  
Project: SaaS_Website / HEI SaaS Platform

## Scope implemented

This part extends the existing master-data XLSX workflow with document and disclosure foundations while keeping the change bounded to backend import/export services and tests.

Added XLSX sheets:

- `Document Categories`
- `Documents`
- `Disclosure Items`
- `Disclosure Attachments`

The sheets are now included in sample workbook generation and tenant export workbook generation.

## Import behavior

The XLSX import/preview pipeline can now:

- create or update tenant-owned `DocumentCategory` records;
- create or update tenant-owned `FileAsset` metadata records without binary file upload through Excel;
- update tenant disclosure items and draft disclosure versions by global disclosure code;
- map tenant-owned documents to disclosure draft versions through `Disclosure Attachments`;
- preserve disclosure publication workflow boundaries by never publishing disclosure items directly through XLSX import.

## Security and tenant isolation behavior

Implemented safeguards:

- file assets are resolved only inside the active tenant;
- direct `File Asset ID` values from another tenant fail validation;
- attachment rows cannot map another tenant's document to the current tenant's disclosure item;
- disclosure item codes must exist in the system disclosure catalogue;
- disclosure import creates draft content only; public publication remains controlled by the disclosure workflow;
- document export does not include public/private URLs or signed URLs.

## Validation coverage added

New tests cover:

- sample workbook includes document/disclosure sheets;
- valid XLSX import creates document category, document metadata, disclosure draft content, and disclosure-document mapping;
- export includes document categories, documents, disclosure items, and disclosure attachments;
- invalid category, visibility, and disclosure references are rejected during preview;
- cross-tenant file asset attachment is rejected.

## Migration notes

No database migration was added in this part. The implementation uses existing models:

- `documents.DocumentCategory`
- `documents.FileAsset`
- `disclosures.TenantDisclosureItem`
- `disclosures.TenantDisclosureVersion`
- `disclosures.TenantDisclosureDocument`

Import counters for document/disclosure rows are included in the import result and saved batch `report` JSON. They are not added as database columns to `MasterDataImportBatch` in this part.

## Validation run

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
cd <project-root>
PYTHON_BIN=$PWD/.venv/bin/python make production-p4-import-check
```

Result: 29 tests passed.

Direct P3 equivalent passed because the Make target has a test-discovery issue with the current source layout:

```bash
cd apps/api
python manage.py test \
  tests.production_auth.test_auth_hardening \
  tests.production_auth.test_subadmin_object_permission_closeout \
  tests.accounts_rbac \
  tests.production_tenant_hardening.test_tenant_api_isolation \
  --settings=config.settings.test --verbosity 1
```

Result: 71 tests passed.

Direct P2 tenant hardening suite passed:

```bash
cd apps/api
python manage.py test tests.production_tenant_hardening.test_tenant_api_isolation --settings=config.settings.test --verbosity 1
```

Result: 33 tests passed.

Known validation script issue preserved from baseline:

- `make production-p2-tenant-hardening-check` references `infra/scripts/production_p2_tenant_hardening_check.sh`, which is not present in the uploaded source.
- `make production-p3-auth-check` runs checks successfully, then fails in test discovery because `tests.production_tenant_hardening` is a namespace-style directory without package discovery metadata in this sandbox. The explicit equivalent test command passes.
