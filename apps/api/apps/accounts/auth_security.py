"""Authentication hardening helpers for Phase P3.

This module intentionally keeps the first production hardening layer local and
Django-native: failed login state is stored in the database, reset links use
Django's standard password-reset token generator, and invite/verification links
store only salted hashes of one-time tokens.
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import AccountLifecycleToken, LoginSecurityState, TenantUserMembership, User


DEFAULT_FAILURE_LIMIT = 5
DEFAULT_LOCKOUT_MINUTES = 15
DEFAULT_INVITATION_EXPIRY_DAYS = 7
DEFAULT_EMAIL_VERIFICATION_EXPIRY_DAYS = 3


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def email_fingerprint(email: str | None) -> str:
    normalized = normalize_email(email)
    return salted_hmac("accounts.login_security.email", normalized).hexdigest()


def lifecycle_token_hash(raw_token: str | None) -> str:
    return salted_hmac("accounts.lifecycle_token", raw_token or "").hexdigest()


def generate_lifecycle_secret() -> str:
    return secrets.token_urlsafe(32)


def failure_limit() -> int:
    return max(1, int(getattr(settings, "AUTH_LOGIN_FAILURE_LIMIT", DEFAULT_FAILURE_LIMIT)))


def lockout_duration() -> timedelta:
    minutes = max(1, int(getattr(settings, "AUTH_LOGIN_LOCKOUT_MINUTES", DEFAULT_LOCKOUT_MINUTES)))
    return timedelta(minutes=minutes)


def invitation_expiry_delta() -> timedelta:
    days = max(1, int(getattr(settings, "AUTH_INVITATION_EXPIRY_DAYS", DEFAULT_INVITATION_EXPIRY_DAYS)))
    return timedelta(days=days)


def email_verification_expiry_delta() -> timedelta:
    days = max(1, int(getattr(settings, "AUTH_EMAIL_VERIFICATION_EXPIRY_DAYS", DEFAULT_EMAIL_VERIFICATION_EXPIRY_DAYS)))
    return timedelta(days=days)


def get_security_state(email: str | None) -> LoginSecurityState | None:
    normalized = normalize_email(email)
    if not normalized:
        return None
    return LoginSecurityState.objects.filter(email_hash=email_fingerprint(normalized)).first()


def locked_until(email: str | None):
    state = get_security_state(email)
    if state and state.locked_until and state.locked_until > timezone.now():
        return state.locked_until
    return None


def register_login_failure(email: str | None) -> LoginSecurityState | None:
    normalized = normalize_email(email)
    if not normalized:
        return None
    now = timezone.now()
    state, _ = LoginSecurityState.objects.get_or_create(
        email_hash=email_fingerprint(normalized),
        defaults={"email_normalized": normalized},
    )
    # Keep only the current normalized value for support/debugging. The hash is
    # the stable lookup key; this also allows email case cleanup over time.
    state.email_normalized = normalized
    if state.locked_until and state.locked_until > now:
        state.last_failure_at = now
        state.save(update_fields=["email_normalized", "last_failure_at", "updated_at"])
        return state
    state.failed_attempts += 1
    state.last_failure_at = now
    if state.failed_attempts >= failure_limit():
        state.locked_until = now + lockout_duration()
    state.save(update_fields=["email_normalized", "failed_attempts", "last_failure_at", "locked_until", "updated_at"])
    return state


def register_login_success(email: str | None) -> LoginSecurityState | None:
    normalized = normalize_email(email)
    if not normalized:
        return None
    state, _ = LoginSecurityState.objects.get_or_create(
        email_hash=email_fingerprint(normalized),
        defaults={"email_normalized": normalized},
    )
    state.email_normalized = normalized
    state.failed_attempts = 0
    state.locked_until = None
    state.last_success_at = timezone.now()
    state.save(update_fields=["email_normalized", "failed_attempts", "locked_until", "last_success_at", "updated_at"])
    return state


def clear_login_lockout(email: str | None) -> LoginSecurityState | None:
    normalized = normalize_email(email)
    if not normalized:
        return None
    state = get_security_state(normalized)
    if not state:
        return None
    state.failed_attempts = 0
    state.locked_until = None
    state.save(update_fields=["failed_attempts", "locked_until", "updated_at"])
    return state


def create_membership_invitation(*, membership: TenantUserMembership, actor: User | None = None) -> tuple[AccountLifecycleToken, str]:
    raw_token = generate_lifecycle_secret()
    now = timezone.now()
    AccountLifecycleToken.objects.filter(
        tenant=membership.tenant,
        membership=membership,
        purpose=AccountLifecycleToken.Purpose.MEMBERSHIP_INVITE,
        status=AccountLifecycleToken.Status.PENDING,
    ).update(status=AccountLifecycleToken.Status.REVOKED, revoked_at=now)
    token = AccountLifecycleToken.objects.create(
        tenant=membership.tenant,
        user=membership.user,
        membership=membership,
        purpose=AccountLifecycleToken.Purpose.MEMBERSHIP_INVITE,
        token_hash=lifecycle_token_hash(raw_token),
        email_hash=email_fingerprint(membership.user.email),
        email_normalized=normalize_email(membership.user.email),
        expires_at=now + invitation_expiry_delta(),
        sent_at=now,
        created_by=actor if actor and actor.is_authenticated else None,
    )
    return token, raw_token


def create_email_verification_token(*, user: User, tenant=None, actor: User | None = None) -> tuple[AccountLifecycleToken, str]:
    raw_token = generate_lifecycle_secret()
    now = timezone.now()
    AccountLifecycleToken.objects.filter(
        user=user,
        tenant=tenant,
        purpose=AccountLifecycleToken.Purpose.EMAIL_VERIFICATION,
        status=AccountLifecycleToken.Status.PENDING,
    ).update(status=AccountLifecycleToken.Status.REVOKED, revoked_at=now)
    token = AccountLifecycleToken.objects.create(
        tenant=tenant,
        user=user,
        purpose=AccountLifecycleToken.Purpose.EMAIL_VERIFICATION,
        token_hash=lifecycle_token_hash(raw_token),
        email_hash=email_fingerprint(user.email),
        email_normalized=normalize_email(user.email),
        expires_at=now + email_verification_expiry_delta(),
        sent_at=now,
        created_by=actor if actor and actor.is_authenticated else None,
    )
    return token, raw_token


def get_pending_lifecycle_token(raw_token: str | None, *, purpose: str) -> AccountLifecycleToken | None:
    if not raw_token:
        return None
    token = AccountLifecycleToken.objects.select_related("tenant", "user", "membership").filter(
        token_hash=lifecycle_token_hash(raw_token),
        purpose=purpose,
        status=AccountLifecycleToken.Status.PENDING,
    ).first()
    if token and token.expires_at <= timezone.now():
        token.status = AccountLifecycleToken.Status.EXPIRED
        token.save(update_fields=["status", "updated_at"])
        return None
    return token


def mark_lifecycle_token_used(token: AccountLifecycleToken) -> AccountLifecycleToken:
    token.status = AccountLifecycleToken.Status.USED
    token.used_at = timezone.now()
    token.save(update_fields=["status", "used_at", "updated_at"])
    return token


def bump_session_version(user: User | None) -> User | None:
    """Invalidate all existing JWT access/refresh tokens for a user.

    Existing tokens carry the session_version that was current when they were
    issued. Incrementing the value makes old access tokens fail authentication
    and old refresh tokens fail the custom refresh serializer.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    user.session_version = int(getattr(user, "session_version", 1) or 1) + 1
    user.save(update_fields=["session_version", "updated_at"])
    return user


def token_session_version_matches(user: User | None, token_version) -> bool:
    if user is None:
        return False
    try:
        return int(token_version) == int(getattr(user, "session_version", 0) or 0)
    except (TypeError, ValueError):
        return False
