#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../../apps/api"
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py audit_public_rendering --settings=config.settings.test --format json --fail-on-missing-route >/tmp/saas_public_rendering_inventory.json
python manage.py test tests.production_public_rendering tests.search --settings=config.settings.test
printf 'P5 public rendering and search checks passed.\n'
