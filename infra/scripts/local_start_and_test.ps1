<#
Local start/test helper for SaaS Website Builder.
Run from Windows PowerShell:
  cd D:\SaaS_Website
  powershell -ExecutionPolicy Bypass -File infra\scripts\local_start_and_test.ps1

Optional switches:
  -SkipE2E            Skip Playwright browser checks.
  -InstallPlaywright  Install Playwright Chromium before E2E.
  -FreshDatabase      Stop containers and remove volumes before running. Use only when you want a clean DB.
#>
param(
    [switch]$SkipE2E,
    [switch]$InstallPlaywright,
    [switch]$FreshDatabase
)

$ErrorActionPreference = "Stop"

function Run-Step {
    param([string]$Title, [scriptblock]$Command)
    Write-Host "`n=== $Title ===" -ForegroundColor Cyan
    & $Command
}

Run-Step "Project folder" { Get-Location }

if ($FreshDatabase) {
    Run-Step "Stop containers and remove volumes" { docker compose down -v }
}

Run-Step "Start database and Redis" { docker compose up -d --build db redis }
Run-Step "Apply migrations" { docker compose run --rm api python manage.py migrate }
Run-Step "Seed platform catalog" { docker compose run --rm api python manage.py seed_platform }
Run-Step "Verify local setup" { docker compose run --rm api python manage.py verify_local_setup }
Run-Step "Validate demo blueprints" { docker compose run --rm api python manage.py list_demo_blueprints --validate }
Run-Step "Audit sample websites" { docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps }
Run-Step "Prepare institution-type sample sites" { docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply }
Run-Step "Check local pilot readiness" { docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers }
Run-Step "Check hierarchy feature access" { docker compose run --rm api python manage.py check_hierarchy_feature_access --tenant sample-state-university --format markdown --fail-on-blockers }
Run-Step "Run targeted backend tests" { docker compose run --rm api python manage.py test tests.local_access.test_l8_hierarchy_feature_access tests.local_access.test_l8_sample_website_completeness tests.local_access.test_l8_subadmin_feature_aware_access tests.local_access.test_l8_runtime_object_scope --settings=config.settings.test -v 2 --keepdb }
Run-Step "Start API and web" { docker compose up -d --build api web }
Run-Step "Frontend typecheck" { docker compose run --rm web npm run typecheck }
Run-Step "Working-page copy audit" { docker compose run --rm web npm run audit:working-copy }
Run-Step "Dashboard route-scope audit" { docker compose run --rm web npm run audit:route-scope }
Run-Step "Dashboard access metadata audit" { docker compose run --rm web npm run audit:dashboard-access }
Run-Step "Editor completion audit" { docker compose run --rm web npm run audit:editor-completion }
Run-Step "Content manager completion audit" { docker compose run --rm web npm run audit:content-manager-completion }
Run-Step "Content manager E2E source audit" { docker compose run --rm web npm run audit:content-manager-e2e }
Run-Step "Playwright Docker browser audit" { docker compose run --rm web npm run audit:playwright-docker }

if (-not $SkipE2E) {
    if ($InstallPlaywright) {
        Run-Step "Install Playwright Chromium" { docker compose run --rm web npm run e2e:install }
    }
    Run-Step "Public final E2E smoke" { docker compose run --rm web npm run e2e:public-final }
    Run-Step "Dashboard E2E smoke" { docker compose run --rm web npm run e2e:dashboard }
    Run-Step "Content manager E2E smoke" { docker compose run --rm web npm run e2e:content-manager }
}

Run-Step "Container status" { docker compose ps }
Write-Host "`nLocal start/test sequence completed." -ForegroundColor Green
