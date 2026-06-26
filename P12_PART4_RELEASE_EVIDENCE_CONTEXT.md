# P12 Part 4 — Release Evidence Bundle and Sign-off Checklist

## Scope completed

P12 Part 4 adds the final release-manager evidence layer for the SaaS website project.

Implemented files:

```text
.env.example
.github/workflows/ci.yml
.github/workflows/release-gate.yml
Makefile
P12_PART4_RELEASE_EVIDENCE_CONTEXT.md

docs/RELEASE_EVIDENCE_BUNDLE_AND_SIGNOFF.md
docs/RELEASE_SIGNOFF_CHECKLIST.md
docs/RELEASE_CONFIDENCE_TEST_MATRIX.md
docs/REGRESSION_SUITE_ORGANIZATION.md
docs/STAGING_SMOKE_DATA_AND_E2E_RUNNER.md

infra/scripts/production_p12_release_evidence_check.sh
infra/scripts/production_p12_release_confidence_check.sh

apps/api/apps/core/release_evidence.py
apps/api/apps/core/release_confidence.py
apps/api/apps/core/management/commands/p12_release_evidence_bundle.py
apps/api/apps/core/management/commands/p12_release_confidence_check.py

apps/api/tests/production_release_confidence/test_p12_part1_release_confidence.py
apps/api/tests/production_release_confidence/test_p12_part2_browser_e2e.py
apps/api/tests/production_release_confidence/test_p12_part3_staging_smoke.py
apps/api/tests/production_release_confidence/test_p12_part4_release_evidence.py
```

## New capabilities

1. Source-only final evidence validation:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --evidence-only --pretty --fail-on-blockers --settings=config.settings.test
```

2. Release evidence payload without file writes:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle --payload-only --pretty --settings=config.settings.test
```

3. Release evidence bundle generation:

```bash
cd apps/api
python manage.py p12_release_evidence_bundle \
  --release-id <release-id> \
  --artifact-tag <immutable-artifact-tag> \
  --environment staging \
  --pretty \
  --settings=config.settings.test
```

4. Generated evidence files:

```text
artifacts/p12/release-evidence/release-evidence.json
artifacts/p12/release-evidence/release-signoff-checklist.md
artifacts/p12/release-evidence/release-commands.md
artifacts/p12/release-evidence/release-evidence-manifest.json
artifacts/p12/release-evidence/release-evidence-<release-id>.zip
```

5. CI/release-gate integration:

- mandatory source-gate job: `release-evidence-source-check`
- optional CI artifact job: `release-evidence-bundle`
- release-gate workflow generates and uploads `release-evidence-bundle`

## Safety notes

- No application database mutations are introduced.
- Report and source-check commands are read-only.
- File writes occur only when `p12_release_evidence_bundle` is explicitly run without `--source-only` or `--payload-only`.
- Manual sign-off items are kept pending; the code does not falsely mark human evidence complete.

## Validation performed in sandbox

```bash
python -m py_compile \
  apps/api/apps/core/release_evidence.py \
  apps/api/apps/core/release_confidence.py \
  apps/api/apps/core/management/commands/p12_release_evidence_bundle.py \
  apps/api/apps/core/management/commands/p12_release_confidence_check.py \
  apps/api/tests/production_release_confidence/test_p12_part4_release_evidence.py

python -m compileall -q apps/api/apps/core apps/api/tests/production_release_confidence
bash -n infra/scripts/production_p12_release_evidence_check.sh
bash -n infra/scripts/production_p12_release_confidence_check.sh
```

## Recommended local validation

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py test tests.production_release_confidence --settings=config.settings.test -v 2 --keepdb
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --evidence-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_evidence_bundle --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_evidence_bundle --payload-only --pretty --settings=config.settings.test
python manage.py p12_release_evidence_bundle --release-id local-release --artifact-tag local-artifact --environment local --pretty --settings=config.settings.test
```

From repository root:

```bash
make production-p12-release-evidence-check
P12_RELEASE_EVIDENCE_GENERATE_BUNDLE=1 make production-p12-release-evidence-check
```

## Next recommended slice

P13 Part 1 should be a practical deployment-target implementation slice, for example provider-specific environment wiring and dry-run deployment for the chosen hosting stack.
