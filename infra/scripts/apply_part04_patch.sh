#!/usr/bin/env bash
set -euo pipefail

# Run this from the project root after extracting the Part 04 patch ZIP.
# Next.js route groups are URL-neutral. The old file below resolves to the
# same /dashboard route as apps/web/src/app/dashboard/page.tsx and must be
# removed to avoid a duplicate route conflict during frontend build/dev.
rm -f "apps/web/src/app/(dashboard)/dashboard/page.tsx"

# Remove empty route-group directories if possible. Failure is harmless.
rmdir "apps/web/src/app/(dashboard)/dashboard" 2>/dev/null || true
rmdir "apps/web/src/app/(dashboard)" 2>/dev/null || true

echo "Part 04 cleanup complete."
