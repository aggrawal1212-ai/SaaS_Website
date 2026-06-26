# Phase P3 Part 4 Report: Two-Factor Scaffold and User Lifecycle Enforcement

## Scope

This part continues Phase P3 identity, authentication, RBAC, and sub-admin enforcement work. It intentionally remains local-first and does not introduce production SMTP, cloud KMS, hardware security keys, or third-party identity providers.

## Implemented changes

### Optional two-factor authentication scaffold

Added a Django-native TOTP scaffold for signed-in users:

- start setup with current password verification;
- return manual TOTP key and `otpauth://` URI for authenticator apps;
- confirm setup with a current TOTP code;
- require TOTP code at login after confirmation;
- disable two-factor authentication with current password plus TOTP code;
- expose two-factor status through `/api/v1/auth/2fa/` and `/api/v1/auth/me/`.

New endpoints:

```text
GET  /api/v1/auth/2fa/
POST /api/v1/auth/2fa/setup/
POST /api/v1/auth/2fa/confirm/
POST /api/v1/auth/2fa/disable/
```

### Frontend login compatibility

The login form now includes an optional authenticator-code field. Existing users can still sign in without it; users who enable two-factor authentication can enter their six-digit code without being locked out of the dashboard.

### High-privilege recommendation

The status payload now marks two-factor authentication as recommended for:

- superusers;
- platform staff;
- active tenant admins / master-style high-privilege roles.

This is still optional in P3 Part 4. Mandatory enforcement should be a later policy decision after the admin UX is complete.

### Session revocation integration

Enabling or disabling two-factor authentication bumps the user's session version, so already-issued JWTs are invalidated and the user must sign in again.

### Tenant membership suspend/restore actions

Added explicit tenant-scoped user lifecycle actions:

```text
POST /api/v1/users/<membership_id>/suspend/
POST /api/v1/users/<membership_id>/restore/
```

Suspend immediately revokes that user's existing JWT sessions. Restore reactivates the membership but does not revive old tokens.

### Audit actions added

New audit events:

```text
auth.two_factor_setup_started
auth.two_factor_enabled
auth.two_factor_failed
auth.two_factor_verified
auth.two_factor_disabled
user.membership_suspended
user.membership_restored
```

## New model and migration

Added:

```text
accounts.UserTwoFactorDevice
apps/api/apps/accounts/migrations/0007_usertwofactordevice.py
```

Frontend compatibility files updated:

```text
apps/web/src/lib/auth.ts
apps/web/src/app/auth/login/login-form.tsx
```

## Security note

This is a practical local-first TOTP scaffold. The TOTP secret is currently stored in the application database. That is acceptable for this implementation checkpoint, but before public production the secret should be protected with KMS/secrets-manager backed encryption or an equivalent hardened secret storage strategy under Phase P10.

## Validation

```bash
PYTHON_BIN=/mnt/data/saas_work/.venv/bin/python make production-p3-auth-check
```

Result:

```text
Ran 63 tests — OK
P3 authentication and RBAC checks passed.
```

Focused auth validation:

```bash
cd apps/api
PYTHONPATH=. /mnt/data/saas_work/.venv/bin/python manage.py test tests.production_auth --settings=config.settings.test --verbosity 2
```

Result:

```text
Ran 20 tests — OK
```

P2 regression validation was also rerun. The P2 test group completed successfully, and the P2 production audit command completed separately. The wrapper script was terminated by the execution environment after the test output in one run, so the final user-facing claim should be limited to the tested commands that completed.

## Migration note

After applying this patch locally:

```powershell
docker compose run --rm api python manage.py migrate --noinput
docker compose up -d --build
```
