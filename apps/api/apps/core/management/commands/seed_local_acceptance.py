"""Seed deterministic local users/data required by the local acceptance suite.

This command is intentionally local-development oriented. It creates the demo
public tenant through seed_demo_local, then guarantees one platform staff login
and one tenant admin login with known credentials for Playwright smoke tests.
It is idempotent and safe to re-run after replacing the source ZIP.
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import TenantUserMembership, User
from apps.rbac.models import MembershipRole, Role
from apps.tenants.models import Tenant
from apps.website_config.sample_sites import prepare_institution_type_sample_sites

LOCAL_ACCEPTANCE_PASSWORD = "Demo@12345"
LOCAL_PLATFORM_ADMIN_EMAIL = "platform-admin@example.com"
LOCAL_TENANT_ADMIN_EMAIL = "demo-admin@example.com"
LOCAL_TENANT_SLUG = "demo"


class Command(BaseCommand):
    help = "Seed deterministic local acceptance users and demo tenant data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=LOCAL_ACCEPTANCE_PASSWORD,
            help="Password to set for local acceptance users. Defaults to Demo@12345.",
        )

    def handle(self, *args, **options):
        password = options["password"]
        call_command("seed_demo_local", verbosity=0)
        sample_results = prepare_institution_type_sample_sites(
            apply=True,
            force_update_existing=False,
        )

        with transaction.atomic():
            platform_user = self._ensure_platform_admin(password)
            tenant_user = self._ensure_tenant_admin(password)

        self.stdout.write(self.style.SUCCESS("Local acceptance data seeded."))
        self.stdout.write("Public tenant slug: demo")
        self.stdout.write("Public URL: http://localhost:3000/demo")
        self.stdout.write("Login URL: http://localhost:3000/auth/login")
        self.stdout.write(f"Platform admin: {platform_user.email} / {password}")
        self.stdout.write(f"Tenant admin: {tenant_user.email} / {password}")
        self.stdout.write("PowerShell E2E environment, if you want to override Docker Compose defaults:")
        self.stdout.write(f"$env:E2E_ADMIN_EMAIL='{LOCAL_PLATFORM_ADMIN_EMAIL}'")
        self.stdout.write(f"$env:E2E_ADMIN_PASSWORD='{password}'")
        self.stdout.write(f"$env:E2E_TENANT_ADMIN_EMAIL='{LOCAL_TENANT_ADMIN_EMAIL}'")
        self.stdout.write(f"$env:E2E_TENANT_ADMIN_PASSWORD='{password}'")
        self.stdout.write(f"$env:E2E_PUBLIC_TENANT_SLUG='{LOCAL_TENANT_SLUG}'")
        self.stdout.write("Sample public sites prepared: " + ", ".join(item.slug for item in sample_results))

    def _ensure_platform_admin(self, password):
        user, _ = User.objects.get_or_create(
            email=LOCAL_PLATFORM_ADMIN_EMAIL,
            defaults={
                "full_name": "Local Platform Admin",
                "is_active": True,
                "is_staff": True,
                "is_platform_staff": True,
                "is_superuser": True,
                "email_verified_at": timezone.now(),
            },
        )
        changed_fields = []
        desired_values = {
            "full_name": "Local Platform Admin",
            "is_active": True,
            "is_staff": True,
            "is_platform_staff": True,
            "is_superuser": True,
        }
        if user.email_verified_at is None:
            user.email_verified_at = timezone.now()
            changed_fields.append("email_verified_at")
        for field, value in desired_values.items():
            if getattr(user, field) != value:
                setattr(user, field, value)
                changed_fields.append(field)
        user.set_password(password)
        changed_fields.extend(["password", "updated_at"])
        user.save(update_fields=sorted(set(changed_fields)))
        return user

    def _ensure_tenant_admin(self, password):
        tenant = Tenant.objects.get(slug=LOCAL_TENANT_SLUG)
        user, _ = User.objects.get_or_create(
            email=LOCAL_TENANT_ADMIN_EMAIL,
            defaults={
                "full_name": "Demo Tenant Admin",
                "is_active": True,
                "is_staff": False,
                "is_platform_staff": False,
                "is_superuser": False,
                "email_verified_at": timezone.now(),
            },
        )
        changed_fields = []
        desired_values = {
            "full_name": "Demo Tenant Admin",
            "is_active": True,
            "is_staff": False,
            "is_platform_staff": False,
            "is_superuser": False,
        }
        if user.email_verified_at is None:
            user.email_verified_at = timezone.now()
            changed_fields.append("email_verified_at")
        for field, value in desired_values.items():
            if getattr(user, field) != value:
                setattr(user, field, value)
                changed_fields.append(field)
        user.set_password(password)
        changed_fields.extend(["password", "updated_at"])
        user.save(update_fields=sorted(set(changed_fields)))

        membership, _ = TenantUserMembership.objects.update_or_create(
            tenant=tenant,
            user=user,
            defaults={
                "status": TenantUserMembership.Status.ACTIVE,
                "membership_type": TenantUserMembership.MembershipType.STAFF,
                "designation": "Tenant Admin",
            },
        )
        role = Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True)
        MembershipRole.objects.get_or_create(membership=membership, role=role)

        profile = getattr(tenant, "onboarding_profile", None)
        if profile and (profile.login_access_code_required or profile.login_access_code_hash):
            profile.login_access_code_required = False
            profile.login_access_code_hash = ""
            profile.save(update_fields=["login_access_code_required", "login_access_code_hash", "updated_at"])
        return user
