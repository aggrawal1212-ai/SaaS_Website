#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR/apps/web"

if [[ "${P12_E2E_SOURCE_ONLY:-0}" == "1" ]]; then
  test -f playwright.config.ts
  test -f e2e/public-site.smoke.spec.ts
  test -f e2e/onboarding.smoke.spec.ts
  test -f e2e/dashboard-authenticated.smoke.spec.ts
  test -f e2e/platform-admin.smoke.spec.ts
  test -f e2e/helpers/accessibility-smoke.ts
  test -f e2e/helpers/navigation.ts
  grep -q '"e2e"' package.json
  grep -q 'playwright.config.ts' tsconfig.json
  echo "P12 browser E2E source scaffolding is present."
  exit 0
fi

npm ci
npm run typecheck
npm run build

if [[ "${P12_INSTALL_PLAYWRIGHT_BROWSERS:-0}" == "1" ]]; then
  npm run e2e:install
fi

if [[ -z "${E2E_BASE_URL:-}" ]]; then
  export E2E_BASE_URL="http://127.0.0.1:3000"
fi

if [[ "${P12_E2E_PUBLIC_ONLY:-0}" == "1" ]]; then
  npm run e2e:public
else
  npm run e2e
fi
