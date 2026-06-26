#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR/apps/api"

SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.test}"

python manage.py check --settings="$SETTINGS_MODULE"
python manage.py p11_deployment_check --source-only --pretty --fail-on-blockers --settings="$SETTINGS_MODULE"
python manage.py p11_deployment_check --environment-only --pretty --settings="$SETTINGS_MODULE"
