#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

echo "Applying Django migrations to the local Docker database..."
docker compose run --rm api python manage.py migrate --noinput

echo "Seeding/refreshing the platform permission catalog..."
docker compose run --rm api python manage.py seed_platform

echo "Local database repair complete. Restart with: docker compose up -d --build"
