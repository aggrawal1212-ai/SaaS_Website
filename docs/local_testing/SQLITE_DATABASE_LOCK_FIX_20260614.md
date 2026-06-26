# Local SQLite database lock fix

This patch prevents read-only page-list endpoints from writing to the page-type catalog while serializing page readiness.

Root cause:
- `GET /api/v1/public-pages/` serialized `page_readiness`.
- `page_readiness` called `validate_structured_page_fields()`.
- That called `page_type_schema()` with catalog auto-ensure enabled.
- `ensure_page_type_catalog()` used `update_or_create()` during a GET request.
- Under the local SQLite backend, concurrent dashboard API requests could collide with that writer lock and raise `OperationalError: database is locked`.

Fix:
- Read serializers now calculate readiness with `ensure_catalog=False`.
- Write validation still keeps the existing catalog validation path.
- Local SQLite settings now use a longer connection timeout for transient local-only locks.

After applying this patch, restart both the Django server and the Next.js dev server.
