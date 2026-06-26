"""Verify that a fresh local database has the required platform catalogs.

This command is intentionally read-only by default. Use --seed-platform when
working locally and you want the command to run the explicit seed command before
checking the database. It never mutates data from GET/report/read endpoints.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.disclosures.catalog import COMPLIANCE_FRAMEWORKS, DISCLOSURE_ITEMS, DISCLOSURE_SECTIONS
from apps.disclosures.models import ComplianceFramework, DisclosureItemDefinition, DisclosureSection, TenantDisclosureItem
from apps.modules.catalog import MODULES
from apps.modules.models import Module, TenantModule
from apps.payments.catalog import PAYMENT_GATEWAYS
from apps.payments.models import PaymentGateway, SubscriptionPlan, TenantSubscription
from apps.payments.services import DEFAULT_SUBSCRIPTION_PLANS
from apps.rbac.catalog import PERMISSIONS, ROLES
from apps.rbac.models import MembershipRole, Permission, Role, RolePermission
from apps.security.models import PrivacyPurposeRecord, SecurityControlAssessment
from apps.security.services import DEFAULT_PRIVACY_PURPOSES, DEFAULT_SECURITY_CONTROLS
from apps.tenants.models import Tenant, TenantOnboardingProfile, TenantSettings, TenantTheme
from apps.website_config.models import PageTypeCatalog, WebsiteConfig, WebsiteTemplatePreset
from apps.website_config.services import DEFAULT_PAGE_TYPES, DEFAULT_TEMPLATE_PRESETS


@dataclass(frozen=True)
class Check:
    label: str
    actual: int | str | bool
    expected: int | str
    ok: bool
    detail: str = ""


class Command(BaseCommand):
    help = "Verify local seed/setup catalogs after migrate + seed_platform."

    def add_arguments(self, parser):
        parser.add_argument(
            "--seed-platform",
            action="store_true",
            help="Run seed_platform before verification. This is explicit and local-setup oriented.",
        )
        parser.add_argument(
            "--include-demo",
            action="store_true",
            help="Also verify the deterministic demo tenant created by seed_local_acceptance.",
        )
        parser.add_argument(
            "--tenant",
            default="demo",
            help="Tenant slug to verify when --include-demo is used. Defaults to demo.",
        )
        parser.add_argument(
            "--fail-fast",
            action="store_true",
            help="Stop at the first failed check.",
        )

    def handle(self, *args, **options):
        if options["seed_platform"]:
            self.stdout.write("Running explicit platform seed...")
            call_command("seed_platform", verbosity=0)

        checks = self._platform_checks()
        if options["include_demo"]:
            checks.extend(self._tenant_checks(options["tenant"]))

        failures: list[Check] = []
        for check in checks:
            if check.ok:
                suffix = f" ({check.detail})" if check.detail else ""
                self.stdout.write(self.style.SUCCESS(f"✓ {check.label}: {check.actual} / {check.expected}{suffix}"))
                continue
            failures.append(check)
            suffix = f" ({check.detail})" if check.detail else ""
            self.stdout.write(self.style.ERROR(f"✗ {check.label}: {check.actual} / {check.expected}{suffix}"))
            if options["fail_fast"]:
                raise CommandError(f"Local setup verification failed: {check.label}")

        if failures:
            labels = ", ".join(check.label for check in failures)
            raise CommandError(f"Local setup verification failed for {len(failures)} check(s): {labels}")

        self.stdout.write(self.style.SUCCESS("Local setup verification passed."))
        self.stdout.write("Next: create/login platform superuser at http://localhost:3000/auth/login")

    def _platform_checks(self) -> list[Check]:
        expected_core_modules = sum(1 for _, _, _, is_core in MODULES if is_core)
        expected_optional_modules = sum(1 for _, _, _, is_core in MODULES if not is_core)
        expected_system_roles = len(ROLES)
        expected_framework_codes = {row[0] for row in COMPLIANCE_FRAMEWORKS}
        seeded_framework_codes = set(ComplianceFramework.objects.values_list("code", flat=True))
        role_grant_count = RolePermission.objects.filter(role__tenant__isnull=True).count()

        checks = [
            self._minimum("module catalog", Module.objects.count(), len(MODULES)),
            self._minimum("active core modules", Module.objects.filter(is_core=True, is_active=True).count(), expected_core_modules),
            self._minimum(
                "active optional/future modules",
                Module.objects.filter(is_core=False, is_active=True).count(),
                expected_optional_modules,
                detail="catalog entries only; tenant UI may mark these future/not enabled",
            ),
            self._minimum("permission catalog", Permission.objects.count(), len(PERMISSIONS)),
            self._minimum("system role catalog", Role.objects.filter(tenant__isnull=True, is_system_role=True).count(), expected_system_roles),
            self._minimum("system role grants", role_grant_count, len(PERMISSIONS)),
            Check(
                "compliance framework catalog",
                len(seeded_framework_codes & expected_framework_codes),
                str(len(expected_framework_codes)),
                expected_framework_codes.issubset(seeded_framework_codes),
            ),
            self._minimum("UGC disclosure sections", DisclosureSection.objects.count(), len(DISCLOSURE_SECTIONS)),
            self._minimum("UGC disclosure item definitions", DisclosureItemDefinition.objects.count(), len(DISCLOSURE_ITEMS)),
            self._minimum("website template presets", WebsiteTemplatePreset.objects.filter(is_active=True).count(), len(DEFAULT_TEMPLATE_PRESETS)),
            self._minimum("website page-type catalog", PageTypeCatalog.objects.filter(is_active=True).count(), len(DEFAULT_PAGE_TYPES)),
            self._minimum("payment gateway catalog", PaymentGateway.objects.filter(is_active=True).count(), len(PAYMENT_GATEWAYS)),
            self._minimum("subscription plan catalog", SubscriptionPlan.objects.filter(status=SubscriptionPlan.Status.ACTIVE).count(), len(DEFAULT_SUBSCRIPTION_PLANS)),
            self._minimum("platform security controls", SecurityControlAssessment.objects.filter(scope=SecurityControlAssessment.Scope.PLATFORM, tenant__isnull=True).count(), len(DEFAULT_SECURITY_CONTROLS)),
        ]
        return checks

    def _tenant_checks(self, tenant_slug: str) -> list[Check]:
        tenant = Tenant.objects.filter(slug=tenant_slug, status=Tenant.Status.ACTIVE).first()
        if tenant is None:
            return [Check(f"tenant '{tenant_slug}' exists and is active", 0, "1", False)]

        membership_roles = MembershipRole.objects.filter(membership__tenant=tenant).count()
        checks = [
            Check(f"tenant '{tenant_slug}' exists and is active", 1, "1", True, tenant.name),
            self._exists("tenant settings", lambda: TenantSettings.objects.filter(tenant=tenant).exists()),
            self._exists("tenant theme", lambda: TenantTheme.objects.filter(tenant=tenant).exists()),
            self._exists("tenant onboarding profile", lambda: TenantOnboardingProfile.objects.filter(tenant=tenant).exists()),
            self._exists("tenant website config", lambda: WebsiteConfig.objects.filter(tenant=tenant).exists()),
            self._minimum("tenant module rows", TenantModule.objects.filter(tenant=tenant).count(), Module.objects.filter(is_active=True).count()),
            self._minimum("tenant disclosure checklist", TenantDisclosureItem.objects.filter(tenant=tenant).count(), DisclosureItemDefinition.objects.count()),
            self._minimum("tenant security controls", SecurityControlAssessment.objects.filter(tenant=tenant, scope=SecurityControlAssessment.Scope.TENANT).count(), len(DEFAULT_SECURITY_CONTROLS)),
            self._minimum("tenant privacy purposes", PrivacyPurposeRecord.objects.filter(tenant=tenant).count(), len(DEFAULT_PRIVACY_PURPOSES)),
            self._minimum("tenant membership roles", membership_roles, 1),
            self._minimum("tenant subscription rows", TenantSubscription.objects.filter(tenant=tenant).count(), 1),
        ]
        return checks

    @staticmethod
    def _minimum(label: str, actual: int, expected: int, detail: str = "") -> Check:
        return Check(label=label, actual=actual, expected=str(expected), ok=actual >= expected, detail=detail)

    @staticmethod
    def _exists(label: str, probe: Callable[[], bool]) -> Check:
        ok = bool(probe())
        return Check(label=label, actual="yes" if ok else "no", expected="yes", ok=ok)
