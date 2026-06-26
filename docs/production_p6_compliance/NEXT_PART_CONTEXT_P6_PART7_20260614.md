# Next Part Context — After P6 Part 7

Date: 2026-06-14  
Project: SaaS Website Builder / HEI compliance engine

## Current completed state

P6 Part 7 completed the local-first reminder and escalation policy for UGC disclosure assignment work.

Implemented:

- `GET/POST /api/v1/disclosures/reminders/`
- `evaluate_disclosure_reminders` management command
- dashboard reminder summary payload
- compliance dashboard UI reminder/escalation cards
- audit-only reminder emit event
- P6 audit inventory update
- tests for due-soon, overdue, escalation, tenant scoping, dry-run, emit audit, permission rejection, dashboard payload, and command behavior

No migration was added.

## Important constraints preserved

- GET/read endpoints remain read-only.
- Reminder emit does not send email.
- Reminder transport is explicitly `audit_only`.
- Cross-tenant disclosure rows and memberships are excluded.
- Actual notification delivery is deferred until the notifications/operations phase has a hardened transport.

## Validated commands

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p6-compliance-check
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Frontend:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

## Next recommended package

P6 Part 8 — Disclosure Revision History and Evidence Timeline.

Recommended scope:

1. Add an authenticated tenant-scoped revision-history endpoint for a disclosure item.
2. Include version timeline rows with:
   - version number;
   - status;
   - submitted/approved/published actors and timestamps;
   - change summary;
   - document count;
   - public/private evidence visibility summary.
3. Add a per-item evidence timeline payload that includes attached documents while preserving tenant scoping and private-document safety.
4. Add tests for:
   - version history order;
   - tenant isolation;
   - private evidence not exposed publicly;
   - direct-ID cross-tenant rejection;
   - permission rejection.
5. Update P6 audit inventory and docs.

Do not start P7 document lifecycle yet unless P6 revision history exposes a blocking model gap.
