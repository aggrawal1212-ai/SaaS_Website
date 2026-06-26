#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../../apps/api"
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py audit_compliance_engine --settings=config.settings.test --format json >/tmp/saas_compliance_engine_inventory.json
python manage.py test tests.production_compliance_engine tests.disclosures tests.compliance_review --settings=config.settings.test
printf 'P6 compliance engine audit checks passed.\n'
