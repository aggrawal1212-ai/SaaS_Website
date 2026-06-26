#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT/apps/api"

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.local_sqlite}"

echo "Using DJANGO_SETTINGS_MODULE=$DJANGO_SETTINGS_MODULE"
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py seed_local_acceptance
python manage.py smoke_local --skip-migrate --skip-seed
python manage.py test tests -v 1
