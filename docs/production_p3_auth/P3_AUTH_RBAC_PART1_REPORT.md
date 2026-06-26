# P3 Authentication and RBAC Hardening - Part 1

## Scope

This part starts Phase P3 without jumping into broader production infrastructure. The focus is the first security layer for login and account recovery:

- failed-login lockout,
- audit events for authentication activity,
- password-reset request and confirmation endpoints,
- frontend account-recovery screens,
- regression tests around the new authentication behavior.

This does not complete all of P3. Invitation email lifecycle, email verification, optional two-factor authentication, refresh-token rotation, and deeper object-permission coverage remain for later P3 parts.

## Backend changes

### Custom JWT login

`/api/v1/auth/login/` now uses `HardenedTokenObtainPairView` and `HardenedTokenObtainPairSerializer` instead of the stock SimpleJWT view.

The endpoint now:

- checks whether the email is temporarily locked before validating credentials,
- records failed attempts,
- locks the email after the configured threshold,
- clears failure state on successful login,
- writes audit events for login success and failure.

### Login security state

Added model:

`accounts.LoginSecurityState`

Fields:

- `email_hash`
- `email_normalized`
- `failed_attempts`
- `locked_until`
- `last_failure_at`
- `last_success_at`

The email hash is the lookup key. `email_normalized` is retained for local support/debugging and can later be redacted by privacy-retention work.

### Password reset

New endpoints:

- `POST /api/v1/auth/password-reset/request/`
- `POST /api/v1/auth/password-reset/confirm/`

The request endpoint returns `204` even when the email does not exist, so it does not reveal whether an account exists.

The confirm endpoint validates Django's standard password-reset token and applies Django password validators before saving the new password.

### Configurable settings

Added local/production override knobs:

- `AUTH_LOGIN_FAILURE_LIMIT`, default `5`
- `AUTH_LOGIN_LOCKOUT_MINUTES`, default `15`
- `FRONTEND_BASE_URL`, default `http://localhost:3001`

### Audit categorization

`auth.*` events are now grouped under the Users and Sub-admins audit category.

## Frontend changes

Added:

- `/auth/forgot-password`
- `/auth/reset-password?uid=...&token=...`
- login-screen link to password reset
- typed frontend helpers for password-reset request and confirmation

## Validation

Run:

```bash
make production-p3-auth-check
```

Targeted validation covers:

- Django system check,
- migration dry-run,
- production auth tests,
- existing accounts/RBAC tests,
- P2 tenant-hardening regression tests.

## Honest status

P3 is only started. This part provides a concrete, tested authentication foundation, but production P3 still needs:

1. Invite email lifecycle for Master Admin and Sub-admins.
2. Email verification state and flow.
3. Optional two-factor authentication for Super Admin/Master Admin.
4. Refresh-token rotation or server-side session hardening.
5. Immediate revocation behavior testing for existing tokens.
6. More object-level permission negative tests across media, notices, disclosures, pages, departments, navigation, and homepage.
