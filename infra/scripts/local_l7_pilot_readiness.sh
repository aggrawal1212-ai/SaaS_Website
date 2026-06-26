#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

RUN_BROWSER_SMOKE="${RUN_BROWSER_SMOKE:-0}"
INSTALL_PLAYWRIGHT="${INSTALL_PLAYWRIGHT:-0}"
TEST_SETTINGS="${TEST_SETTINGS:-config.settings.test}"

log() {
  printf '\n[L7 local pilot readiness] %s\n' "$1"
}

log "Starting database and Redis"
docker compose up -d --build db redis

log "Applying migrations and platform seed"
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup

log "Validating demo blueprints and preparing institution-type sample sites"
docker compose run --rm api python manage.py list_demo_blueprints --validate
docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply

log "Checking local pilot readiness"
docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers

log "Running backend checks and targeted L6/L7 tests"
docker compose run --rm api python manage.py check --settings="$TEST_SETTINGS"
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings="$TEST_SETTINGS"
docker compose run --rm api python manage.py test \
  tests.local_access.test_l6_institution_feature_access \
  tests.local_access.test_l6_demo_blueprints \
  tests.local_access.test_l6_demo_blueprint_generator \
  tests.local_access.test_l6_setup_wizard_sample_choice \
  tests.local_access.test_l6_sample_guidance \
  tests.local_access.test_l6_institution_type_sample_sites \
  tests.local_access.test_l7_local_pilot_readiness \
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
  log "Running public and sample-site browser smoke"
  docker compose run --rm web npm run e2e:public-site
  docker compose run --rm web npm run e2e:sample-sites
else
  log "Skipping browser smoke. Re-run with RUN_BROWSER_SMOKE=1 to execute Playwright checks."
fi

cat <<'SUMMARY'

L7 local pilot-readiness sequence finished.

Manual pilot walkthrough:
- Platform super admin creates institution with institution type, selected features and access code.
- Tenant master admin logs in with email/password/access code.
- Start Website: apply complete sample website.
- Show sample-content guidance and mark reviewed.
- Visit sample-state-university, sample-private-university, sample-college and sample-general-hei public routes.

SUMMARY
