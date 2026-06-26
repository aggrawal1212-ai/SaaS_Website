#!/usr/bin/env bash
set -euo pipefail
PYTHON_BIN="${PYTHON_BIN:-python}"
cd "$(dirname "$0")/../../apps/api"
"$PYTHON_BIN" - <<'PYCODE'
try:
    import openpyxl  # noqa: F401
except ModuleNotFoundError as exc:
    raise SystemExit("openpyxl is required for P4 XLSX import/export. Install dependencies with: cd apps/api && python -m pip install -r requirements/local.txt") from exc
PYCODE
"$PYTHON_BIN" manage.py check --settings=config.settings.test
"$PYTHON_BIN" manage.py makemigrations --check --dry-run --settings=config.settings.test
"$PYTHON_BIN" manage.py test tests.academic_master tests.production_import_export --settings=config.settings.test --verbosity 1
echo "P4 import/export checks passed."
