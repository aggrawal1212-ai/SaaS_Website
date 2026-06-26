#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR/apps/api"

python manage.py check --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}"
python manage.py p10_production_closeout_check --source-only --pretty --fail-on-blockers --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}"
python manage.py p10_production_closeout_check --environment-only --pretty --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}"
