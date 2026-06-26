#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../../apps/api"
python manage.py check --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}"
python manage.py makemigrations --check --dry-run --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}"
python manage.py test tests.production_security --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}" -v 2 --keepdb
python manage.py p10_security_privacy_check --source-only --pretty --fail-on-blockers --settings="${DJANGO_SETTINGS_MODULE:-config.settings.test}"
