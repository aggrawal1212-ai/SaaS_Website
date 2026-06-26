from django.conf import settings


def _append_csp_report_uri(policy: str) -> str:
    report_uri = getattr(settings, "SECURITY_CSP_REPORT_URI", "") or ""
    if not report_uri or "report-uri" in policy.lower():
        return policy
    return f"{policy.rstrip(';')}; report-uri {report_uri}"


class SecurityHeadersMiddleware:
    """Dependency-light security header layer for P10 hardening.

    Django's built-in SecurityMiddleware remains responsible for HSTS/SSL/cookie
    behavior. This middleware centralizes CSP, referrer, permissions and related
    browser policies so production can tune them through environment variables.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not getattr(settings, "SECURITY_HEADERS_ENABLED", True):
            return response
        csp = getattr(settings, "SECURITY_CONTENT_SECURITY_POLICY", "")
        if csp:
            csp = _append_csp_report_uri(csp) if getattr(settings, "SECURITY_CSP_REPORTS_ENABLED", True) else csp
            header_name = "Content-Security-Policy-Report-Only" if getattr(settings, "SECURITY_CSP_REPORT_ONLY", False) else "Content-Security-Policy"
            response.setdefault(header_name, csp)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", getattr(settings, "SECURITY_REFERRER_POLICY", "strict-origin-when-cross-origin"))
        response.setdefault("Permissions-Policy", getattr(settings, "SECURITY_PERMISSIONS_POLICY", "camera=(), microphone=(), geolocation=()"))
        response.setdefault("Cross-Origin-Opener-Policy", getattr(settings, "SECURITY_CROSS_ORIGIN_OPENER_POLICY", "same-origin"))
        return response
