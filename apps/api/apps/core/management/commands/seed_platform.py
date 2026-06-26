"""Seed the global platform catalogs: modules, permissions, and system roles.

Idempotent: safe to run repeatedly (uses update_or_create / get_or_create).
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.disclosures.catalog import DEFAULT_DISCLOSURE_FRAMEWORK_CODE, DISCLOSURE_ITEMS, DISCLOSURE_SECTIONS
from apps.disclosures.models import DisclosureItemDefinition, DisclosureSection
from apps.disclosures.services import ensure_checklist, seed_compliance_frameworks
from apps.modules.catalog import MODULES
from apps.modules.models import Module
from apps.modules.services import ensure_tenant_modules
from apps.payments.catalog import PAYMENT_GATEWAYS
from apps.payments.models import PaymentGateway
from apps.payments.services import seed_subscription_plans
from apps.rbac.catalog import PERMISSIONS, ROLE_GRANTS, ROLES
from apps.rbac.models import Permission, Role, RolePermission
from apps.security.services import seed_privacy_purposes, seed_security_controls
from apps.tenants.models import Tenant
from apps.tenants.onboarding import ensure_onboarding_profile
from apps.website_config.services import ensure_page_type_catalog, ensure_system_presets


class Command(BaseCommand):
    help = "Seed module catalog, permission catalog, and system roles."

    @transaction.atomic
    def handle(self, *args, **options):
        for code, name, category, is_core in MODULES:
            Module.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "category": category,
                    "is_core": is_core,
                    "is_active": True,
                },
            )

        permissions = {}
        for code, name, module_code in PERMISSIONS:
            permissions[code], _ = Permission.objects.update_or_create(
                code=code,
                defaults={"name": name, "module_code": module_code},
            )

        for code, name, scope in ROLES:
            role, _ = Role.objects.update_or_create(
                code=code,
                tenant=None,
                defaults={"name": name, "scope": scope, "is_system_role": True},
            )
            grants = ROLE_GRANTS.get(code, [])
            if grants == "__all__":
                grants = list(permissions.keys())
            for permission_code in grants:
                RolePermission.objects.get_or_create(
                    role=role, permission=permissions[permission_code]
                )

        frameworks = seed_compliance_frameworks()
        default_framework = frameworks[DEFAULT_DISCLOSURE_FRAMEWORK_CODE]

        sections = {}
        for code, name, sequence in DISCLOSURE_SECTIONS:
            sections[code], _ = DisclosureSection.objects.update_or_create(
                code=code,
                defaults={
                    "name": name, 
                    "sequence": sequence, 
                    "is_mandatory": True,
                    "framework": default_framework
                },
            )
        for code, section_code, title, sequence, allow_na, content_type in DISCLOSURE_ITEMS:
            DisclosureItemDefinition.objects.update_or_create(
                code=code,
                defaults={
                    "section": sections[section_code],
                    "title": title,
                    "sequence": sequence,
                    "is_mandatory": True,
                    "allow_not_applicable": allow_na,
                    "expected_content_type": content_type,
                },
            )

        for code, name in PAYMENT_GATEWAYS:
            PaymentGateway.objects.update_or_create(
                code=code, defaults={"name": name, "is_active": True}
            )

        seed_subscription_plans()
        seed_security_controls()
        ensure_system_presets()
        ensure_page_type_catalog()

        # Backfill checklists and tenant security/privacy defaults for tenants created before the catalog existed.
        for tenant in Tenant.objects.all():
            ensure_checklist(tenant)
            ensure_tenant_modules(tenant)
            seed_security_controls(tenant=tenant)
            seed_privacy_purposes(tenant=tenant)
            ensure_onboarding_profile(tenant)

        self.stdout.write(self.style.SUCCESS("Platform catalog seeded."))
