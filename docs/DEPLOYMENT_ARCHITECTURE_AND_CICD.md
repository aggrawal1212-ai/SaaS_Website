# Deployment Architecture and CI/CD Guide

This guide is the P11 deployment baseline for the HEI SaaS platform. It is provider-neutral by default and ships with templates for container-compose rehearsal, Google Cloud Run style services, and Render blueprints. Treat these files as scaffolding, not final credentials or provider-specific account setup.

## Runtime topology

Production must run at least four independent service classes:

1. **Web**: Next.js public/admin frontend, built as a production container.
2. **API**: Django/DRF backend served by Gunicorn.
3. **Worker**: Celery worker for media jobs, notifications, lifecycle jobs and async processing.
4. **Scheduler**: Celery beat or provider scheduler for recurring jobs.

The platform also requires managed PostgreSQL, Redis, object storage, CDN/domain routing, central logs, error tracking, backup/PITR, and a staging environment separate from production.

## Source-controlled deployment artifacts

The repository now includes:

- `apps/api/Dockerfile.production`
- `apps/web/Dockerfile.production`
- `apps/api/scripts/production_api_entrypoint.sh`
- `infra/deploy/docker-compose.production.yml`
- `infra/deploy/cloud-run/*.service.yaml`
- `infra/deploy/render/render.yaml`
- `.github/workflows/ci.yml`
- `.github/workflows/release-gate.yml`

No secrets should be committed. Use GitHub Environments, provider secret managers, or the hosting platform's encrypted environment variable store.

## CI stages

The required CI markers are intentionally explicit so the P11 closeout command can verify the pipeline shape:

- `backend-system-check`
- `backend-migration-check`
- `backend-tests`
- `frontend-typecheck`
- `frontend-build`
- `source-closeout-gates`

These jobs are designed to block broken code before merge. They do not deploy by themselves.

## Release gates

The release workflow is manual and includes required markers:

- `manual-approval`
- `staging-before-production`
- `environment-closeout`
- `rollback-artifact`

Production deployment should require GitHub Environment approval or an equivalent provider-side approval gate.

## Environment contract

Use `infra/deploy/env.production.example` as the complete deployment variable template. The actual values must come from secure provider configuration. At minimum production must define:

- `DEPLOYMENT_ENVIRONMENT=production`
- `DEPLOYMENT_PROVIDER`
- `DEPLOYMENT_REGION`
- `DEPLOYMENT_RELEASE_ID`
- `DEPLOYMENT_ARTIFACT_TAG`
- `DEPLOYMENT_ROLLBACK_REFERENCE`
- `DJANGO_SECRET_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `FRONTEND_BASE_URL`
- `API_PUBLIC_URL`
- `POSTGRES_*`
- `REDIS_URL`
- object-storage/CDN variables
- privacy/security salts

## Recommended first deployment path

For the first real institution, use a conservative sequence:

1. Build and test containers locally.
2. Deploy staging with managed PostgreSQL and Redis.
3. Run migrations in staging.
4. Seed platform catalog data.
5. Create/import a demo institution and run P8/P9/P10/P11 checks.
6. Verify domain, SSL, robots, sitemap, media storage, audit logs and public pages.
7. Record rollback image tag and database backup timestamp.
8. Promote the same artifact to production after manual approval.

## Local commands

From repository root:

```bash
make production-p11-deployment-check
```

From `apps/api`:

```bash
python manage.py p11_deployment_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p11_deployment_check --environment-only --strict --pretty --settings=config.settings.production
python manage.py p11_deployment_check --strict --pretty --fail-on-blockers --settings=config.settings.production
```

## Rollback principles

A rollback is only safe if it is planned before release. Every production promotion must record:

- previous backend image tag
- previous frontend image tag
- migration state
- database backup/PITR timestamp
- media-storage provider and bucket
- deployer and approval reference

See `docs/RELEASE_ROLLBACK_RUNBOOK.md` for the operational sequence.
