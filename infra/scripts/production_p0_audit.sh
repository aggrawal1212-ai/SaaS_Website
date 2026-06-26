#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."
cd apps/api
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py check
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py makemigrations --check --dry-run
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py production_audit --stdout-summary
