#!/usr/bin/env bash
set -euo pipefail

# Part 05 removes stale route-group public pages that conflict with the newer
# /[tenantSlug] public site routes. Route groups do not change URL paths in Next.js.
rm -f 'apps/web/src/app/(public)/[tenant]/page.tsx'
rm -f 'apps/web/src/app/(public)/[tenant]/search/page.tsx'

# Remove now-empty directories when possible. Ignore failures when a directory
# contains local files created by a developer.
rmdir 'apps/web/src/app/(public)/[tenant]/search' 2>/dev/null || true
rmdir 'apps/web/src/app/(public)/[tenant]' 2>/dev/null || true
rmdir 'apps/web/src/app/(public)' 2>/dev/null || true

echo "Part 05 cleanup complete."
