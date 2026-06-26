"""Tenant custom-domain management for P8 launch readiness.

The module is deliberately provider-agnostic. It gives institutions concrete DNS
instructions immediately, records verification state, and can verify either via
operator-supplied observed DNS values or via dnspython when that optional package
is present in the runtime.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Tenant, TenantDomain

_DOMAIN_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


@dataclass(frozen=True)
class DomainValidationResult:
    domain: str
    is_www: bool
    apex_domain: str


def normalize_domain(raw: str) -> str:
    value = (raw or "").strip().lower()
    value = value.removeprefix("https://").removeprefix("http://")
    value = value.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if ":" in value:
        value = value.split(":", 1)[0]
    return value.rstrip(".")


def validate_custom_domain(raw: str) -> DomainValidationResult:
    domain = normalize_domain(raw)
    if not domain:
        raise ValueError("Domain is required.")
    if "*" in domain or "_" in domain:
        raise ValueError("Use a concrete public hostname. Wildcards and underscores are not valid website domains.")
    if len(domain) > 253:
        raise ValueError("Domain is too long.")
    labels = domain.split(".")
    if len(labels) < 2:
        raise ValueError("Enter a full domain such as college.edu.in or www.college.edu.in.")
    if any(not _DOMAIN_LABEL_RE.match(label) for label in labels):
        raise ValueError("Domain contains an invalid DNS label.")
    base_domain = settings.PLATFORM_BASE_DOMAIN.lower().strip(".")
    if domain == base_domain or domain.endswith(f".{base_domain}"):
        raise ValueError("Platform subdomains are managed automatically; add only an institution-owned custom domain here.")
    idna_domain = domain.encode("idna").decode("ascii")
    is_www = idna_domain.startswith("www.")
    apex_domain = idna_domain[4:] if is_www else idna_domain
    return DomainValidationResult(domain=idna_domain, is_www=is_www, apex_domain=apex_domain)


def verification_host(domain: str) -> str:
    prefix = settings.DOMAIN_TXT_RECORD_PREFIX.strip().strip(".") or "_hei-verify"
    return f"{prefix}.{domain}"


def expected_cname_target() -> str:
    return settings.DOMAIN_CNAME_TARGET.strip().lower().rstrip(".")


def build_domain_instructions(domain: TenantDomain) -> dict:
    token = domain.verification_token or ""
    cname_target = domain.expected_cname_target or expected_cname_target()
    txt_host = verification_host(domain.domain)
    records = []
    if domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN:
        records.append({
            "type": "TXT",
            "host": txt_host,
            "value": token,
            "purpose": "Proves that the institution controls this domain.",
            "required_for_verification": True,
        })
        records.append({
            "type": "CNAME" if domain.domain.startswith("www.") else "ALIAS/ANAME or CNAME flattening",
            "host": domain.domain,
            "value": cname_target,
            "purpose": "Routes visitor traffic to the SaaS public website edge.",
            "required_for_verification": False,
        })
    return {
        "mode": "automatic_subdomain" if domain.domain_type == TenantDomain.DomainType.SUBDOMAIN else "custom_domain",
        "txt_record_host": txt_host if domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN else "",
        "txt_record_value": token if domain.domain_type == TenantDomain.DomainType.CUSTOM_DOMAIN else "",
        "cname_target": cname_target,
        "records": records,
        "redirect_modes": [choice[0] for choice in TenantDomain.RedirectMode.choices],
        "ssl": {
            "provider": getattr(settings, "DOMAIN_SSL_PROVIDER", "platform_managed"),
            "status": domain.ssl_status,
            "note": "SSL is marked active after DNS is verified and the edge provider provisions the certificate.",
        },
        "local_note": "For local development, use the tenant slug URL. Custom-domain DNS only works after deployment and DNS propagation.",
    }


def ensure_subdomain_fallback(tenant: Tenant) -> TenantDomain:
    domain = f"{tenant.slug}.{settings.PLATFORM_BASE_DOMAIN}".lower().rstrip(".")
    has_primary = TenantDomain.objects.filter(tenant=tenant, is_primary=True).exists()
    obj, created = TenantDomain.objects.get_or_create(
        tenant=tenant,
        domain=domain,
        defaults={
            "domain_type": TenantDomain.DomainType.SUBDOMAIN,
            "is_primary": not has_primary,
            "verification_status": TenantDomain.VerificationStatus.VERIFIED,
            "ssl_status": TenantDomain.SSLStatus.ACTIVE,
            "verified_at": timezone.now(),
            "expected_cname_target": expected_cname_target(),
        },
    )
    if not created and obj.domain_type != TenantDomain.DomainType.SUBDOMAIN:
        return obj
    changed = []
    if obj.verification_status != TenantDomain.VerificationStatus.VERIFIED:
        obj.verification_status = TenantDomain.VerificationStatus.VERIFIED
        obj.verified_at = timezone.now()
        changed.extend(["verification_status", "verified_at"])
    if obj.ssl_status != TenantDomain.SSLStatus.ACTIVE:
        obj.ssl_status = TenantDomain.SSLStatus.ACTIVE
        changed.append("ssl_status")
    if not obj.expected_cname_target:
        obj.expected_cname_target = expected_cname_target()
        changed.append("expected_cname_target")
    if not has_primary and not obj.is_primary:
        obj.is_primary = True
        changed.append("is_primary")
    if changed:
        obj.save(update_fields=[*changed, "updated_at"])
    return obj


@transaction.atomic
def create_custom_domain(tenant: Tenant, raw_domain: str, *, make_primary: bool = False, redirect_mode: str = TenantDomain.RedirectMode.NONE) -> TenantDomain:
    validated = validate_custom_domain(raw_domain)
    domain = TenantDomain.objects.create(
        tenant=tenant,
        domain=validated.domain,
        domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
        is_primary=False,
        verification_status=TenantDomain.VerificationStatus.PENDING,
        verification_method=TenantDomain.VerificationMethod.DNS_TXT,
        expected_cname_target=expected_cname_target(),
        ssl_status=TenantDomain.SSLStatus.PENDING,
        redirect_mode=redirect_mode or TenantDomain.RedirectMode.NONE,
    )
    if make_primary and domain.verification_status == TenantDomain.VerificationStatus.VERIFIED:
        set_primary_domain(domain)
    return domain


@transaction.atomic
def set_primary_domain(domain: TenantDomain) -> TenantDomain:
    if domain.verification_status != TenantDomain.VerificationStatus.VERIFIED:
        raise ValueError("Only a verified domain can be made primary.")
    TenantDomain.objects.filter(tenant=domain.tenant, is_primary=True).exclude(id=domain.id).update(is_primary=False)
    domain.is_primary = True
    domain.save(update_fields=["is_primary", "updated_at"])
    return domain


def _txt_matches(values: Iterable[str], expected: str) -> bool:
    expected = (expected or "").strip().strip('"')
    for value in values:
        if (value or "").strip().strip('"') == expected:
            return True
    return False


def _cname_matches(value: str, expected: str) -> bool:
    return (value or "").strip().lower().rstrip(".") == (expected or "").strip().lower().rstrip(".")


def _resolve_txt(host: str) -> list[str]:
    try:
        import dns.resolver  # type: ignore
    except Exception:
        return []
    try:
        answers = dns.resolver.resolve(host, "TXT")
    except Exception:
        return []
    values = []
    for answer in answers:
        strings = getattr(answer, "strings", [])
        if strings:
            values.append("".join(part.decode("utf-8", "ignore") for part in strings))
        else:
            values.append(str(answer).strip('"'))
    return values


def _resolve_cname(host: str) -> str:
    try:
        import dns.resolver  # type: ignore
    except Exception:
        return ""
    try:
        answers = dns.resolver.resolve(host, "CNAME")
    except Exception:
        return ""
    for answer in answers:
        return str(answer.target).rstrip(".")
    return ""


@transaction.atomic
def verify_domain(
    domain: TenantDomain,
    *,
    observed_txt_values: Iterable[str] | None = None,
    observed_cname_target: str = "",
    force: bool = False,
) -> tuple[TenantDomain, dict]:
    now = timezone.now()
    domain.verification_attempts += 1
    domain.last_checked_at = now
    domain.expected_cname_target = domain.expected_cname_target or expected_cname_target()

    if domain.domain_type == TenantDomain.DomainType.SUBDOMAIN:
        domain.verification_status = TenantDomain.VerificationStatus.VERIFIED
        domain.verified_at = domain.verified_at or now
        domain.ssl_status = TenantDomain.SSLStatus.ACTIVE
        domain.failure_reason = ""
        domain.save()
        return domain, {"matched": True, "method": "automatic_subdomain"}

    expected_txt = domain.verification_token
    txt_values = list(observed_txt_values or [])
    cname_value = observed_cname_target or ""
    if not txt_values:
        txt_values = _resolve_txt(verification_host(domain.domain))
    if not cname_value:
        cname_value = _resolve_cname(domain.domain)

    txt_ok = _txt_matches(txt_values, expected_txt)
    cname_ok = _cname_matches(cname_value, domain.expected_cname_target) if cname_value else False
    allow_observed = getattr(settings, "DOMAIN_VERIFICATION_ALLOW_OBSERVED_VALUES", True)

    if force:
        txt_ok = True
    if txt_ok and (allow_observed or not observed_txt_values):
        domain.verification_status = TenantDomain.VerificationStatus.VERIFIED
        domain.verified_at = domain.verified_at or now
        domain.failure_reason = ""
        domain.ssl_status = TenantDomain.SSLStatus.PROVISIONING if domain.ssl_status != TenantDomain.SSLStatus.ACTIVE else domain.ssl_status
    else:
        domain.verification_status = TenantDomain.VerificationStatus.FAILED
        domain.failure_reason = "DNS TXT verification token was not found. Keep the DNS record in place and retry after propagation."
    domain.provider_status = {
        **(domain.provider_status or {}),
        "last_dns_check": {
            "txt_host": verification_host(domain.domain),
            "expected_txt": expected_txt,
            "observed_txt_values": txt_values,
            "expected_cname": domain.expected_cname_target,
            "observed_cname": cname_value,
            "txt_ok": txt_ok,
            "cname_ok": cname_ok,
            "checked_at": now.isoformat(),
            "forced": force,
        },
    }
    domain.save()
    return domain, domain.provider_status["last_dns_check"]
