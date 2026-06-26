#!/usr/bin/env bash
set -euo pipefail

SETTINGS_MODULE=${DJANGO_SETTINGS_MODULE:-config.settings.local_sqlite}
cd "$(dirname "$0")/../../apps/api"

python manage.py check --settings="$SETTINGS_MODULE"
python manage.py makemigrations --check --dry-run --settings="$SETTINGS_MODULE"
python manage.py media_storage_health --settings="$SETTINGS_MODULE"
python manage.py process_media_jobs --limit 5 --settings="$SETTINGS_MODULE"
python manage.py purge_archived_media --limit 5 --settings="$SETTINGS_MODULE"
python manage.py process_cdn_invalidations --limit 5 --settings="$SETTINGS_MODULE"
python manage.py apply_media_storage_lifecycle --settings="$SETTINGS_MODULE"
python manage.py emit_media_billing_events --snapshot --limit 5 --settings="$SETTINGS_MODULE"
python manage.py media_provider_checklist --pretty --settings="$SETTINGS_MODULE"
python manage.py send_document_review_reminders --dry-run --settings="$SETTINGS_MODULE"
python manage.py deliver_media_audit_reports --dry-run --settings="$SETTINGS_MODULE"
# Replace "your-tenant-slug" with a real tenant slug for tenant-specific SLA checks.
# python manage.py media_governance_sla --tenant your-tenant-slug --settings="$SETTINGS_MODULE"
python manage.py p7_media_closeout_check --pretty --settings="$SETTINGS_MODULE"
# Optional final tenant gate:
# TENANT_SLUG=your-tenant-slug ../../infra/scripts/production_p7_closeout_check.sh
