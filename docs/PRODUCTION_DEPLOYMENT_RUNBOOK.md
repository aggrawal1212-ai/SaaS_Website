# Production Deployment Runbook

This runbook is for the SaaS website platform after P8 launch readiness, P9 observability, and P10 billing/security foundations are present.

## 1. Pre-deployment freeze

1. Confirm the exact source ZIP or Git commit being deployed.
2. Set `DEPLOYMENT_RELEASE_ID` to the release tag/build identifier.
3. Confirm that the changed-files patch has been applied to the same source tree that will be built.
4. Confirm no local-only `.env` values are being reused for staging/production.

## 2. Static checks

From repository root:

```bash
make production-p8-launch-check
make production-p9-observability-check
make production-p10-billing-check
make production-p10-security-privacy-check
make production-p10-security-closeout-check
make production-p10-final-closeout-check
```

For a stricter environment gate, run:

```bash
cd apps/api
python manage.py p10_production_closeout_check --strict --pretty --fail-on-blockers --settings=config.settings.production
```

The command is read-only. It checks source/runbook presence, production environment configuration, P8 launch state, P9 observability state, P10 billing surface, and P10 security closeout.

## 3. Database migration

1. Take a database backup.
2. Run migrations on the target environment.
3. Run `seed_platform` to seed/update permissions, default plans, and security/privacy defaults.
4. Validate no migration creates destructive data loss.

```bash
cd apps/api
python manage.py migrate --settings=config.settings.production
python manage.py seed_platform --settings=config.settings.production
```

## 4. Tenant launch gate

For every launch tenant:

```bash
python manage.py p8_launch_closeout_check --tenant <tenant-slug> --pretty --fail-on-blockers --settings=config.settings.production
python manage.py p10_production_closeout_check --tenant <tenant-slug> --strict --pretty --fail-on-blockers --settings=config.settings.production
```

Block launch until custom-domain, sitemap, robots, public operations, privacy inventory, high/critical security controls, and open incident states are clean or explicitly accepted by the release owner.

## 5. Smoke test after deployment

Validate:

- API health and login.
- Tenant resolution by slug fallback domain.
- Tenant custom domain resolution.
- Public homepage, documents, notices, gallery, disclosures and search pages.
- `robots.txt` and `sitemap.xml` use canonical domain-aware URLs.
- Dashboard launch centre, observability, billing, and security screens load.
- A public analytics event records without storing raw visitor IP.
- CSP reports are accepted at `/api/v1/security/csp-reports/`.

## 6. Rollback plan

Before deployment, record:

- Previous image/artifact identifier.
- Previous database migration state.
- Database backup location.
- DNS/CDN changes made during release.
- Release owner and support contact.

Rollback order:

1. Disable tenant launch toggles or maintenance-sensitive public entry points if needed.
2. Revert application image/artifact.
3. Revert frontend artifact.
4. Revert DNS/CDN changes only if they were part of the failed release.
5. Restore database only when schema/data corruption is confirmed and approved.

## 7. Post-deployment monitoring

During the first hour, review:

- `/dashboard/observability`
- `/dashboard/observability/analytics`
- `/dashboard/platform/security`
- `/dashboard/platform/billing`
- CSP report counts.
- Open high/critical errors and alerts.
- Worker queue/job status.

Create a `SecurityIncident` for any suspected data exposure, authentication bypass, tenant-isolation issue, or active exploitation indicator.
