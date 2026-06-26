#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-${ROOT_DIR}/.venv/bin/python}"
if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="python"
fi

cd "${ROOT_DIR}/apps/api"

${PYTHON_BIN} manage.py check --settings=config.settings.test
${PYTHON_BIN} manage.py makemigrations --check --dry-run --settings=config.settings.test
${PYTHON_BIN} manage.py test \
  tests.production_auth \
  tests.accounts_rbac \
  tests.production_tenant_hardening \
  --settings=config.settings.test \
  --verbosity 1

echo "P3 authentication and RBAC checks passed."
