# Release and Rollback Runbook

This runbook defines the minimum operational sequence for staging and production releases. It deliberately avoids provider-specific console steps; map each step to the chosen hosting provider.

## Pre-release checklist

1. Confirm the release branch is merged through CI.
2. Confirm the release artifact/image tag is immutable.
3. Confirm staging uses the same image tag planned for production.
4. Confirm production secrets are stored only in the hosting provider or secret manager.
5. Confirm managed PostgreSQL backup/PITR is enabled.
6. Confirm Redis is reachable by API, worker and scheduler services.
7. Confirm object storage and CDN are configured.
8. Confirm a rollback image tag and database recovery timestamp are recorded.

## Staging release

1. Deploy web, API, worker and scheduler to staging.
2. Run database migrations.
3. Run `seed_platform` if catalog changes were introduced.
4. Run:

```bash
python manage.py p8_launch_closeout_check --pretty --settings=config.settings.production
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.production
python manage.py p10_production_closeout_check --strict --pretty --settings=config.settings.production
python manage.py p11_deployment_check --strict --pretty --settings=config.settings.production
```

5. Open staging frontend and verify login, dashboard, public site, uploads, analytics, audit and Launch Centre.
6. Record the staging verification result in the release ticket.

## Production release

1. Require manual approval.
2. Confirm staging passed with the exact same image tag.
3. Confirm `DEPLOYMENT_RELEASE_ID`, `DEPLOYMENT_ARTIFACT_TAG` and `DEPLOYMENT_ROLLBACK_REFERENCE` are set.
4. Deploy production services.
5. Run migrations once.
6. Run closeout checks.
7. Verify public domain, SSL, API health, worker activity and error dashboard.
8. Monitor logs and alert dashboard for at least one release window.

## Rollback procedure

1. Stop further deployments.
2. Identify whether rollback is code-only or data-affecting.
3. If no incompatible migration/data write occurred, redeploy the rollback image tag.
4. If a migration/data write is involved, restore from managed database backup/PITR in a staging clone before touching production.
5. Keep worker and scheduler paused during database recovery.
6. Resume API, then worker, then scheduler.
7. Run smoke checks and record incident notes.

## Rollback prohibitions

Do not run ad-hoc SQL directly in production unless it is part of a reviewed incident plan. Do not expose provider credentials in logs, tickets, screenshots or committed files. Do not enable support impersonation for rollback; use audited support grants only.
