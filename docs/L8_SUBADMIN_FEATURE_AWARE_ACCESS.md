# L8 Part 5 — Sub-admin feature-aware access assignment

This slice corrects the sub-admin layer so institution master admins can assign sub-admins only inside the website-builder surfaces enabled by the platform superuser.

## Hierarchy enforced

1. Platform superuser selects institution category/subtype.
2. Platform superuser selects optional website-builder features for that institution.
3. Platform superuser assigns or updates the institution access code.
4. Institution master admin logs in and sees the enabled feature surface.
5. Institution master admin creates sub-admins only for enabled website-builder areas and assignable pages.

## Feature-aware behaviour

The sub-admin catalog is now tenant-specific. It returns:

- the current institution subtype;
- selected platform feature codes;
- allowed sub-admin templates;
- allowed sub-admin areas;
- disabled areas with the platform feature required to unlock them.

Optional areas are not returned as assignable unless their platform feature is selected:

- `admissions_information` requires `ADMISSIONS` and remains public-information-only;
- `compliance` requires `ACCREDITATION`;
- `communication_gateway` requires `COMMUNICATION_GATEWAY`.

## Page assignment filtering

Selected-page assignment now rejects pages tied to disabled platform features:

- `admission_page`, admission/prospectus slugs require `ADMISSIONS`;
- `iqac_page`, `naac_page`, `nirf_page`, and IQAC/NAAC/NIRF/AQAR/accreditation slugs require `ACCREDITATION`.

The frontend filters these pages before display, and the backend revalidates them on create/update.

## Permission safety

The no-code sub-admin layer still never grants:

- platform access;
- user/role management;
- full admission workflow permissions;
- payments;
- exam management;
- ERP or workflow permissions.

Publishing permissions are feature-aware: compliance publishing is not added unless accreditation is enabled.

## Local commands

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
```

Run with the hierarchy and sample checks:

```cmd
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access --settings=config.settings.test -v 2 --keepdb
```
