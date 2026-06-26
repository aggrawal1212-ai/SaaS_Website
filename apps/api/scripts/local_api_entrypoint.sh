#!/usr/bin/env sh
set -eu

# Local/Docker bootstrap guard.
# The dashboard calls tenant-owned APIs immediately after login. If an existing
# local PostgreSQL volume is older than the current source, Django will query
# model columns before they exist unless migrations have been applied. Running
# migrations here keeps localhost testing aligned with the checked-out code.
python manage.py migrate --noinput
if [ "${LOCAL_AUTO_SEED_ACCEPTANCE:-0}" = "1" ]; then
  python manage.py seed_local_acceptance
fi
exec python manage.py runserver 0.0.0.0:8000
