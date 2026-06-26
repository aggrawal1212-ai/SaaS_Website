#!/usr/bin/env bash
set -euo pipefail

SETTINGS_MODULE=${DJANGO_SETTINGS_MODULE:-config.settings.local_sqlite}
TENANT_SLUG=${TENANT_SLUG:-}
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT/apps/api"

python manage.py check --settings="$SETTINGS_MODULE"
python manage.py makemigrations --check --dry-run --settings="$SETTINGS_MODULE"
python -m compileall -q apps config tests
python manage.py p8_launch_closeout_check --skip-tenant-data --pretty --fail-on-blockers --settings="$SETTINGS_MODULE"

if [[ -n "$TENANT_SLUG" ]]; then
  python manage.py p8_launch_closeout_check --tenant "$TENANT_SLUG" --pretty --fail-on-blockers --settings="$SETTINGS_MODULE"
else
  python manage.py p8_launch_closeout_check --pretty --settings="$SETTINGS_MODULE" >/tmp/p8-launch-closeout.json
  echo "TENANT_SLUG not set; wrote all-active-tenant P8 report to /tmp/p8-launch-closeout.json without enforcing tenant blockers."
fi
