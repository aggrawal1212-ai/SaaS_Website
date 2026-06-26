from __future__ import annotations

import hashlib
import json
from typing import Any

from rest_framework.response import Response

DEFAULT_PUBLIC_CACHE_MAX_AGE = 60
DEFAULT_PUBLIC_CACHE_STALE_WHILE_REVALIDATE = 300
SHORT_PUBLIC_CACHE_MAX_AGE = 30
LONG_PUBLIC_CACHE_MAX_AGE = 300


def _etag_for_payload(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()[:32]
    return f'W/"{digest}"'


def set_public_cache_headers(
    response: Response,
    payload: Any | None = None,
    *,
    max_age: int = DEFAULT_PUBLIC_CACHE_MAX_AGE,
    stale_while_revalidate: int = DEFAULT_PUBLIC_CACHE_STALE_WHILE_REVALIDATE,
) -> Response:
    """Apply conservative public-cache headers to anonymous public-site JSON.

    The public APIs expose only launched public website data. Admin/private APIs
    must not use this helper. Cache times are intentionally short so published
    edits appear quickly while public traffic can still be cached by browsers,
    reverse proxies, or a CDN.
    """

    response["Cache-Control"] = (
        f"public, max-age={int(max_age)}, stale-while-revalidate={int(stale_while_revalidate)}"
    )
    response["Vary"] = "Accept, Accept-Language"
    if payload is not None:
        response["ETag"] = _etag_for_payload(payload)
    return response


def public_cache_response(
    payload: Any,
    *,
    status: int | None = None,
    max_age: int = DEFAULT_PUBLIC_CACHE_MAX_AGE,
    stale_while_revalidate: int = DEFAULT_PUBLIC_CACHE_STALE_WHILE_REVALIDATE,
) -> Response:
    response = Response(payload, status=status)
    return set_public_cache_headers(
        response,
        payload,
        max_age=max_age,
        stale_while_revalidate=stale_while_revalidate,
    )
