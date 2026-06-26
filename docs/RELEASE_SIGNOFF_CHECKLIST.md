# Release sign-off checklist

This checklist is the human approval layer for P12 final release evidence. It is mirrored in the generated `release-signoff-checklist.md` file.

## Required sign-off items

- [ ] `source_closeout` — Source closeout gates are ready.
- [ ] `regression_suites` — Critical backend regression suites completed.
- [ ] `frontend_build` — Frontend typecheck and production build completed.
- [ ] `browser_e2e` — Browser E2E/accessibility smoke evidence attached.
- [ ] `staging_smoke` — Seeded staging smoke runner completed against release candidate.
- [ ] `security_privacy` — Security/privacy closeout reviewed.
- [ ] `deployment_environment` — Deployment environment gate reviewed.
- [ ] `backup_restore` — Backup and restore rehearsal evidence attached.
- [ ] `rollback_plan` — Rollback artifact and rollback owner confirmed.
- [ ] `business_acceptance` — Business/product acceptance recorded.

## Approval fields

- Release manager:
- Product/business owner:
- Technical owner:
- Rollback owner:
- Approval timestamp:
- Release ID:
- Artifact tag:

## Required attachments

- Release evidence bundle ZIP.
- Playwright report.
- Playwright test-results.
- Staging smoke handoff JSON.
- Security/privacy closeout output.
- Deployment environment closeout output.
- Backup/restore rehearsal note.
- Rollback rehearsal or rollback plan note.
