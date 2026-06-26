# Release evidence bundle and Sign-off checklist

P12 Part 4 adds a repeatable release evidence bundle for the SaaS website platform. The bundle is intended for staging and production release records. It does not deploy anything and it does not mutate application data.

## Purpose

The release evidence bundle gives the release manager one folder/ZIP containing the current source-gate status, regression matrix status, browser E2E expectations, staging smoke handoff, release commands, and a manual sign-off checklist.

The primary command is:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --pretty --settings=config.settings.test
```

Source-only validation:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Payload-only validation without writing files:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --payload-only --pretty --settings=config.settings.test
```

## Generated files

By default, the command writes into:

```text
artifacts/p12/release-evidence/
```

The generated files are:

```text
release-evidence.json
release-signoff-checklist.md
release-commands.md
release-evidence-manifest.json
release-evidence-<release-id>.zip
```

## Release metadata

The command reads these environment variables when present:

```text
DEPLOYMENT_RELEASE_ID
DEPLOYMENT_ARTIFACT_TAG
DEPLOYMENT_ROLLBACK_REFERENCE
DEPLOYMENT_ENVIRONMENT
DEPLOYMENT_PROVIDER
DEPLOYMENT_REGION
GITHUB_SHA
GITHUB_REF
```

Equivalent values can also be supplied directly:

```bash
python manage.py p12_release_evidence_bundle \
  --release-id 2026-06-16-staging-001 \
  --artifact-tag sha-abcdef123 \
  --environment staging \
  --pretty \
  --settings=config.settings.test
```

## Manual evidence

The bundle records manual evidence requirements but does not falsely mark them complete. The release manager must attach or link the following before production approval:

- Playwright report and test-results artifacts.
- Seeded staging smoke handoff.
- Accessibility and browser/mobile review notes.
- Performance smoke notes.
- Backup/restore rehearsal notes.
- Rollback artifact and rollback owner confirmation.
- Product/business acceptance.

## CI integration

CI validates the source scaffolding through `release-evidence-source-check` and can generate a bundle through the release-gate workflow. The generated `release-evidence-bundle` artifact should be retained with the release candidate.

## Rollback relation

This evidence bundle complements `docs/RELEASE_ROLLBACK_RUNBOOK.md`. The rollback artifact is recorded in the bundle metadata when `DEPLOYMENT_ROLLBACK_REFERENCE` is available.
