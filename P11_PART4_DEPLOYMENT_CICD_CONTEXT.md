# P11 Part 4 — Deployment Provider Manifests and CI/CD Pipeline Scaffolding

## Scope

This part adds the repeatable deployment and release-gating layer required by Phase P11. It remains provider-neutral and source-controlled, with concrete templates for Docker production containers, production-like compose rehearsal, Google Cloud Run services, Render blueprint deployment, GitHub Actions CI, and a manual release gate.

## Added/updated source files

- `.github/workflows/ci.yml`
- `.github/workflows/release-gate.yml`
- `.env.example`
- `Makefile`
- `P11_PART4_DEPLOYMENT_CICD_CONTEXT.md`
- `docs/DEPLOYMENT_ARCHITECTURE_AND_CICD.md`
- `docs/RELEASE_ROLLBACK_RUNBOOK.md`
- `infra/scripts/production_p11_deployment_check.sh`
- `infra/deploy/env.production.example`
- `infra/deploy/docker-compose.production.yml`
- `infra/deploy/cloud-run/api.service.yaml`
- `infra/deploy/cloud-run/worker.service.yaml`
- `infra/deploy/cloud-run/web.service.yaml`
- `infra/deploy/render/render.yaml`
- `apps/api/Dockerfile.production`
- `apps/api/scripts/production_api_entrypoint.sh`
- `apps/api/config/settings/base.py`
- `apps/api/apps/core/deployment.py`
- `apps/api/apps/core/management/commands/p11_deployment_check.py`
- `apps/api/tests/production_deployment/__init__.py`
- `apps/api/tests/production_deployment/test_p11_part4_deployment_scaffolding.py`
- `apps/web/Dockerfile.production`
- `apps/web/next.config.ts`
- `apps/web/package.json`

## What was implemented

1. Production Dockerfile for Django API using `requirements/production.txt`, Gunicorn, collectstatic support and optional startup migration flag.
2. Production Dockerfile for Next.js frontend using standalone output.
3. `production_api_entrypoint.sh` with controlled `RUN_COLLECTSTATIC` and `RUN_MIGRATIONS_ON_STARTUP` behavior.
4. Production-like Docker Compose template for API, worker, scheduler, web and Redis.
5. Google Cloud Run service templates for API, worker and web.
6. Render blueprint template for API, worker, web and PostgreSQL.
7. Production environment template that centralizes deployment metadata, security posture, URLs, storage, analytics, privacy salts, billing and onboarding flags.
8. GitHub Actions CI workflow with explicit jobs:
   - backend-system-check
   - backend-migration-check
   - backend-tests
   - frontend-typecheck
   - frontend-build
   - source-closeout-gates
9. Manual release-gate workflow with explicit gates:
   - manual-approval
   - staging-before-production
   - environment-closeout
   - rollback-artifact
10. New deployment readiness helper module and management command:
   - `python manage.py p11_deployment_check`
11. New Makefile target:
   - `make production-p11-deployment-check`
12. Deployment architecture and rollback documentation.

## Important design choices

- No cloud credentials or real secrets are committed.
- Deployment templates are placeholders/operators' starting points, not automatic production deployment scripts.
- CI validates source and build health; release deployment remains manual-gated.
- Startup migrations remain disabled by default in production templates. Run migrations as an explicit release step unless the chosen hosting platform requires a different controlled approach.
- Worker readiness is an environment-gated P11 check because P7 media lifecycle and scheduled jobs depend on background processing.

## Validation performed in sandbox

```bash
python -m py_compile \
  apps/api/config/settings/base.py \
  apps/api/apps/core/deployment.py \
  apps/api/apps/core/management/commands/p11_deployment_check.py \
  apps/api/tests/production_deployment/test_p11_part4_deployment_scaffolding.py

python -m compileall -q apps/api/apps/core apps/api/tests/production_deployment
```

These passed in the sandbox. Full Django/Next validation still needs the local project dependencies installed.

## Recommended local validation

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py test tests.production_deployment.test_p11_part4_deployment_scaffolding --settings=config.settings.test -v 2 --keepdb
python manage.py p11_deployment_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p11_deployment_check --environment-only --pretty --settings=config.settings.test
```

```bash
cd apps/web
npm ci
npm run typecheck
npm run build
```

From repository root:

```bash
make production-p11-deployment-check
```

## Next recommended slice

P12 Part 1 — Release Confidence Test Matrix and Regression Suite Organization.
