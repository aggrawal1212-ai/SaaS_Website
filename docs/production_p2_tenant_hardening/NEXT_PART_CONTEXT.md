# Next Part Context — P2 Tenant Hardening Closeout

## Current status

P2 has now completed four implementation parts and is ready for user-side local verification before moving to P3.

Completed:

1. Added `for_tenant()` managers to tenant-referenced models that lacked the shared tenant queryset helper.
2. Fixed document update category validation by passing request context into `FileAssetUpdateSerializer`.
3. Added direct-ID tenant isolation tests for pages, notices, departments, documents, disclosure items, and public slug lookup.
4. Added local Docker migration guard so an older local PostgreSQL volume does not crash the dashboard with missing-column errors such as `academics_department.extra_data`.
5. Added `make local-repair-db` for manual local DB migration repair.
6. Added selected-page sub-admin scoping for content versions, translations, preview, publish-check and workflow endpoints.
7. Added tests for homepage reorder, navigation reorder, footer-link relation, and quick-link relation tenant boundaries.
8. Hardened public disclosure output so it exposes only public file assets from the same institution attached to the public version.
9. Confirmed public disclosure output does not expose draft-only items or private current-version documents.
10. Added direct-ID tests for disclosure items and disclosure draft document attachment.
11. Tightened document upload category parsing so supplied categories must belong to the current institution.
12. Added media-path tests proving storage paths are tenant-specific and sanitized.
13. Added audit-filter tests proving `object_id` and `action` filters remain tenant-scoped.
14. Added public launch-state gates for slug-based public endpoints: inactive/suspended tenants are unavailable, disabled public sites return controlled 404, and maintenance mode returns controlled 503.
15. Applied the same launch-state gate to public disclosure output.
16. Hardened public notice file output so tenant-private/restricted notice attachments do not leak media URLs.
17. Added department-assignment object boundaries for department-scoped sub-admins across departments, programmes, fee structures, and people profiles.
18. Generated P2 audit confirms no tenant-referenced model is missing the standard `for_tenant()` manager. Remaining `REVIEW` rows are global/system models requiring product confirmation, not tenant data leaks.

## Most recent validation

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 75 tests — OK
P2 tenant hardening checks passed.
```

Additional targeted validation:

```bash
cd apps/api
timeout 90 ../../.venv/bin/python manage.py test tests.public_site --settings=config.settings.test --verbosity 1
timeout 90 ../../.venv/bin/python manage.py test tests.disclosures --settings=config.settings.test --verbosity 1
timeout 90 ../../.venv/bin/python manage.py test tests.documents --settings=config.settings.test --verbosity 1
../../.venv/bin/python manage.py test tests.academic_master --settings=config.settings.test --verbosity 1
```

Results:

```text
public_site: Ran 4 tests — OK
disclosures: Ran 13 tests — OK
documents: Ran 14 tests — OK
academic_master: Ran 9 tests — OK
```

## Important local testing note

If localhost shows a database error such as a missing model column, the likely cause is an old Docker/PostgreSQL volume. The patch adds automatic API startup migrations, but users can also run:

```bash
make local-repair-db
```

Then restart:

```bash
docker compose up -d --build
```

Do not delete the local volume unless the user explicitly accepts losing local test data.

## Recommended next phase

Move to **Phase P3: Identity, Authentication, RBAC, and Sub-admin Enforcement** only after the user confirms localhost is healthy after applying all P2 patches.

Suggested first P3 work package:

1. Inventory current login/token/session flow.
2. Add invite/password-reset/email-verification plan against current local constraints.
3. Strengthen RBAC enforcement tests for all sub-admin templates.
4. Add account disable/revoke tests.
5. Keep email delivery local/mock-first until production SMTP decisions are made.

## Guardrails

- Keep the project local-first until production deployment work is explicitly requested.
- Do not add cloud storage, custom domains, SSL automation, payment gateway, or production email in the first P3 slice.
- Do not delete local data or reset Docker volumes without explicit user approval.
- Continue providing patch ZIPs with only changed/new files.
