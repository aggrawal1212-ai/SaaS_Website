#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

if [[ "${P12_STAGING_SMOKE_SOURCE_ONLY:-1}" == "1" ]]; then
  test -f P12_PART3_STAGING_SMOKE_CONTEXT.md
  test -f docs/STAGING_SMOKE_DATA_AND_E2E_RUNNER.md
  test -f infra/scripts/local_e2e_smoke.sh
  test -f apps/api/apps/core/staging_smoke.py
  test -f apps/api/apps/core/management/commands/seed_staging_smoke_data.py
  test -f apps/api/fixtures/staging_smoke/manifest.json
  grep -q 'seed_staging_smoke_data' infra/scripts/local_e2e_smoke.sh
  grep -q 'E2E_SKIP_WEB_SERVER=1' infra/scripts/local_e2e_smoke.sh
  grep -q 'actions/upload-artifact' .github/workflows/ci.yml
  echo "P12 staging smoke source scaffolding is present."
  exit 0
fi

: "${DJANGO_SETTINGS_MODULE:=config.settings.test}"
export DJANGO_SETTINGS_MODULE
cd "$ROOT_DIR/apps/api"
python manage.py p12_release_confidence_check --staging-smoke-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"
