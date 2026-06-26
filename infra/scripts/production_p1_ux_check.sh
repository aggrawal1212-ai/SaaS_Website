#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR/apps/web"

if [ ! -d node_modules ]; then
  npm ci --no-audit --no-fund
fi

npx tsc --noEmit

if grep -R --line-number '/dashboard/website/media' src/app src/components >/tmp/p1_media_route_check.txt; then
  cat /tmp/p1_media_route_check.txt
  echo "Broken legacy media route found. Use /dashboard/media." >&2
  exit 1
fi

echo "P1 UX frontend checks passed."
