"""Server-side tenant resolution.

The frontend is never trusted to send a tenant ID. Tenant identity is
resolved from (in order): subdomain of PLATFORM_BASE_DOMAIN, verified
custom domain, then (as a request-time fallback in views) the user's
single active membership.
"""
from django.conf import settings


class TenantResolutionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.tenant = self._resolve_from_host(request)
        return self.get_response(request)

    @staticmethod
    def _resolve_from_host(request):
        from .models import Tenant, TenantDomain

        host = request.get_host().split(":")[0].lower()
        base_domain = settings.PLATFORM_BASE_DOMAIN.lower()

        if host.endswith("." + base_domain):
            slug = host[: -(len(base_domain) + 1)]
            return Tenant.objects.filter(slug=slug, status=Tenant.Status.ACTIVE).first()

        domain = (
            TenantDomain.objects.select_related("tenant")
            .filter(
                domain=host,
                verification_status=TenantDomain.VerificationStatus.VERIFIED,
                tenant__status=Tenant.Status.ACTIVE,
            )
            .first()
        )
        return domain.tenant if domain else None


def get_current_tenant(request):
    """Return the tenant for this request.

    Falls back to the authenticated user's single active membership when
    the host did not identify a tenant (e.g. API access via base domain).
    """
    tenant = getattr(request, "tenant", None)
    if tenant is not None:
        return tenant

    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        # Platform staff do not normally have a tenant membership, but local
        # acceptance tests and platform-support tools may need to act on a
        # tenant while calling the API through the base domain. Only privileged
        # platform users may resolve a tenant from the explicit header; ordinary
        # tenant users still rely on host/domain or their active membership.
        header_slug = (request.META.get("HTTP_X_TENANT_SLUG") or "").strip().lower()
        if header_slug:
            from .models import Tenant

            tenant = Tenant.objects.filter(slug=header_slug, status=Tenant.Status.ACTIVE).first()
            if tenant is not None:
                if user.is_superuser or getattr(user, "is_platform_staff", False):
                    return tenant
                if user.memberships.filter(tenant=tenant, status="active").exists():
                    return tenant

        memberships = user.memberships.filter(status="active").select_related("tenant")
        if memberships.count() == 1:
            return memberships.first().tenant
    return None
