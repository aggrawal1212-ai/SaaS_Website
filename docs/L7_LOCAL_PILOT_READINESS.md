# L7 Local Pilot Readiness

Date: 2026-06-17
Track: L7 — final local product polish and pilot-readiness documentation cleanup
Status: local-first readiness package

## 1. Scope

L7 keeps the project as an HEI SaaS Website Builder. It does not resume deployment/provider/P13 work and does not add ERP scope.

Admissions remains informational only: admission links, dates, notices, brochures/documents and contact information. There is no applicant account, merit list, verification workflow, payment workflow, counselling workflow or admission ERP.

## 2. New read-only pilot-readiness report

Run the local report after migrations and sample-site generation:

```cmd
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown
```

JSON output:

```cmd
docker compose run --rm api python manage.py check_local_pilot_readiness --format json
```

Fail if critical blockers remain:

```cmd
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
```

The report checks:

- demo blueprint catalog validity;
- institution-type feature profile coverage;
- sample-site to blueprint mapping;
- presence of all supported institution-type sample tenants;
- active tenant/public-site status;
- matching blueprint metadata;
- core page depth including About and Admissions;
- homepage, notice, gallery and contact content depth;
- sample marker status as guidance, not as an ERP workflow.

The report is read-only. It does not create tenants, apply blueprints or mutate any content.

## 3. Consolidated L7 command

Git Bash/WSL/Linux/macOS:

```bash
bash infra/scripts/local_l7_pilot_readiness.sh
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l7_pilot_readiness.ps1
```

Make target:

```bash
make local-l7-pilot-readiness
```

With browser smoke:

```bash
RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l7_pilot_readiness.sh
```

If Playwright browser binaries are missing:

```bash
INSTALL_PLAYWRIGHT=1 RUN_BROWSER_SMOKE=1 bash infra/scripts/local_l7_pilot_readiness.sh
```

PowerShell equivalent:

```powershell
$env:RUN_BROWSER_SMOKE="1"
$env:INSTALL_PLAYWRIGHT="1"
powershell -ExecutionPolicy Bypass -File infra/scripts/local_l7_pilot_readiness.ps1
```

## 4. Pilot demonstration path

Use this order while presenting the product locally:

1. Platform super admin logs in.
2. Platform super admin creates an institution.
3. Platform super admin selects institution type.
4. Platform super admin selects allowed website-builder features.
5. Platform super admin sets an institution access code.
6. Tenant master admin logs in with email, password and access code.
7. Tenant master admin opens Start Website.
8. Tenant master admin chooses **Edit a complete sample website**.
9. Tenant master admin previews/applies the recommended blueprint.
10. Dashboard shows sample-content guidance.
11. Tenant admin edits or marks reviewed sample groups.
12. Public website routes are opened for homepage, pages, notices, documents, gallery, admissions, contact, disclosures, search, robots.txt and sitemap.xml.
13. Platform/demo presenter opens institution-type sample tenants to show different HEI variants.

## 5. Institution-type sample tenants

After running:

```cmd
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
```

open:

```text
http://localhost:3000/sample-research-institute
sample-state-university
http://localhost:3000/sample-private-university
http://localhost:3000/sample-deemed-university
http://localhost:3000/sample-autonomous-college
http://localhost:3000/sample-affiliated-college
http://localhost:3000/sample-college
http://localhost:3000/sample-general-hei
```

For each tenant, verify:

```text
/{tenantSlug}
/{tenantSlug}/pages
/{tenantSlug}/admissions
/{tenantSlug}/notices
/{tenantSlug}/documents
/{tenantSlug}/gallery
/{tenantSlug}/contact
/{tenantSlug}/disclosures
/{tenantSlug}/search?q=admissions
/{tenantSlug}/robots.txt
/{tenantSlug}/sitemap.xml
```

## 6. What must remain out of scope

Do not build or expand these in L7:

- full admission workflow;
- applicant accounts;
- merit list;
- verification;
- payment;
- counselling;
- Student ERP;
- Faculty ERP;
- LMS;
- Hostel;
- Library;
- Exam Management;
- Attendance;
- Placement;
- Alumni;
- Grievance;
- Inventory;
- deployment/provider/P13 work.

## 7. Next phase

After the L7 local pilot readiness commands pass on the laptop, the next sensible step is a user-driven manual review of the local product. Do not resume production/deployment work until the user has tested platform onboarding, master-admin login, Start Website sample path and public sample sites locally.
