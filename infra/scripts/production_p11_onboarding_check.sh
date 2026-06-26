#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

: "${DJANGO_SETTINGS_MODULE:=config.settings.test}"
export DJANGO_SETTINGS_MODULE

cd apps/api
python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers
