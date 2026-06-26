from rest_framework import serializers

from .domain_management import build_domain_instructions, normalize_domain
from .models import Tenant, TenantActivationRequest, TenantDomain, TenantOnboardingProfile, TenantSettings, TenantTheme


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = [
            "id", "name", "short_name", "slug", "institution_type", "status",
            "primary_email", "primary_phone", "address", "city", "state", "country",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "status", "created_at", "updated_at"]


class TenantDomainSerializer(serializers.ModelSerializer):
    dns_instructions = serializers.SerializerMethodField()
    can_make_primary = serializers.SerializerMethodField()

    class Meta:
        model = TenantDomain
        fields = [
            "id", "domain", "domain_type", "is_primary", "verification_status",
            "verification_method", "verification_token", "verification_attempts",
            "last_checked_at", "verified_at", "failure_reason", "expected_cname_target",
            "ssl_status", "ssl_last_checked_at", "ssl_failure_reason", "redirect_mode",
            "is_https_enforced", "provider_status", "dns_instructions", "can_make_primary",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "domain", "domain_type", "verification_status", "verification_method",
            "verification_token", "verification_attempts", "last_checked_at", "verified_at",
            "failure_reason", "expected_cname_target", "ssl_status", "ssl_last_checked_at",
            "ssl_failure_reason", "provider_status", "dns_instructions", "can_make_primary",
            "created_at", "updated_at",
        ]

    def get_dns_instructions(self, obj):
        return build_domain_instructions(obj)

    def get_can_make_primary(self, obj):
        return obj.verification_status == TenantDomain.VerificationStatus.VERIFIED and not obj.is_primary


class TenantDomainCreateSerializer(serializers.Serializer):
    domain = serializers.CharField(max_length=255)
    make_primary = serializers.BooleanField(default=False, required=False)
    redirect_mode = serializers.ChoiceField(choices=TenantDomain.RedirectMode.choices, default=TenantDomain.RedirectMode.NONE, required=False)

    def validate_domain(self, value):
        # Full validation is performed by the domain service. Normalisation here
        # gives DRF duplicate checks a predictable value and improves error output.
        return normalize_domain(value)


class TenantDomainUpdateSerializer(serializers.ModelSerializer):
    make_primary = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = TenantDomain
        fields = ["is_primary", "make_primary", "redirect_mode", "is_https_enforced"]


class TenantDomainVerificationSerializer(serializers.Serializer):
    observed_txt_values = serializers.ListField(child=serializers.CharField(allow_blank=True), required=False, default=list)
    observed_cname_target = serializers.CharField(required=False, allow_blank=True, default="")
    force = serializers.BooleanField(required=False, default=False)


class TenantSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantSettings
        fields = [
            "id", "default_language", "supported_languages", "timezone",
            "academic_year_start_month", "public_site_enabled", "search_enabled",
        ]
        read_only_fields = ["id"]


class TenantThemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantTheme
        fields = [
            "id", "logo_file", "favicon_file", "primary_color", "secondary_color",
            "accent_color", "font_family", "homepage_layout_key", "custom_css",
        ]
        read_only_fields = ["id"]

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.template.defaultfilters import slugify
from apps.accounts.models import TenantUserMembership, User
from apps.rbac.models import MembershipRole, Role
from apps.modules.access_profiles import (
    LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES,
    FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES,
    allowed_feature_codes_for_institution_type,
    invalid_feature_codes_for_institution_type,
    normalize_onboarding_feature_codes,
)
from apps.modules.services import apply_onboarding_feature_access, ensure_tenant_modules
from apps.website_config.services import apply_preset_to_tenant, ensure_system_presets, ensure_website_config


