#!/usr/bin/env bash
set -euo pipefail

# Local-first bootstrap for a fresh Docker database.
# This script is intentionally explicit: it runs migrations, platform seed,
# and a read-only verification command. It does not run production deployment
# or provider setup.

SUPERUSER_EMAIL="${SUPERUSER_EMAIL:-admin@example.com}"
SUPERUSER_FULL_NAME="${SUPERUSER_FULL_NAME:-Platform Admin}"
INCLUDE_DEMO="${INCLUDE_DEMO:-0}"

if [ ! -f .env ]; then
  if [ -f .env.example ]; then
    cp .env.example .env
    echo "Created .env from .env.example"
  else
    echo ".env is missing and .env.example was not found" >&2
    exit 1
  fi
fi

docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup

if [ "$INCLUDE_DEMO" = "1" ]; then
  docker compose run --rm api python manage.py seed_local_acceptance
  docker compose run --rm api python manage.py verify_local_setup --include-demo
fi

echo ""
echo "Create the platform superuser when prompted. If it already exists, skip this step."
echo "Email: ${SUPERUSER_EMAIL}"
docker compose run --rm api python manage.py createsuperuser --email "${SUPERUSER_EMAIL}" --full_name "${SUPERUSER_FULL_NAME}" || true

docker compose up -d --build api web

echo ""
echo "Local services started."
echo "Frontend: http://localhost:3000"
echo "API:      http://localhost:8000"
echo "Login:    http://localhost:3000/auth/login"
