# P3 Authentication and RBAC Hardening - Part 3

## Scope

This part continues Phase P3 with server-side session revocation. The goal is to prevent already-issued JWT access/refresh tokens from remaining usable after logout, password reset, invitation acceptance, or membership removal/suspension.

This is not full refresh-token rotation/blacklisting infrastructure. It is a lightweight local-first revocation layer suitable for the current codebase and can later be combined with SimpleJWT blacklisting or Redis-backed session tracking.

## Backend changes

### User session version

Added field:

`accounts.User.session_version`

Every issued JWT now includes the user's current `session_version`. When the user's session version changes, all previously issued access and refresh tokens become invalid.

### Custom JWT authentication

Added:

`apps.accounts.authentication.SessionVersionJWTAuthentication`

The REST framework authentication stack now uses this class instead of the stock SimpleJWT authentication class. It rejects tokens that are missing `session_version` or whose version no longer matches the user record.

### Custom refresh endpoint

`/api/v1/auth/refresh/` now uses `SessionVersionTokenRefreshView` and `SessionVersionTokenRefreshSerializer`.

Old refresh tokens are rejected after a logout, password reset, invitation acceptance, or membership revocation event.

### Logout revocation

`POST /api/v1/auth/logout/` now increments the current user's `session_version`, records `auth.logout`, and makes the old access/refresh token pair unusable.

### Password reset revocation

Password reset confirmation now increments `session_version` after the password is changed. Existing access and refresh tokens issued before the reset are invalidated.

### Invitation acceptance revocation

Invitation acceptance now increments the invited user's `session_version` after setting the password and verifying the email. This protects pre-existing or stale credentials for reused user records.

### Membership removal/suspension revocation

When a tenant membership is removed or suspended through the user-management endpoint, the target user's session version is incremented and `auth.sessions_revoked` is recorded.

Sub-admin access removal now also revokes the target user's sessions.

## Validation

Validated with:

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p3-auth-check
```

Result:

```text
Ran 59 tests - OK
P3 authentication and RBAC checks passed.
```

Also re-ran P2 regression checks:

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p2-tenant-hardening-check
```

Result:

```text
Ran 75 tests - OK
P2 tenant hardening checks passed.
```

## New tests

Added regression tests for:

- logout invalidating already-issued access and refresh tokens,
- password reset invalidating already-issued access and refresh tokens,
- membership removal invalidating the removed user's already-issued access and refresh tokens,
- audit events for logout and server-side session revocation.

## Honest status

P3 is materially stronger but still not complete. Remaining P3 work includes optional two-factor authentication for high-privilege users, user-disable endpoint polish, frontend user-management invite/revoke controls, and deeper object-level permission coverage across every editable module.
