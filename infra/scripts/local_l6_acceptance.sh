#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

RUN_BROWSER_SMOKE="${RUN_BROWSER_SMOKE:-0}"
INSTALL_PLAYWRIGHT="${INSTALL_PLAYWRIGHT:-0}"
SKIP_SAMPLE_APPLY="${SKIP_SAMPLE_APPLY:-0}"
TEST_SETTINGS="${TEST_SETTINGS:-config.settings.test}"

log() {
  printf '\n[L6 local acceptance] %s\n' "$1"
}

log "Starting database and Redis"
docker compose up -d --build db redis

log "Applying migrations and local platform seed"
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup

log "Validating demo blueprint catalog"
docker compose run --rm api python manage.py list_demo_blueprints --validate

log "Previewing institution-type sample sites"
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --format json

if [[ "$SKIP_SAMPLE_APPLY" != "1" ]]; then
  log "Generating institution-type sample sites"
  docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply
else
  log "Skipping sample-site generation because SKIP_SAMPLE_APPLY=1"
fi

log "Running backend system checks and targeted L6 tests"
docker compose run --rm api python manage.py check --settings="$TEST_SETTINGS"
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings="$TEST_SETTINGS"
docker compose run --rm api python manage.py test \
  tests.local_access.test_l6_institution_feature_access \
  tests.local_access.test_l6_demo_blueprints \
  tests.local_access.test_l6_demo_blueprint_generator \
  tests.local_access.test_l6_setup_wizard_sample_choice \
  tests.local_access.test_l6_sample_guidance \
  tests.local_access.test_l6_institution_type_sample_sites \
  --settings="$TEST_SETTINGS" -v 2 --keepdb

log "Starting API and web containers"
docker compose up -d --build api web

docker compose ps

log "Running frontend typecheck"
docker compose run --rm web npm run typecheck

if [[ "$RUN_BROWSER_SMOKE" == "1" ]]; then
  if [[ "$INSTALL_PLAYWRIGHT" == "1" ]]; then
    log "Installing Playwright Chromium browser"
    docker compose run --rm web npm run e2e:install
  fi
  log "Running public-site and institution-type sample-site browser smoke"
  docker compose run --rm web npm run e2e:public-site
  docker compose run --rm web npm run e2e:sample-sites
else
  log "Skipping browser smoke. Re-run with RUN_BROWSER_SMOKE=1 to execute Playwright checks."
fi

cat <<'SUMMARY'

L6 local acceptance command sequence finished.

Recommended manual checks:
- Platform super admin onboarding with institution type, selected features and institution access code.
- Tenant master-admin login with email, password and institution access code.
- Start Website: “Edit a complete sample website”.
- Start Website: “Create my own website”.
- Dashboard sample-content guidance and “Mark reviewed” actions.
- Public routes for sample-state-university and sample-college.

SUMMARY
