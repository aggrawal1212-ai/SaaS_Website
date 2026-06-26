from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, NotFound

from apps.tenants.models import Tenant, TenantSettings, TenantTheme
from apps.website_config.models import WebsiteConfig


class PublicSiteMaintenance(APIException):
    status_code = 503
    default_code = "site_under_maintenance"
    default_detail = "This institution website is temporarily under maintenance."


def tenant_settings_or_defaults(tenant: Tenant) -> TenantSettings:
    """Return settings without creating records from public/read endpoints."""

    settings = TenantSettings.objects.filter(tenant=tenant).first()
    if settings is not None:
        return settings
    return TenantSettings(tenant=tenant)


def tenant_theme_or_defaults(tenant: Tenant) -> TenantTheme:
    """Return theme without creating records from public/read endpoints."""

    theme = TenantTheme.objects.filter(tenant=tenant).first()
    if theme is not None:
        return theme
    return TenantTheme(tenant=tenant)


def get_public_tenant_or_raise(tenant_slug: str) -> Tenant:
    tenant = get_object_or_404(Tenant, slug=tenant_slug, status=Tenant.Status.ACTIVE)
    tenant_settings = tenant_settings_or_defaults(tenant)
    if not tenant_settings.public_site_enabled:
        raise NotFound("This institution website is not publicly available.")

    website_config = WebsiteConfig.objects.filter(tenant=tenant).first()
    if website_config is not None and website_config.maintenance_mode:
        detail = website_config.maintenance_message.strip() or PublicSiteMaintenance.default_detail
        raise PublicSiteMaintenance(detail=detail)
    return tenant
