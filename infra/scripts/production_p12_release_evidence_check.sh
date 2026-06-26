#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

: "${DJANGO_SETTINGS_MODULE:=config.settings.test}"
export DJANGO_SETTINGS_MODULE

cd apps/api
python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"
python manage.py p12_release_confidence_check --evidence-only --pretty --fail-on-blockers --settings="$DJANGO_SETTINGS_MODULE"

if [ "${P12_RELEASE_EVIDENCE_GENERATE_BUNDLE:-0}" = "1" ]; then
  OUTPUT_DIR="${P12_RELEASE_EVIDENCE_OUTPUT_DIR:-../../artifacts/p12/release-evidence}"
  python manage.py p12_release_evidence_bundle \
    --output-dir "$OUTPUT_DIR" \
    --release-id "${DEPLOYMENT_RELEASE_ID:-local-release}" \
    --artifact-tag "${DEPLOYMENT_ARTIFACT_TAG:-local-artifact}" \
    --environment "${DEPLOYMENT_ENVIRONMENT:-local}" \
    --pretty \
    --settings="$DJANGO_SETTINGS_MODULE"
fi
