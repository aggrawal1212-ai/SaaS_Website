"""Domain-aware public URL helpers for launched institution websites.

The platform supports two public routing shapes:

1. Local/platform-base path routing: https://platform.example/tenant-slug/...
2. Verified custom or subdomain routing: https://college.edu.in/...

Backend SEO files and frontend metadata should use this module rather than
hard-coding /{tenant.slug}. It intentionally trusts forwarded host headers only
when that host resolves to a verified TenantDomain for the same active tenant.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlparse

from django.conf import settings

from apps.tenants.models import Tenant, TenantDomain


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


@dataclass(frozen=True)
class TenantPublicUrlContext:
    tenant: Tenant
    primary_domain: TenantDomain | None
    request_domain: TenantDomain | None
    base_url: str
    route_strategy: str
    route_prefix: str

    def url(self, path: str = "") -> str:
        clean_path = (path or "").strip()
        if clean_path.startswith("http://") or clean_path.startswith("https://"):
            return clean_path
        clean_path = clean_path.strip("/")
        if not clean_path:
            return self.base_url
        return f"{self.base_url}/{quote(clean_path, safe='/#?=&:%')}"


def _frontend_base_url() -> str:
    return (getattr(settings, "FRONTEND_BASE_URL", "") or "http://localhost:3000").rstrip("/")


def _frontend_host() -> str:
    parsed = urlparse(_frontend_base_url())
    return (parsed.hostname or "").lower()


def _is_local_frontend() -> bool:
    host = _frontend_host()
    return host in _LOCAL_HOSTS or host.endswith(".localhost")


def normalize_public_host(raw_host: str) -> str:
    value = (raw_host or "").strip().lower()
    value = value.removeprefix("https://").removeprefix("http://")
    value = value.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if value.startswith("[") and "]" in value:
        return value[1:value.index("]")]
    if ":" in value:
        value = value.split(":", 1)[0]
    return value.rstrip(".")


def _scheme_from_request(request=None, *, default: str = "https") -> str:
    if request is None:
        return default
    forwarded_proto = request.headers.get("X-Public-Proto") or request.headers.get("X-Forwarded-Proto")
    if forwarded_proto:
        scheme = forwarded_proto.split(",", 1)[0].strip().lower()
        if scheme in {"http", "https"}:
            return scheme
    try:
        return "https" if request.is_secure() else "http"
    except Exception:
        return default


def _host_from_request(request=None) -> str:
    if request is None:
        return ""
    return normalize_public_host(
        request.headers.get("X-Public-Host")
        or request.headers.get("X-Forwarded-Host")
        or request.get_host()
    )


def _verified_domain_for_host(host: str) -> TenantDomain | None:
    host = normalize_public_host(host)
    if not host:
        return None
    base_domain = getattr(settings, "PLATFORM_BASE_DOMAIN", "").lower().strip(".")
    if base_domain and host.endswith(f".{base_domain}"):
        slug = host[: -(len(base_domain) + 1)]
        tenant = Tenant.objects.filter(slug=slug, status=Tenant.Status.ACTIVE).first()
        if tenant is None:
            return None
        return (
            TenantDomain.objects.select_related("tenant")
            .filter(
                tenant=tenant,
                domain=host,
                domain_type=TenantDomain.DomainType.SUBDOMAIN,
                verification_status=TenantDomain.VerificationStatus.VERIFIED,
            )
            .first()
        )
    return (
        TenantDomain.objects.select_related("tenant")
        .filter(
            domain=host,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
            tenant__status=Tenant.Status.ACTIVE,
        )
        .first()
    )


def resolve_public_host(raw_host: str) -> TenantPublicUrlContext | None:
    domain = _verified_domain_for_host(raw_host)
    if domain is None:
        return None
    return tenant_public_url_context(domain.tenant, request_domain=domain)


def primary_public_domain(tenant: Tenant) -> TenantDomain | None:
    return (
        TenantDomain.objects.filter(
            tenant=tenant,
            is_primary=True,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
        )
        .order_by("domain_type", "domain")
        .first()
    )


def tenant_public_url_context(
    tenant: Tenant,
    *,
    request=None,
    request_domain: TenantDomain | None = None,
) -> TenantPublicUrlContext:
    primary_domain = primary_public_domain(tenant)
    host = _host_from_request(request)
    if request_domain is None and host:
        candidate = _verified_domain_for_host(host)
        if candidate is not None and candidate.tenant_id == tenant.id:
            request_domain = candidate

    selected_domain = primary_domain or request_domain
    if request_domain is not None and (primary_domain is None or request_domain.is_primary):
        selected_domain = request_domain
    if selected_domain is not None and (selected_domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN or not _is_local_frontend()):
        # Canonical URLs for verified public domains should be HTTPS by default.
        # Use request scheme only when the current public host itself was verified
        # and forwarded to the API, mainly for local/staging edge tests.
        scheme = _scheme_from_request(request) if request_domain is not None else "https"
        if selected_domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN:
            scheme = "https"
        base_url = f"{scheme}://{selected_domain.domain}".rstrip("/")
        return TenantPublicUrlContext(
            tenant=tenant,
            primary_domain=primary_domain,
            request_domain=request_domain,
            base_url=base_url,
            route_strategy="domain_root",
            route_prefix="",
        )

    # Local development and any deployment without a verified domain stay on the
    # platform path shape to preserve existing /{tenantSlug} routes.
    base_url = f"{_frontend_base_url()}/{quote(tenant.slug)}"
    return TenantPublicUrlContext(
        tenant=tenant,
        primary_domain=primary_domain,
        request_domain=request_domain,
        base_url=base_url,
        route_strategy="platform_slug_path",
        route_prefix=f"/{tenant.slug}",
    )


def tenant_public_url(tenant: Tenant, path: str = "", *, request=None) -> str:
    return tenant_public_url_context(tenant, request=request).url(path)


def public_url_payload(tenant: Tenant, *, request=None) -> dict[str, object]:
    context = tenant_public_url_context(tenant, request=request)
    custom_domains = list(
        TenantDomain.objects.filter(
            tenant=tenant,
            domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
        ).order_by("-is_primary", "domain")
    )
    return {
        "canonical_base_url": context.base_url,
        "homepage_url": context.url(""),
        "robots_txt_url": context.url("robots.txt"),
        "sitemap_xml_url": context.url("sitemap.xml"),
        "route_strategy": context.route_strategy,
        "route_prefix": context.route_prefix,
        "primary_domain": context.primary_domain.domain if context.primary_domain else "",
        "request_domain": context.request_domain.domain if context.request_domain else "",
        "is_custom_domain_primary": bool(
            context.primary_domain and context.primary_domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN
        ),
        "verified_custom_domains": [domain.domain for domain in custom_domains],
    }