class TenantOnboardingSerializer(serializers.Serializer):
    """Platform-staff workflow: create one institution and its master admin login."""

    name = serializers.CharField(max_length=255)
    short_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    slug = serializers.SlugField(max_length=100)
    institution_type = serializers.ChoiceField(choices=Tenant.InstitutionType.choices, default=Tenant.InstitutionType.UNIVERSITY)
    primary_email = serializers.EmailField(required=False, allow_blank=True)
    primary_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    state = serializers.CharField(max_length=100, required=False, allow_blank=True)
    country = serializers.CharField(max_length=64, required=False, default="India")
    admin_full_name = serializers.CharField(max_length=255)
    admin_email = serializers.EmailField()
    admin_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    admin_password = serializers.CharField(write_only=True, min_length=8)
    preset_key = serializers.CharField(max_length=64, default="university_classic", required=False)
    activate_now = serializers.BooleanField(default=True, required=False)
    onboarding_mode = serializers.ChoiceField(choices=TenantOnboardingProfile.OnboardingMode.choices, default=TenantOnboardingProfile.OnboardingMode.PLATFORM_ASSISTED, required=False)
    wizard_preset_key = serializers.CharField(max_length=96, default="state_university_complete", required=False)
    selected_feature_codes = serializers.ListField(child=serializers.CharField(max_length=64), required=False, allow_empty=True)
    admin_access_code = serializers.CharField(write_only=True, required=False, allow_blank=True, min_length=4, max_length=64)
    admin_access_code_required = serializers.BooleanField(default=True, required=False)
    run_setup_wizard = serializers.BooleanField(default=False, required=False)
    target_launch_date = serializers.DateField(required=False, allow_null=True)
    onboarding_notes = serializers.CharField(required=False, allow_blank=True)

    def validate_slug(self, value):
        normalized = slugify(value)
        if not normalized:
            raise serializers.ValidationError("Enter a usable website slug, for example mcbu or demo-college.")
        if Tenant.objects.filter(slug=normalized).exists():
            raise serializers.ValidationError("This website slug is already used by another institution.")
        return normalized

    def validate_admin_email(self, value):
        email = value.strip().lower()
        existing = User.objects.filter(email__iexact=email).first()
        if existing and (existing.is_superuser or existing.is_platform_staff):
            raise serializers.ValidationError("Use a separate institution master-admin email, not a platform superuser/support email.")
        return email

    def validate_admin_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        tenant_admin_role = Role.objects.filter(code="TENANT_ADMIN", tenant__isnull=True).first()
        if tenant_admin_role is None:
            raise serializers.ValidationError({
                "detail": "Platform seed data is incomplete. Run: python manage.py seed_platform, then retry onboarding."
            })
        institution_type = attrs.get("institution_type") or Tenant.InstitutionType.OTHER
        requested_features = attrs.get("selected_feature_codes")
        if requested_features is None:
            attrs["selected_feature_codes"] = normalize_onboarding_feature_codes(None, institution_type)
        else:
            normalized = []
            invalid = []
            out_of_scope = []
            for raw_code in requested_features:
                code = str(raw_code or "").strip().upper()
                if not code:
                    continue
                if code in FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES:
                    out_of_scope.append(code)
                    continue
                if code not in LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES:
                    invalid.append(code)
                    continue
                if code not in normalized:
                    normalized.append(code)
            type_invalid = invalid_feature_codes_for_institution_type(normalized, institution_type)
            if invalid:
                raise serializers.ValidationError({"selected_feature_codes": f"Unsupported website-builder feature code(s): {', '.join(invalid)}."})
            if out_of_scope:
                raise serializers.ValidationError({"selected_feature_codes": f"These are future/not-enabled ERP or workflow modules and cannot be granted in this local website-builder phase: {', '.join(out_of_scope)}."})
            if type_invalid:
                allowed = ", ".join(allowed_feature_codes_for_institution_type(institution_type))
                raise serializers.ValidationError({"selected_feature_codes": f"Feature(s) not associated with this institution subtype: {', '.join(type_invalid)}. Allowed for {institution_type}: {allowed}."})
            attrs["selected_feature_codes"] = normalize_onboarding_feature_codes(normalized, institution_type)
        access_code = (attrs.get("admin_access_code") or "").strip()
        if attrs.get("admin_access_code_required", True) and not access_code:
            raise serializers.ValidationError({"admin_access_code": "Enter an institution access code for the first master-admin login."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        admin_full_name = validated_data.pop("admin_full_name")
        admin_email = validated_data.pop("admin_email").strip().lower()
        admin_phone = validated_data.pop("admin_phone", "")
        admin_password = validated_data.pop("admin_password")
        preset_key = validated_data.pop("preset_key", "university_classic")
        activate_now = validated_data.pop("activate_now", True)
        onboarding_mode = validated_data.pop("onboarding_mode", TenantOnboardingProfile.OnboardingMode.PLATFORM_ASSISTED)
        wizard_preset_key = validated_data.pop("wizard_preset_key", "state_university_complete")
        selected_feature_codes = validated_data.pop("selected_feature_codes", [])
        admin_access_code = validated_data.pop("admin_access_code", "")
        admin_access_code_required = validated_data.pop("admin_access_code_required", True)
        run_setup_wizard = validated_data.pop("run_setup_wizard", False)
        target_launch_date = validated_data.pop("target_launch_date", None)
        onboarding_notes = validated_data.pop("onboarding_notes", "")

        tenant = Tenant.objects.create(
            status=Tenant.Status.ACTIVE if activate_now else Tenant.Status.ONBOARDING,
            **validated_data,
        )
        TenantSettings.objects.get_or_create(
            tenant=tenant,
            defaults={"default_language": "en", "supported_languages": ["en", "hi"]},
        )
        TenantTheme.objects.get_or_create(tenant=tenant)
        ensure_tenant_modules(tenant)
        applied_feature_codes = apply_onboarding_feature_access(tenant, selected_feature_codes, institution_type=tenant.institution_type, actor=self.context.get("request").user if self.context.get("request") else None)
        config = ensure_website_config(tenant)
        config.site_title = tenant.name
        config.tagline = "Official website"
        config.default_language = "en"
        config.enabled_languages = ["en", "hi"]
        config.default_template_key = preset_key
        config.save(update_fields=["site_title", "tagline", "default_language", "enabled_languages", "default_template_key", "updated_at"])

        user, user_created = User.objects.get_or_create(
            email=admin_email,
            defaults={"full_name": admin_full_name, "phone": admin_phone, "is_active": True},
        )
        user.full_name = admin_full_name
        user.phone = admin_phone
        user.is_active = True
        user.set_password(admin_password)
        user.save()

        membership, _ = TenantUserMembership.objects.update_or_create(
            tenant=tenant,
            user=user,
            defaults={
                "status": TenantUserMembership.Status.ACTIVE,
                "designation": "Master Admin",
                "membership_type": TenantUserMembership.MembershipType.ADMIN,
            },
        )
        tenant_admin_role = Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True)
        MembershipRole.objects.get_or_create(membership=membership, role=tenant_admin_role)

        ensure_system_presets()
        apply_preset_to_tenant(tenant, preset_key, force_update_existing=False)

        from .onboarding import apply_starter_setup_for_tenant, build_tenant_onboarding_handoff, ensure_onboarding_profile

        profile = ensure_onboarding_profile(
            tenant,
            defaults={
                "onboarding_mode": onboarding_mode,
                "lifecycle_status": TenantOnboardingProfile.LifecycleStatus.ACTIVATED if activate_now else TenantOnboardingProfile.LifecycleStatus.SETUP_IN_PROGRESS,
                "requested_by_name": admin_full_name,
                "requested_by_email": tenant.primary_email or admin_email,
                "requested_by_phone": tenant.primary_phone or admin_phone,
                "primary_admin_email": admin_email,
                "wizard_preset_key": wizard_preset_key,
                "design_preset_key": preset_key,
                "selected_feature_codes": list(selected_feature_codes),
                "login_access_code_required": bool(admin_access_code_required and admin_access_code),
                "target_launch_date": target_launch_date,
                "notes": onboarding_notes,
            },
        )
        profile.selected_feature_codes = list(selected_feature_codes)
        if admin_access_code_required:
            profile.set_login_access_code(admin_access_code)
        else:
            profile.set_login_access_code("")
        profile.save(update_fields=["selected_feature_codes", "login_access_code_required", "login_access_code_hash", "updated_at"])

        if run_setup_wizard:
            apply_starter_setup_for_tenant(
                tenant,
                {
                    "wizard_preset_key": wizard_preset_key,
                    "design_preset_key": preset_key,
                    "site_title": tenant.name,
                    "tagline": tenant.short_name or "Official website",
                    "mark_active": activate_now,
                },
                actor=self.context.get("request").user if self.context.get("request") else None,
            )
        handoff = build_tenant_onboarding_handoff(tenant)

        return {
            "tenant": tenant,
            "admin_user": user,
            "admin_user_was_created": user_created,
            "membership": membership,
            "preset_key": preset_key,
            "selected_feature_codes": list(selected_feature_codes),
            "applied_feature_codes": applied_feature_codes,
            "onboarding_profile": profile,
            "handoff": handoff,
            "login_url": "/auth/login",
            "public_site_url": f"/{tenant.slug}",
        }

    def to_representation(self, instance):
        tenant = instance["tenant"]
        admin_user = instance["admin_user"]
        return {
            "tenant": TenantSerializer(tenant).data,
            "admin_user": {"id": str(admin_user.id), "email": admin_user.email, "full_name": admin_user.full_name, "was_created": bool(instance.get("admin_user_was_created"))},
            "membership_id": str(instance["membership"].id),
            "preset_key": instance["preset_key"],
            "selected_feature_codes": instance.get("selected_feature_codes", []),
            "applied_feature_codes": instance.get("applied_feature_codes", []),
            "onboarding_profile": {
                "id": str(instance["onboarding_profile"].id),
                "onboarding_mode": instance["onboarding_profile"].onboarding_mode,
                "lifecycle_status": instance["onboarding_profile"].lifecycle_status,
                "wizard_preset_key": instance["onboarding_profile"].wizard_preset_key,
                "design_preset_key": instance["onboarding_profile"].design_preset_key,
                "selected_feature_codes": list(instance["onboarding_profile"].selected_feature_codes or []),
                "login_access_code_required": bool(instance["onboarding_profile"].login_access_code_required),
            },
            "login_access_note": "The institution access code is required at login and is not returned by the API.",
            "handoff": instance.get("handoff"),
            "login_url": instance["login_url"],
            "public_site_url": instance["public_site_url"],
        }



class PlatformTenantFeatureAccessUpdateSerializer(serializers.Serializer):
    """Platform-only edit of institution subtype, feature access and login code.

    This is the correction path for already-created institutions.  It does not
    expose the access code value; when a new code is provided we only store its
    hash on TenantOnboardingProfile.
    """

    institution_type = serializers.ChoiceField(choices=Tenant.InstitutionType.choices, required=False)
    selected_feature_codes = serializers.ListField(child=serializers.CharField(max_length=64), required=False, allow_empty=True)
    admin_access_code = serializers.CharField(write_only=True, required=False, allow_blank=True, min_length=4, max_length=64)
    admin_access_code_required = serializers.BooleanField(required=False)
    wizard_preset_key = serializers.CharField(max_length=96, required=False, allow_blank=True)
    design_preset_key = serializers.CharField(max_length=96, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        tenant = self.context.get("tenant")
        current_type = getattr(tenant, "institution_type", Tenant.InstitutionType.COLLEGE)
        institution_type = attrs.get("institution_type") or current_type
        if "selected_feature_codes" in attrs:
            normalized = []
            invalid = []
            out_of_scope = []
            for raw_code in attrs.get("selected_feature_codes") or []:
                code = str(raw_code or "").strip().upper()
                if not code:
                    continue
                if code in FUTURE_OR_OUT_OF_SCOPE_FEATURE_CODES:
                    out_of_scope.append(code)
                    continue
                if code not in LOCAL_WEBSITE_OPTIONAL_FEATURE_CODES:
                    invalid.append(code)
                    continue
                if code not in normalized:
                    normalized.append(code)
            type_invalid = invalid_feature_codes_for_institution_type(normalized, institution_type)
            if invalid:
                raise serializers.ValidationError({"selected_feature_codes": f"Unsupported website-builder feature code(s): {', '.join(invalid)}."})
            if out_of_scope:
                raise serializers.ValidationError({"selected_feature_codes": f"Future/ERP/workflow features cannot be granted here: {', '.join(out_of_scope)}."})
            if type_invalid:
                allowed = ", ".join(allowed_feature_codes_for_institution_type(institution_type))
                raise serializers.ValidationError({"selected_feature_codes": f"Feature(s) not associated with this institution subtype: {', '.join(type_invalid)}. Allowed for {institution_type}: {allowed}."})
            attrs["selected_feature_codes"] = normalize_onboarding_feature_codes(normalized, institution_type)
        return attrs


class TenantOnboardingActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["mark_ready", "activate", "reopen", "block"])
    notes = serializers.CharField(required=False, allow_blank=True)


class TenantStarterSetupSerializer(serializers.Serializer):
    wizard_preset_key = serializers.CharField(max_length=96, required=False, default="state_university_complete")
    design_preset_key = serializers.CharField(max_length=96, required=False, default="university_classic")
    site_title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    tagline = serializers.CharField(max_length=255, required=False, allow_blank=True)
    default_language = serializers.CharField(max_length=16, required=False, default="en")
    enabled_languages = serializers.ListField(child=serializers.CharField(max_length=16), required=False)
    create_navigation = serializers.BooleanField(default=True, required=False)
    create_homepage_sections = serializers.BooleanField(default=True, required=False)
    apply_design_preset = serializers.BooleanField(default=True, required=False)
    publish_pages = serializers.BooleanField(default=False, required=False)
    mark_active = serializers.BooleanField(default=False, required=False)
    enable_search = serializers.BooleanField(default=True, required=False)
    enable_language_switch = serializers.BooleanField(default=True, required=False)
    dry_run = serializers.BooleanField(default=False, required=False)


class TenantActivationRequestCreateSerializer(serializers.Serializer):
    institution_name = serializers.CharField(max_length=255)
    institution_type = serializers.ChoiceField(choices=Tenant.InstitutionType.choices, default=Tenant.InstitutionType.COLLEGE, required=False)
    preferred_slug = serializers.SlugField(max_length=100, required=False, allow_blank=True)
    website_url = serializers.URLField(required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    state = serializers.CharField(max_length=100, required=False, allow_blank=True)
    country = serializers.CharField(max_length=64, required=False, default="India")
    contact_name = serializers.CharField(max_length=255)
    contact_designation = serializers.CharField(max_length=120, required=False, allow_blank=True)
    contact_email = serializers.EmailField()
    contact_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    requested_plan_code = serializers.CharField(max_length=64, required=False, allow_blank=True)
    target_launch_date = serializers.DateField(required=False, allow_null=True)
    message = serializers.CharField(required=False, allow_blank=True)
    consent_contact = serializers.BooleanField()
    consent_terms = serializers.BooleanField()
    honeypot = serializers.CharField(required=False, allow_blank=True, write_only=True)
    wizard_preset_key = serializers.CharField(max_length=96, required=False, allow_blank=True)
    design_preset_key = serializers.CharField(max_length=96, required=False, allow_blank=True)

    def validate_preferred_slug(self, value):
        return slugify(value or "")[:100]

    def validate(self, attrs):
        if not attrs.get("consent_contact"):
            raise serializers.ValidationError({"consent_contact": "Contact consent is required."})
        if not attrs.get("consent_terms"):
            raise serializers.ValidationError({"consent_terms": "Terms/privacy acknowledgement is required."})
        return attrs


class TenantActivationRequestStatusLookupSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=256)


class TenantActivationRequestActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["mark_review", "shortlist", "approve", "reject", "duplicate", "spam", "link_tenant"])
    notes = serializers.CharField(required=False, allow_blank=True)
    tenant_slug = serializers.SlugField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("action") == "link_tenant" and not attrs.get("tenant_slug"):
            raise serializers.ValidationError({"tenant_slug": "tenant_slug is required when linking a request to an existing tenant."})
        return attrs
