from __future__ import annotations

import time
import uuid

from .services import record_exception, record_request_metric


class ObservabilityMiddleware:
    """Attach request IDs and record API latency/error telemetry.

    This middleware must run after tenant resolution so request.tenant is
    available, and it must never suppress or transform application exceptions.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = request.META.get("HTTP_X_REQUEST_ID") or uuid.uuid4().hex
        start = time.perf_counter()
        try:
            response = self.get_response(request)
        except Exception as exc:
            record_exception(exc, request=request, source="api", status_code=500)
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        response["X-Request-ID"] = request.request_id
        record_request_metric(request, response, duration_ms)
        return response
