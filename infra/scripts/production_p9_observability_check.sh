#!/usr/bin/env bash
set -euo pipefail

SETTINGS_MODULE=${DJANGO_SETTINGS_MODULE:-config.settings.local_sqlite}
TENANT_SLUG=${TENANT_SLUG:-}
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT/apps/api"

python manage.py check --settings="$SETTINGS_MODULE"
python manage.py makemigrations --check --dry-run --settings="$SETTINGS_MODULE"
python -m compileall -q apps config tests
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings="$SETTINGS_MODULE"

if [[ -n "$TENANT_SLUG" ]]; then
  python manage.py p9_observability_check --tenant "$TENANT_SLUG" --pretty --fail-on-blockers --settings="$SETTINGS_MODULE"
else
  echo "TENANT_SLUG not set; source observability readiness passed. Set TENANT_SLUG=demo to include tenant health."
fi
