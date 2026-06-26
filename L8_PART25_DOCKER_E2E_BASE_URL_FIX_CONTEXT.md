# L8 Part 25 — Docker E2E Base URL Fix

## Source baseline
- Started from `saas_website_source_20260620_l8_part24_playwright_browser_image_fix.zip`.
- Work directory: `/mnt/data/saas_l8p25`.

## Trigger from local test output
The latest local run showed that:
- Docker images build successfully.
- `npm run typecheck` passes.
- `audit:playwright-docker` passes.
- All local acceptance pre-E2E audits pass.
- Playwright browser binaries are now available.
- Browser execution fails because Playwright still navigates to `http://127.0.0.1:3000/...` from inside the Docker test container, causing `net::ERR_CONNECTION_REFUSED`.

This is Docker networking, not page rendering. Inside a `docker compose run --rm web ...` container, `127.0.0.1` points at the temporary test container, not the long-running `web` service. The correct Docker-internal URL is `http://web:3000`.

## Changes made

### `apps/web/playwright.config.ts`
- Added Docker runtime detection using `/.dockerenv` or `E2E_DOCKER=1`.
- Added `E2E_DOCKER_BASE_URL`, defaulting to `http://web:3000`.
- When running inside Docker with `E2E_SKIP_WEB_SERVER=1`, Playwright now avoids loopback URLs (`localhost`, `127.0.0.1`, `0.0.0.0`) and uses `E2E_DOCKER_BASE_URL` instead.
- Host/manual runs still default to `http://127.0.0.1:3000`.

### `docker-compose.yml`
- Set Docker web service E2E URL explicitly to Docker-internal networking:
  - `E2E_BASE_URL=${E2E_DOCKER_BASE_URL:-http://web:3000}`
  - `E2E_DOCKER_BASE_URL=${E2E_DOCKER_BASE_URL:-http://web:3000}`
  - `E2E_DOCKER=1`

### `apps/web/scripts/audit-playwright-docker.mjs`
- Added checks that Playwright config supports `E2E_DOCKER_BASE_URL`.
- Added checks that the config includes loopback protection for Docker Compose E2E.
- Added runtime guard: if the audit runs inside Docker with `E2E_SKIP_WEB_SERVER=1` and `E2E_BASE_URL` is loopback, it fails with a clear message.

### Docs
- Updated `LOCAL_POWERSHELL_COMMANDS.md` and `docs/BROWSER_E2E_AND_ACCESSIBILITY_SMOKE.md` to clarify:
  - host-side Playwright can use `127.0.0.1`;
  - Docker Compose Playwright must use `http://web:3000`.

## Validation performed in sandbox
These checks were run from `/mnt/data/saas_l8p25/apps/web`:

```text
Working-page copy audit passed.
Dashboard route-scope audit passed.
Dashboard access metadata audit passed.
Editor completion audit passed.
Content manager completion audit passed.
Content manager E2E audit passed.
Local acceptance readiness audit passed.
Playwright Docker audit passed.
```

Selected file presence was also verified.

## Local rerun commands
Apply this patch, then run:

```powershell
cd D:\SaaS_Website
docker compose down
docker compose up -d --build api web
docker compose run --rm web npm run typecheck
docker compose run --rm web npm run audit:playwright-docker
docker compose run --rm web npm run e2e:local-acceptance
docker compose ps
```

Expected next behavior:
- Playwright should no longer navigate to `http://127.0.0.1:3000` inside Docker.
- It should use `http://web:3000`.
- If E2E fails after this, the result should expose real application/page assertions rather than Docker connection-refused errors.
