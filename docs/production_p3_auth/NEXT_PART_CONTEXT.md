# Next Part Context: Start P4 Data Import/Export Productionization

## Current state

P0, P1, P2, and P3 local-first implementation slices have been completed through P3 Part 5.

Most recent P3 closeout work:

- Same-tenant sub-admin area read-gates were tightened.
- Homepage, navigation, footer, quick-link, notice, gallery, and media picker read paths now require area-specific permissions.
- New sub-admin negative tests were added in `tests.production_auth`.
- P3 and P2 validation commands pass.
- No migration was added in P3 Part 5.

## Next phase

Start P4: Data Import/Export and Master Data Productionization.

The first P4 part should not attempt the entire import/export system at once. Use a bounded first package:

1. Audit existing CSV/master-data import code.
2. Identify current import models/services/endpoints and generated academic objects.
3. Add a P4 import/export design document grounded in the current code.
4. Add native `.xlsx` template download support for one or two stable data types first, preferably departments and faculty/staff.
5. Add dry-run/preview validation for those data types.
6. Add row/column error reporting.
7. Add tests proving bad rows do not corrupt good data.

## Important constraints

- Keep local-first behavior until production deployment work is explicitly started.
- Do not introduce cloud services in P4.
- Do not change database schema casually; if import batch/versioning needs schema, add a clear migration and document it.
- Continue producing patch ZIPs with only changed/new files and correct paths.
- Keep context files updated after each implementation part.

## Suggested P4 Part 1 acceptance criteria

- Existing import/export code inventory exists.
- `.xlsx` template can be downloaded for departments and/or people profiles.
- `.xlsx` upload preview returns structured validation errors by row and field.
- Dry-run mode does not write to the database.
- Import actions are tenant-scoped and audited where write occurs.
- Tests pass through a P4 validation script/Makefile target.
