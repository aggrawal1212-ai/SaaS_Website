$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "../..")
Set-Location $Root

$RunBrowserSmoke = if ($env:RUN_BROWSER_SMOKE) { $env:RUN_BROWSER_SMOKE } else { "0" }
$InstallPlaywright = if ($env:INSTALL_PLAYWRIGHT) { $env:INSTALL_PLAYWRIGHT } else { "0" }
$TestSettings = if ($env:TEST_SETTINGS) { $env:TEST_SETTINGS } else { "config.settings.test" }

function Step($Message) {
    Write-Host ""
    Write-Host "[L7 local pilot readiness] $Message"
}

Step "Starting database and Redis"
docker compose up -d --build db redis

Step "Applying migrations and platform seed"
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup

Step "Validating demo blueprints and preparing institution-type sample sites"
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply

Step "Checking local pilot readiness"
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers

Step "Running backend checks and targeted L6/L7 tests"
docker compose run --rm api python manage.py check --settings=$TestSettings
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=$TestSettings
docker compose run --rm api python manage.py test `
  tests.local_access.test_l6_institution_feature_access `
  tests.local_access.test_l6_demo_blueprints `
  tests.local_access.test_l6_demo_blueprint_generator `
  tests.local_access.test_l6_setup_wizard_sample_choice `
  tests.local_access.test_l6_sample_guidance `
  tests.local_access.test_l6_institution_type_sample_sites `
  tests.local_access.test_l7_local_pilot_readiness `
  --settings=$TestSettings -v 2 --keepdb

Step "Starting API and web containers"
docker compose up -d --build api web
docker compose ps

Step "Running frontend typecheck"
docker compose run --rm web npm run typecheck

if ($RunBrowserSmoke -eq "1") {
    if ($InstallPlaywright -eq "1") {
        Step "Installing Playwright Chromium browser"
        docker compose run --rm web npm run e2e:install
    }
    Step "Running public and sample-site browser smoke"
    docker compose run --rm web npm run e2e:public-site
    docker compose run --rm web npm run e2e:sample-sites
} else {
    Step "Skipping browser smoke. Re-run with RUN_BROWSER_SMOKE=1 to execute Playwright checks."
}

Write-Host ""
Write-Host "L7 local pilot-readiness sequence finished."
Write-Host "Manual checks: onboarding with access code, Start Website sample path, sample review guidance, and public sample tenants."
