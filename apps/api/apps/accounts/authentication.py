"""JWT authentication guards for Phase P3 session revocation.

Simple JWT access/refresh tokens are stateless by default. The SaaS needs an
immediate server-side revocation primitive for logout, password reset, and user
suspension/removal. We keep that first production layer lightweight by storing a
monotonic session_version on the user and embedding it in every issued JWT.
"""
from __future__ import annotations

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class SessionVersionJWTAuthentication(JWTAuthentication):
    """Reject JWTs issued before the user's current session_version."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_version = validated_token.get("session_version")
        if token_version is None:
            raise AuthenticationFailed(
                "This session is no longer valid. Please sign in again.",
                code="session_revoked",
            )
        try:
            token_version = int(token_version)
        except (TypeError, ValueError):
            raise AuthenticationFailed(
                "This session is no longer valid. Please sign in again.",
                code="session_revoked",
            )
        if token_version != int(getattr(user, "session_version", 0) or 0):
            raise AuthenticationFailed(
                "This session has been revoked. Please sign in again.",
                code="session_revoked",
            )
        return user
