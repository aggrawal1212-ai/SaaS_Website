#!/usr/bin/env bash
set -euo pipefail

SETTINGS_MODULE=${DJANGO_SETTINGS_MODULE:-config.settings.local_sqlite}
TENANT_SLUG=${TENANT_SLUG:-}
cd "$(dirname "$0")/../../apps/api"

python manage.py check --settings="$SETTINGS_MODULE"
python manage.py makemigrations --check --dry-run --settings="$SETTINGS_MODULE"
python -m compileall -q apps config tests
python manage.py media_storage_health --settings="$SETTINGS_MODULE"
python manage.py media_provider_checklist --pretty --settings="$SETTINGS_MODULE"
python manage.py p7_media_closeout_check --pretty --settings="$SETTINGS_MODULE"

if [[ -n "$TENANT_SLUG" ]]; then
  python manage.py media_governance_sla --tenant "$TENANT_SLUG" --settings="$SETTINGS_MODULE"
  python manage.py export_media_audit_report --tenant "$TENANT_SLUG" --settings="$SETTINGS_MODULE" >/tmp/p7-media-audit-report.csv
  python manage.py p7_media_closeout_check --tenant "$TENANT_SLUG" --pretty --fail-on-blockers --settings="$SETTINGS_MODULE"
else
  echo "TENANT_SLUG not set; skipped tenant-specific SLA/audit/closeout blocker gate."
fi
