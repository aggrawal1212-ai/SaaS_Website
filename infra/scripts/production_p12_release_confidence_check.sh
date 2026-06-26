#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

: "${DJANGO_SETTINGS_MODULE:=config.settings.test}"
export DJANGO_SETTINGS_MODULE

cd apps/api
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"
python manage.py p12_release_confidence_check --suites-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"
python manage.py p12_release_confidence_check --e2e-only --pretty --settings="$DJANGO_SETTINGS_MODULE"
python manage.py p12_release_confidence_check --non-functional-only --pretty --settings="$DJANGO_SETTINGS_MODULE"
python manage.py p12_release_confidence_check --staging-smoke-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"
python manage.py p12_release_confidence_check --evidence-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"
