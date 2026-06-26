#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."
cd apps/api
DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py local_mvp_report "$@"
