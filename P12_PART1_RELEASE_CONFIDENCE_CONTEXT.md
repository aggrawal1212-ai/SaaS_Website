# P12 Part 1 Context — Release Confidence Test Matrix and Regression Suite Organization

## Scope completed

P12 Part 1 organises the release-confidence surface for the SaaS website project. It does not add brittle browser automation yet. It creates the release matrix, regression suite grouping, source closeout command, CI markers and local script so later P12 work can add Playwright/load/accessibility automation cleanly.

## Added source files

- `apps/api/apps/core/release_confidence.py`
- `apps/api/apps/core/management/commands/p12_release_confidence_check.py`
- `apps/api/tests/production_release_confidence/test_p12_part1_release_confidence.py`
- `docs/RELEASE_CONFIDENCE_TEST_MATRIX.md`
- `docs/REGRESSION_SUITE_ORGANIZATION.md`
- `infra/scripts/production_p12_release_confidence_check.sh`

## Updated source files

- `.env.example`
- `.github/workflows/ci.yml`
- `.github/workflows/release-gate.yml`
- `Makefile`
- `apps/api/config/settings/base.py`

## Main behavior

The new command exposes source, suite, E2E and non-functional gate reports:

```bash
cd apps/api
python manage.py p12_release_confidence_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --suites-only --pretty --fail-on-blockers --settings=config.settings.test
python manage.py p12_release_confidence_check --e2e-only --pretty --settings=config.settings.test
python manage.py p12_release_confidence_check --non-functional-only --pretty --settings=config.settings.test
python manage.py p12_release_confidence_check --pretty --settings=config.settings.test
```

Strict mode is intended for staging/production approval after evidence is available:

```bash
python manage.py p12_release_confidence_check --strict --pretty --fail-on-blockers --settings=config.settings.production
```

## Design decisions

- Read/report commands do not mutate the database.
- P12 Part 1 checks source-controlled evidence and package organisation, not test pass/fail execution.
- Manual non-functional gates are explicitly visible as warnings in local mode and blockers in strict mode.
- Critical E2E scenarios are mapped to current test packages, but browser automation is deliberately left for the next P12 slice.
- CI now includes a `release-confidence-matrix` job and source-closeout step for P12.

## Next recommended slice

P12 Part 2 should add browser-level E2E scaffolding, preferably Playwright, covering:

1. tenant creation / setup wizard;
2. master-admin login and website editing;
3. sub-admin restricted edit flow;
4. public search and launch centre path;
5. accessibility smoke checks for the public homepage and dashboard.
