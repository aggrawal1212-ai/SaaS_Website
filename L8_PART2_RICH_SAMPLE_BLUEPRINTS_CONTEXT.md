# L8 Part 2 — Rich sample website blueprints context

Date: 2026-06-18
Project: SaaS_Website
Source of truth used: `saas_website_source_20260618_l8_part1_hierarchy_access_hardening.zip`

## Purpose

User clarified that the hierarchy and sample websites still need more work. L8 Part 1 hardened the feature hierarchy. L8 Part 2 focuses on richer complete sample websites so an institute admin can log in, see a realistic pre-filled website for their institution type, and then choose to edit the sample or create their own.

## Important scope rules preserved

- Platform superuser chooses institution type, selected website-builder features and institution access code.
- Institution admin must not receive access to all features by default.
- `ADMISSIONS` remains informational website content only.
- No applicant accounts, admission processing, merit list, verification, payments or counselling.
- No Student ERP, Faculty ERP, LMS, Hostel, Library transaction management, Exam Management, Attendance, Placement workflow, Alumni portal, Grievance workflow, Inventory or Payments.
- Sample content is fictional, not copied from IIT/DU/Kanpur/autonomous college websites.
- Real institution websites are treated only as information-architecture references.

## Implemented in this part

### New institution type

Added `research_institute` as a first-class institution type for IIT-like / national research-institute demonstrations.

Files affected:

- `apps/api/apps/tenants/models.py`
- `apps/api/apps/tenants/migrations/0007_add_research_institute_type.py`
- `apps/api/apps/modules/access_profiles.py`
- `apps/api/apps/website_config/sample_sites.py`
- `apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx`

### New sample blueprint

Added:

- `research_institute_complete_demo`
- local sample tenant: `sample-research-institute`

### Blueprint content depth

Every blueprint now has richer content:

- at least 15 public pages;
- 8 notices;
- 12 document placeholders;
- 3 gallery albums;
- 12 sample image placeholders;
- 8 contact directory entries;
- 8 disclosure examples;
- richer homepage sections;
- richer quick links;
- 4 footer columns and 19 footer links.

Research-oriented blueprints include additional pages for:

- Research and Innovation;
- Central Facilities and Laboratories;
- Innovation, Incubation and Start-up Support;
- MoUs and Collaborations.

Common HEI pages added or strengthened:

- Governance Bodies and Committees;
- Programmes and Courses;
- Academic Calendar and Syllabus;
- Student Support and Public Services;
- Library and Learning Resources as public information only;
- Downloads and Public Forms.

### Disclosure generation

Expanded disclosure code mapping in `apps/api/apps/website_config/demo_blueprint_generator.py` to support the additional disclosure examples where the UGC checklist supports them.

### Frontend / smoke updates

- Platform onboarding UI now includes `Research institute` in the institution type dropdown.
- Research institute defaults to the research-oriented preset.
- Sample-site E2E slug list includes `sample-research-institute`.
- Pilot walkthrough route sheet includes the research institute sample route.

### Docs updated

- `docs/DEMO_WEBSITE_BLUEPRINT_CATALOG.md`
- `docs/HEI_SAAS_HIERARCHY_AND_SAMPLE_SITE_PLAN.md`
- `docs/INSTITUTION_TYPE_SAMPLE_ACCEPTANCE_SMOKE.md`
- `docs/L6_LOCAL_CLOSEOUT_AND_HANDOFF.md`
- `docs/L7_LOCAL_PILOT_READINESS.md`
- `docs/LOCAL_PILOT_WALKTHROUGH_PACKAGE.md`
- `docs/LOCAL_TESTING_GUIDE.md`
- `docs/L8_RICH_SAMPLE_WEBSITES.md`

## Changed files

```text
apps/api/apps/modules/access_profiles.py
apps/api/apps/tenants/migrations/0007_add_research_institute_type.py
apps/api/apps/tenants/models.py
apps/api/apps/website_config/demo_blueprint_generator.py
apps/api/apps/website_config/demo_blueprints.py
apps/api/apps/website_config/sample_sites.py
apps/api/tests/local_access/test_l6_demo_blueprints.py
apps/api/tests/local_access/test_l6_institution_type_sample_sites.py
apps/web/e2e/helpers/navigation.ts
apps/web/src/app/dashboard/platform/tenants/platform-tenant-onboarding-client.tsx
apps/web/src/lib/pilot-walkthrough.ts
docs/DEMO_WEBSITE_BLUEPRINT_CATALOG.md
docs/HEI_SAAS_HIERARCHY_AND_SAMPLE_SITE_PLAN.md
docs/INSTITUTION_TYPE_SAMPLE_ACCEPTANCE_SMOKE.md
docs/L6_LOCAL_CLOSEOUT_AND_HANDOFF.md
docs/L7_LOCAL_PILOT_READINESS.md
docs/L8_RICH_SAMPLE_WEBSITES.md
docs/LOCAL_PILOT_WALKTHROUGH_PACKAGE.md
docs/LOCAL_TESTING_GUIDE.md
```

## Validation performed in sandbox

```cmd
python3 -m py_compile apps/api/apps/website_config/demo_blueprints.py apps/api/apps/website_config/demo_blueprint_generator.py apps/api/apps/website_config/sample_sites.py apps/api/apps/modules/access_profiles.py apps/api/apps/tenants/models.py apps/api/apps/tenants/migrations/0007_add_research_institute_type.py apps/api/tests/local_access/test_l6_demo_blueprints.py apps/api/tests/local_access/test_l6_institution_type_sample_sites.py
```

```cmd
PYTHONPATH=apps/api python3 - <<'PY'
from apps.website_config.demo_blueprints import validate_demo_blueprint_catalog, demo_blueprint_catalog_payload
from apps.modules.access_profiles import institution_feature_profile_payload
assert validate_demo_blueprint_catalog()==[]
payload=demo_blueprint_catalog_payload()
assert len(payload)==8
assert institution_feature_profile_payload()['research_institute']['recommended_demo_template']=='research_institute_complete_demo'
for row in payload:
    c=row['counts']
    assert c['pages']>=15 and c['documents']>=12 and c['gallery_images']>=12 and c['contact_entries']>=8 and c['disclosure_examples']>=8, row
print('blueprints validated', len(payload))
PY
```

```cmd
cd apps/web && ./node_modules/.bin/tsc --noEmit --pretty false
cd apps/web && npm run e2e:sample-sites -- --list
cd apps/web && npm run e2e:dashboard -- --list
```

## Not run in sandbox

- Django manage.py checks/tests — Django is not installed in the sandbox runtime.
- Docker local acceptance — Docker is unavailable in the sandbox.
- Actual Playwright browser execution against running services — requires local services.

## Local commands to run next

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
```

Sample route to inspect:

```text
http://localhost:3000/sample-research-institute
```

Targeted backend tests:

```cmd
docker compose run --rm api python manage.py test tests.local_access.test_l6_demo_blueprints tests.local_access.test_l6_institution_type_sample_sites --settings=config.settings.test -v 2 --keepdb
```

Browser smoke:

```cmd
docker compose run --rm web npm run e2e:sample-sites
```

## Recommended next phase

L8 Part 3 — tenant admin feature-surface dashboard and sub-admin access planning.

Focus:

- Institution admin sees exactly what superuser enabled.
- Hidden/disabled features are visible as locked/not granted, not silently missing.
- Institution admin gets a clear path to create sub-admins for selected website areas only.
- Sub-admin templates remain page/content scoped and do not expose full ERP/workflow modules.
