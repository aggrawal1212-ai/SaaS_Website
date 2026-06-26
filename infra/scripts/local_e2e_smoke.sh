#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
API_DIR="$ROOT_DIR/apps/api"
WEB_DIR="$ROOT_DIR/apps/web"
ARTIFACT_DIR="${P12_E2E_ARTIFACT_DIR:-$ROOT_DIR/artifacts/p12}"
API_HOST="${P12_E2E_API_HOST:-127.0.0.1}"
API_PORT="${P12_E2E_API_PORT:-8000}"
WEB_HOST="${P12_E2E_WEB_HOST:-127.0.0.1}"
WEB_PORT="${P12_E2E_WEB_PORT:-3000}"
API_URL="http://${API_HOST}:${API_PORT}"
WEB_URL="http://${WEB_HOST}:${WEB_PORT}"
TENANT_SLUG="${E2E_PUBLIC_TENANT_SLUG:-demo}"
SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.local_sqlite}"
API_PID=""
WEB_PID=""

cleanup() {
  if [[ -n "$WEB_PID" ]] && kill -0 "$WEB_PID" >/dev/null 2>&1; then
    kill "$WEB_PID" >/dev/null 2>&1 || true
  fi
  if [[ -n "$API_PID" ]] && kill -0 "$API_PID" >/dev/null 2>&1; then
    kill "$API_PID" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT INT TERM

wait_for_url() {
  local url="$1"
  local label="$2"
  local deadline=$((SECONDS + ${P12_E2E_STARTUP_TIMEOUT:-90}))
  until curl -fsS "$url" >/dev/null 2>&1; do
    if (( SECONDS >= deadline )); then
      echo "Timed out waiting for $label at $url" >&2
      return 1
    fi
    sleep 2
  done
}

mkdir -p "$ARTIFACT_DIR"

cd "$API_DIR"
export DJANGO_SETTINGS_MODULE="$SETTINGS_MODULE"
export API_PUBLIC_URL="$API_URL"
export FRONTEND_URL="$WEB_URL"
export SELF_SERVICE_TENANT_SIGNUP_ENABLED="${SELF_SERVICE_TENANT_SIGNUP_ENABLED:-1}"

echo "[P12] Preparing API with $DJANGO_SETTINGS_MODULE"
python manage.py check
python manage.py migrate --noinput
python manage.py seed_staging_smoke_data --tenant "$TENANT_SLUG" --pretty --output "$ARTIFACT_DIR/staging-smoke-handoff.json"

echo "[P12] Starting Django API at $API_URL"
python manage.py runserver "${API_HOST}:${API_PORT}" > "$ARTIFACT_DIR/api.log" 2>&1 &
API_PID="$!"
wait_for_url "$API_URL/api/v1/public/onboarding/activation-requests/config/" "Django API"

cd "$WEB_DIR"
if [[ "${P12_E2E_NPM_CI:-0}" == "1" ]]; then
  npm ci
fi
if [[ "${P12_E2E_BUILD_FIRST:-0}" == "1" ]]; then
  npm run build
fi
if [[ "${P12_INSTALL_PLAYWRIGHT_BROWSERS:-0}" == "1" ]]; then
  npm run e2e:install
fi

export NEXT_PUBLIC_API_URL="$API_URL"
export INTERNAL_API_URL="$API_URL"
export E2E_BASE_URL="$WEB_URL"
export E2E_PUBLIC_TENANT_SLUG="$TENANT_SLUG"
export E2E_ADMIN_EMAIL="${E2E_ADMIN_EMAIL:-platform-admin@example.com}"
export E2E_ADMIN_PASSWORD="${E2E_ADMIN_PASSWORD:-Demo@12345}"
export E2E_TENANT_ADMIN_EMAIL="${E2E_TENANT_ADMIN_EMAIL:-demo-admin@example.com}"
export E2E_TENANT_ADMIN_PASSWORD="${E2E_TENANT_ADMIN_PASSWORD:-Demo@12345}"
export E2E_SKIP_WEB_SERVER=1
export PLAYWRIGHT_HTML_REPORT="${PLAYWRIGHT_HTML_REPORT:-$WEB_DIR/playwright-report}"

echo "[P12] Starting Next.js dev server at $WEB_URL"
npm run dev -- --hostname "$WEB_HOST" --port "$WEB_PORT" > "$ARTIFACT_DIR/web.log" 2>&1 &
WEB_PID="$!"
wait_for_url "$WEB_URL/" "Next.js web"

echo "[P12] Running public browser smoke checks"
npm run e2e:public

if [[ "${P12_E2E_SKIP_AUTHENTICATED:-0}" != "1" ]]; then
  echo "[P12] Running authenticated dashboard/platform browser smoke checks"
  npm run e2e:dashboard
  echo "[P12] Running authenticated content-manager browser smoke checks"
  npm run e2e:content-manager
else
  echo "[P12] Skipping authenticated browser smoke checks because P12_E2E_SKIP_AUTHENTICATED=1"
fi

mkdir -p "$ARTIFACT_DIR/playwright-report" "$ARTIFACT_DIR/test-results"
if [[ -d "$WEB_DIR/playwright-report" ]]; then
  cp -R "$WEB_DIR/playwright-report/." "$ARTIFACT_DIR/playwright-report/" || true
fi
if [[ -d "$WEB_DIR/test-results" ]]; then
  cp -R "$WEB_DIR/test-results/." "$ARTIFACT_DIR/test-results/" || true
fi

echo "[P12] Local E2E smoke complete. Artifacts: $ARTIFACT_DIR"
