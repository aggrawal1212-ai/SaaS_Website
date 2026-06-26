#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

# Compatibility repair for the earlier Part 15 ZIP. That archive contained
# a top-level hei_part15_patch/ directory. If a developer extracted it directly
# at project root, the real files may still be nested there instead of applied.
if [ -d "hei_part15_patch/apps" ]; then
  echo "Applying nested Part 15 compatibility files from hei_part15_patch/..."
  if command -v rsync >/dev/null 2>&1; then
    rsync -a hei_part15_patch/ ./
  else
    cp -R hei_part15_patch/. ./
  fi
  rm -rf hei_part15_patch
fi

# Keep the known route-group cleanup idempotent for local trees assembled from patches.
rm -f 'apps/web/src/app/(dashboard)/dashboard/page.tsx'
rm -rf 'apps/web/src/app/(public)/[tenant]'

echo "Part 17 compatibility cleanup complete."
