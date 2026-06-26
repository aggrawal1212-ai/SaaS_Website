"""No-code sub-admin access templates and RBAC synchronization.

The platform already has a full RBAC engine. This module gives Master Admins a
plain-language website-management layer that generates a tenant-scoped managed
role for each sub-admin and stores optional page/department scope metadata.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.text import slugify

from apps.rbac.models import MembershipRole, Permission, Role, RolePermission

from .models import SubAdminAccessProfile, TenantUserMembership


@dataclass(frozen=True)
class AccessArea:
    key: str
    label: str
    description: str
    permission_codes: tuple[str, ...]
    recommended_template_keys: tuple[str, ...]
    required_feature_code: str | None = None
    feature_note: str = ""


@dataclass(frozen=True)
class AccessTemplate:
    key: str
    label: str
    description: str
    area_keys: tuple[str, ...]
    page_scope: str
    can_review: bool = False
    can_publish: bool = False


BASE_PERMISSIONS = (
    "website.view",
    "website.preview",
)

AREA_CATALOG: tuple[AccessArea, ...] = (
    AccessArea(
        "pages",
        "Website pages",
        "Create and edit selected academic website pages such as About, Department, IQAC, Admission and Contact pages.",
        ("website.pages.edit", "website.blocks.manage", "website.preview"),
        ("website_content_editor", "page_editor"),
    ),
    AccessArea(
        "all_pages",
        "All page creation",
        "Create new website pages and edit all pages. Use this only for trusted content coordinators.",
        ("website.pages.create", "website.pages.edit", "website.blocks.manage", "website.preview"),
        ("website_content_editor",),
    ),
    AccessArea(
        "homepage",
        "Homepage sections",
        "Manage hero banner, quick links, authority messages, statistics and homepage content sections.",
        ("website.homepage.manage", "website.preview"),
        ("website_content_editor", "homepage_manager"),
    ),
    AccessArea(
        "navigation",
        "Menu, footer and quick links",
        "Manage website menus, footer columns, quick links and link groups.",
        ("website.navigation.manage", "website.footer.manage", "website.preview"),
        ("website_content_editor",),
    ),
    AccessArea(
        "branding",
        "Theme and branding",
        "Manage logo, favicon, colours, fonts, header/footer variants and basic public identity.",
        ("website.configure", "website.theme.manage", "tenant.update_theme", "website.preview"),
        (),
    ),
    AccessArea(
        "media",
        "Media and documents",
        "Upload and manage logo files, hero images, gallery images, PDFs, prospectus, syllabus and disclosure files.",
        ("website.documents.manage", "documents.upload", "documents.view_private", "website.preview"),
        ("website_content_editor", "media_manager"),
    ),
    AccessArea(
        "notices",
        "Notices and circulars",
        "Create public notices and circulars for the website notice board.",
        ("website.notices.manage", "notices.create", "website.preview"),
        ("website_content_editor", "notice_manager"),
    ),
    AccessArea(
        "admissions_information",
        "Admissions information",
        "Maintain only public admissions information: dates, brochure links, notices and contact details. This never grants admission application workflow access.",
        ("website.pages.edit", "website.notices.manage", "website.documents.manage", "documents.upload", "website.preview"),
        ("page_editor", "notice_manager", "media_manager"),
        required_feature_code="ADMISSIONS",
        feature_note="Visible only when the platform superuser selected Admissions information for this institution.",
    ),
    AccessArea(
        "gallery",
        "Gallery",
        "Manage public photo albums and gallery images.",
        ("gallery.manage", "documents.upload", "documents.view_private", "website.preview"),
        ("website_content_editor", "media_manager"),
    ),
    AccessArea(
        "departments",
        "Departments and faculty/staff directory",
        "Manage assigned departments, programmes, faculty/staff profile data and department pages.",
        ("academics.manage_departments", "academics.manage_programs", "people.manage_profiles", "website.pages.edit", "website.preview"),
        ("department_manager",),
    ),
    AccessArea(
        "compliance",
        "Accreditation, IQAC and public disclosures",
        "Prepare public disclosure, IQAC, NAAC, NIRF and quality/accreditation pages before approval.",
        ("website.compliance.view", "website.compliance.edit", "disclosures.view", "disclosures.create", "disclosures.edit", "disclosures.submit", "documents.upload", "documents.view_private", "website.preview"),
        ("compliance_assistant",),
        required_feature_code="ACCREDITATION",
        feature_note="Visible only when the platform superuser selected Accreditation / IQAC information for this institution.",
    ),
    AccessArea(
        "communication_gateway",
        "Communication links and announcements",
        "Manage public communication surfaces such as notification-ready links and announcement support. This does not grant bulk messaging automation in this phase.",
        ("notifications.view", "notifications.update", "website.notices.manage", "website.preview"),
        ("notice_manager",),
        required_feature_code="COMMUNICATION_GATEWAY",
        feature_note="Visible only when the platform superuser selected Communication links for this institution.",
    ),
    AccessArea(
        "review",
        "Review queue",
        "Review submitted pages/disclosures and request changes without publishing.",
        ("website.pages.review", "website.compliance.view", "website.preview"),
        ("reviewer",),
    ),
    AccessArea(
        "health",
        "Website health checks",
        "View website readiness, accessibility, localization and link-health reports.",
        ("website.health.view", "website.preview"),
        ("reviewer", "publisher"),
    ),
)

TEMPLATE_CATALOG: tuple[AccessTemplate, ...] = (
    AccessTemplate(
        "website_content_editor",
        "Website content editor",
        "Can maintain the main website content areas, media, notices, homepage, menu and draft pages, but cannot publish.",
        ("all_pages", "homepage", "navigation", "media", "notices", "gallery", "health"),
        SubAdminAccessProfile.PageScope.ALL,
    ),
    AccessTemplate(
        "page_editor",
        "Selected page editor",
        "Can edit only the selected pages assigned by the Master Admin. Useful for a department, cell or committee coordinator.",
        ("pages", "media"),
        SubAdminAccessProfile.PageScope.SELECTED,
    ),
    AccessTemplate(
        "homepage_manager",
        "Homepage manager",
        "Can manage homepage sections and public-style preview but not pages, users, roles or publishing.",
        ("homepage", "media", "health"),
        SubAdminAccessProfile.PageScope.NONE,
    ),
    AccessTemplate(
        "media_manager",
        "Media manager",
        "Can upload and organise public/private website assets, gallery images and files.",
        ("media", "gallery"),
        SubAdminAccessProfile.PageScope.NONE,
    ),
    AccessTemplate(
        "notice_manager",
        "Notice manager",
        "Can create notices and circulars and attach files, but cannot publish final website pages.",
        ("notices", "media"),
        SubAdminAccessProfile.PageScope.NONE,
    ),
    AccessTemplate(
        "department_manager",
        "Department / HoD manager",
        "Can manage assigned department details, people profiles and assigned department pages.",
        ("departments", "media"),
        SubAdminAccessProfile.PageScope.SELECTED,
    ),
    AccessTemplate(
        "compliance_assistant",
        "Compliance assistant",
        "Can prepare disclosure and compliance content for review, without final publishing rights.",
        ("compliance", "media", "health"),
        SubAdminAccessProfile.PageScope.SELECTED,
    ),
    AccessTemplate(
        "reviewer",
        "Reviewer",
        "Can review pages/readiness reports and request changes, but cannot publish.",
        ("review", "health"),
        SubAdminAccessProfile.PageScope.ALL,
        can_review=True,
    ),
    AccessTemplate(
        "publisher",
        "Publisher",
        "Can run final readiness checks and publish approved content. Use carefully.",
        ("review", "health"),
        SubAdminAccessProfile.PageScope.ALL,
        can_review=True,
        can_publish=True,
    ),
)

AREA_BY_KEY = {area.key: area for area in AREA_CATALOG}
TEMPLATE_BY_KEY = {template.key: template for template in TEMPLATE_CATALOG}


def _selected_feature_codes(tenant) -> set[str]:
    from apps.modules.hierarchy import selected_feature_codes_for_tenant

    return set(selected_feature_codes_for_tenant(tenant))


def area_is_available_for_tenant(area: AccessArea, tenant) -> bool:
    if area.required_feature_code is None:
        return True
    return area.required_feature_code in _selected_feature_codes(tenant)


def allowed_area_keys_for_tenant(tenant) -> set[str]:
    return {area.key for area in AREA_CATALOG if area_is_available_for_tenant(area, tenant)}


def _area_disabled_reason(area: AccessArea, tenant) -> str:
    if area.required_feature_code is None:
        return ""
    return f"Requires platform-enabled feature {area.required_feature_code}."


def _template_payload(template: AccessTemplate, tenant) -> dict | None:
    allowed = allowed_area_keys_for_tenant(tenant)
    area_keys = [key for key in template.area_keys if key in allowed]
    if not area_keys:
        return None
    # Feature-specific templates should disappear when their primary feature
    # area is not enabled. Without this guard, a compliance template could still
    # appear with only generic media/health areas after the platform selected
    # Admissions but not Accreditation.
    if template.key == "compliance_assistant" and "compliance" not in allowed:
        return None
    return {
        "key": template.key,
        "label": template.label,
        "description": template.description,
        "area_keys": area_keys,
        "page_scope": template.page_scope,
        "can_review": template.can_review and "review" in allowed,
        "can_publish": template.can_publish,
    }


def subadmin_catalog_payload(tenant):
    from apps.modules.access_profiles import profile_for_institution_type

    selected_features = sorted(_selected_feature_codes(tenant))
    profile = profile_for_institution_type(getattr(tenant, "institution_type", None))
    template_payloads = [payload for template in TEMPLATE_CATALOG if (payload := _template_payload(template, tenant))]
    allowed_area_keys = allowed_area_keys_for_tenant(tenant)
    return {
        "tenant": {
            "id": str(tenant.id),
            "slug": tenant.slug,
            "name": tenant.name,
            "institution_type": tenant.institution_type,
        },
        "institution_profile": {
            "category": profile.category,
            "category_label": profile.category_label,
            "subtype": profile.subtype,
            "subtype_label": profile.subtype_label,
            "allowed_optional_features": list(profile.allowed_optional_features),
        },
        "selected_feature_codes": selected_features,
        "templates": template_payloads,
        "areas": [
            {
                "key": area.key,
                "label": area.label,
                "description": area.description,
                "permission_codes": list(area.permission_codes),
                "recommended_template_keys": list(area.recommended_template_keys),
                "required_feature_code": area.required_feature_code,
                "feature_note": area.feature_note,
            }
            for area in AREA_CATALOG
            if area.key in allowed_area_keys
        ],
        "disabled_areas": [
            {
                "key": area.key,
                "label": area.label,
                "required_feature_code": area.required_feature_code,
                "reason": _area_disabled_reason(area, tenant),
            }
            for area in AREA_CATALOG
            if area.key not in allowed_area_keys
        ],
        "page_scopes": [
            {"value": value, "label": label}
            for value, label in SubAdminAccessProfile.PageScope.choices
        ],
        "scope_note": "Sub-admins can receive only the website-builder areas enabled by the platform superuser for this institution. Platform, ERP, payment, full admissions and exam-management permissions are never granted by this no-code layer.",
        "default_template_key": "page_editor" if any(item["key"] == "page_editor" for item in template_payloads) else (template_payloads[0]["key"] if template_payloads else "custom"),
    }


def normalize_access_payload(data: dict, *, tenant=None) -> dict:
    template_key = str(data.get("access_template_key") or "page_editor").strip() or "page_editor"
    template = TEMPLATE_BY_KEY.get(template_key)
    if template is None and template_key != SubAdminAccessProfile.AccessTemplate.CUSTOM:
        raise ValidationError({"access_template_key": f"Unknown access template: {template_key}"})
    allowed_area_keys = allowed_area_keys_for_tenant(tenant) if tenant is not None else set(AREA_BY_KEY)
    area_keys = data.get("area_keys")
    if not area_keys:
        area_keys = tuple(key for key in (template.area_keys if template else ()) if key in allowed_area_keys)
    normalized_areas = []
    unavailable: list[str] = []
    for key in area_keys:
        key = str(key).strip()
        if key not in AREA_BY_KEY:
            raise ValidationError({"area_keys": f"Unknown access area: {key}"})
        if key not in allowed_area_keys:
            unavailable.append(key)
            continue
        if key not in normalized_areas:
            normalized_areas.append(key)
    if unavailable:
        raise ValidationError({"area_keys": f"Area not enabled by platform feature selection: {', '.join(sorted(unavailable))}"})
    page_scope = str(data.get("page_scope") or (template.page_scope if template else SubAdminAccessProfile.PageScope.SELECTED))
    if page_scope not in dict(SubAdminAccessProfile.PageScope.choices):
        raise ValidationError({"page_scope": f"Unknown page scope: {page_scope}"})
    can_review = bool(data.get("can_review", template.can_review if template else False))
    can_publish = bool(data.get("can_publish", template.can_publish if template else False))
    if can_review and "review" not in allowed_area_keys:
        raise ValidationError({"can_review": "Review access is not available for this institution."})
    return {
        "access_template_key": template_key,
        "area_keys": normalized_areas,
        "page_scope": page_scope,
        "can_review": can_review,
        "can_publish": can_publish,
        "notes": str(data.get("notes") or "").strip(),
    }


def _page_required_feature_code(page) -> str | None:
    page_type_key = str(getattr(page, "page_type_key", "") or "").lower()
    slug = str(getattr(page, "slug", "") or "").lower()
    if page_type_key == "admission_page" or "admission" in slug or "prospectus" in slug:
        return "ADMISSIONS"
    if page_type_key in {"iqac_page", "naac_page", "nirf_page"} or any(token in slug for token in ("iqac", "naac", "nirf", "aqar", "accreditation")):
        return "ACCREDITATION"
    return None


def page_is_assignable_for_tenant(page, tenant) -> bool:
    required = _page_required_feature_code(page)
    if required is None:
        return True
    return required in _selected_feature_codes(tenant)


def filter_assignable_pages_for_tenant(tenant, queryset):
    selected = _selected_feature_codes(tenant)
    qs = queryset
    if "ADMISSIONS" not in selected:
        qs = qs.exclude(page_type_key="admission_page").exclude(slug__icontains="admission").exclude(slug__icontains="prospectus")
    if "ACCREDITATION" not in selected:
        qs = (
            qs.exclude(page_type_key__in=["iqac_page", "naac_page", "nirf_page"])
            .exclude(slug__icontains="iqac")
            .exclude(slug__icontains="naac")
            .exclude(slug__icontains="nirf")
            .exclude(slug__icontains="aqar")
            .exclude(slug__icontains="accreditation")
        )
    return qs


def permission_codes_for_access(area_keys: Iterable[str], *, page_scope: str, can_review: bool, can_publish: bool, tenant=None) -> list[str]:
    allowed_area_keys = allowed_area_keys_for_tenant(tenant) if tenant is not None else set(AREA_BY_KEY)
    area_keys = [key for key in area_keys if key in allowed_area_keys]
    selected_features = _selected_feature_codes(tenant) if tenant is not None else set()
    codes: list[str] = list(BASE_PERMISSIONS)
    for area_key in area_keys:
        area = AREA_BY_KEY.get(area_key)
        if area:
            codes.extend(area.permission_codes)

    if page_scope == SubAdminAccessProfile.PageScope.SELECTED:
        # Selected page editors should not create arbitrary pages unless a
        # broader all_pages area was explicitly selected.
        if "all_pages" not in set(area_keys):
            codes = [code for code in codes if code != "website.pages.create"]
    if page_scope == SubAdminAccessProfile.PageScope.NONE:
        codes = [code for code in codes if not code.startswith("website.pages.") or code == "website.pages.review"]

    if can_review:
        codes.extend(["website.pages.review", "website.compliance.view", "website.preview"])
    if can_publish:
        publish_codes = [
            "website.pages.publish",
            "documents.publish",
            "notices.publish",
            "public_pages.publish",
            "website.rollback",
            "website.health.view",
        ]
        if tenant is None or "ACCREDITATION" in selected_features:
            publish_codes.append("website.compliance.publish")
        codes.extend(publish_codes)
    # Do not let no-code sub-admin presets grant user/role management.
    blocked_prefixes = ("users.", "roles.", "platform.")
    unique = []
    for code in codes:
        if any(code.startswith(prefix) for prefix in blocked_prefixes):
            continue
        if code not in unique:
            unique.append(code)
    return unique


@transaction.atomic
def sync_subadmin_access_profile(profile: SubAdminAccessProfile, *, actor=None) -> SubAdminAccessProfile:
    """Create/update the managed role and assign it to the membership."""

    permission_codes = permission_codes_for_access(
        profile.area_keys or [],
        page_scope=profile.page_scope,
        can_review=profile.can_review,
        can_publish=profile.can_publish,
        tenant=profile.tenant,
    )
    found_permissions = list(Permission.objects.filter(code__in=permission_codes))
    found_codes = {permission.code for permission in found_permissions}
    missing = sorted(set(permission_codes) - found_codes)
    if missing:
        raise ValidationError({"permissions": f"Missing seeded permissions: {', '.join(missing)}. Run seed_platform."})

    role_code = profile.managed_role.code if profile.managed_role_id else f"SUBADMIN_{profile.membership.id.hex[:10].upper()}"
    role_name = f"Sub-admin: {profile.membership.user.full_name}"[:100]
    role, _ = Role.objects.update_or_create(
        tenant=profile.tenant,
        code=role_code,
        defaults={
            "name": role_name,
            "scope": Role.Scope.TENANT,
            "is_system_role": False,
        },
    )
    RolePermission.objects.filter(role=role).delete()
    RolePermission.objects.bulk_create(
        [RolePermission(role=role, permission=permission) for permission in found_permissions],
        ignore_conflicts=True,
    )
    MembershipRole.objects.get_or_create(membership=profile.membership, role=role)
    if profile.managed_role_id != role.id:
        profile.managed_role = role
        if actor:
            profile.updated_by = actor
        profile.save(update_fields=["managed_role", "updated_by", "updated_at"] if actor else ["managed_role", "updated_at"])
    return profile


def membership_has_full_website_access(membership: TenantUserMembership | None) -> bool:
    if membership is None:
        return False
    codes = set(membership.membership_roles.select_related("role").values_list("role__code", flat=True))
    return bool(codes.intersection({"TENANT_ADMIN", "MASTER_SUPER_ADMIN", "MASTER_SUPPORT_ADMIN"}))


def filter_pages_for_subadmin(user, tenant, queryset):
    if not getattr(user, "is_authenticated", False) or tenant is None:
        return queryset.none()
    if getattr(user, "is_superuser", False):
        return queryset
    membership = TenantUserMembership.objects.filter(user=user, tenant=tenant, status=TenantUserMembership.Status.ACTIVE).first()
    if membership is None or membership_has_full_website_access(membership):
        return queryset
    profile = getattr(membership, "sub_admin_access_profile", None)
    if profile is None:
        return queryset.none()
    if profile.page_scope == SubAdminAccessProfile.PageScope.ALL:
        return queryset
    if profile.page_scope == SubAdminAccessProfile.PageScope.SELECTED:
        return queryset.filter(id__in=profile.page_assignments.values_list("id", flat=True))
    return queryset.none()


def department_scope_ids_for_subadmin(user, tenant):
    """Return assigned department IDs when a sub-admin is department-scoped.

    None means the user is not restricted by the no-code sub-admin department
    assignment model. An empty tuple means the user has a department-management
    profile but no assigned departments, so no department-owned objects should
    be visible or editable.
    """
    if not getattr(user, "is_authenticated", False) or tenant is None:
        return ()
    if getattr(user, "is_superuser", False):
        return None
    membership = TenantUserMembership.objects.filter(user=user, tenant=tenant, status=TenantUserMembership.Status.ACTIVE).first()
    if membership is None or membership_has_full_website_access(membership):
        return None
    profile = getattr(membership, "sub_admin_access_profile", None)
    if profile is None:
        return None
    if "departments" not in set(profile.area_keys or []):
        return None
    return tuple(profile.department_assignments.values_list("id", flat=True))


def filter_departments_for_subadmin(user, tenant, queryset):
    department_ids = department_scope_ids_for_subadmin(user, tenant)
    if department_ids is None:
        return queryset
    if not department_ids:
        return queryset.none()
    return queryset.filter(id__in=department_ids)


def filter_programs_for_subadmin(user, tenant, queryset):
    department_ids = department_scope_ids_for_subadmin(user, tenant)
    if department_ids is None:
        return queryset
    if not department_ids:
        return queryset.none()
    return queryset.filter(department_id__in=department_ids)


def filter_people_for_subadmin(user, tenant, queryset):
    department_ids = department_scope_ids_for_subadmin(user, tenant)
    if department_ids is None:
        return queryset
    if not department_ids:
        return queryset.none()
    return queryset.filter(department_id__in=department_ids)


def access_profile_summary(profile: SubAdminAccessProfile) -> dict:
    permission_codes = []
    if profile.managed_role_id:
        permission_codes = list(
            Permission.objects.filter(role_permissions__role=profile.managed_role)
            .order_by("code")
            .values_list("code", flat=True)
        )
    return {
        "id": str(profile.id),
        "access_template_key": profile.access_template_key,
        "area_keys": list(profile.area_keys or []),
        "page_scope": profile.page_scope,
        "can_review": profile.can_review,
        "can_publish": profile.can_publish,
        "notes": profile.notes,
        "managed_role": profile.managed_role.code if profile.managed_role_id else "",
        "permission_codes": permission_codes,
        "assigned_page_count": profile.page_assignments.count(),
        "assigned_department_count": profile.department_assignments.count(),
    }



def active_subadmin_profile_for_user(user, tenant) -> SubAdminAccessProfile | None:
    """Return the no-code sub-admin profile for a scoped tenant user.

    Platform superusers and tenant master admins are intentionally excluded:
    they are governed by role permissions, not by sub-admin object scope.
    """

    if not getattr(user, "is_authenticated", False) or tenant is None:
        return None
    if getattr(user, "is_superuser", False):
        return None
    membership = TenantUserMembership.objects.filter(
        user=user,
        tenant=tenant,
        status=TenantUserMembership.Status.ACTIVE,
    ).first()
    if membership is None or membership_has_full_website_access(membership):
        return None
    return getattr(membership, "sub_admin_access_profile", None)


def is_object_scoped_subadmin(user, tenant) -> bool:
    """True for active tenant users who are not full admins.

    A non-admin user with a manually assigned role but no no-code profile is
    treated as object-scoped with no assigned objects. This prevents a broad
    role from bypassing the page/document/gallery assignment model.
    """

    if not getattr(user, "is_authenticated", False) or tenant is None:
        return False
    if getattr(user, "is_superuser", False):
        return False
    membership = TenantUserMembership.objects.filter(
        user=user,
        tenant=tenant,
        status=TenantUserMembership.Status.ACTIVE,
    ).first()
    if membership is None:
        return False
    return not membership_has_full_website_access(membership)


def user_has_subadmin_area(user, tenant, area_key: str) -> bool:
    if not is_object_scoped_subadmin(user, tenant):
        return True
    profile = active_subadmin_profile_for_user(user, tenant)
    if profile is None:
        return False
    return area_key in set(profile.area_keys or [])


def _subadmin_area_keys(user, tenant) -> set[str]:
    profile = active_subadmin_profile_for_user(user, tenant)
    if profile is None:
        return set()
    return set(profile.area_keys or [])


def _asset_ids_from_value(value) -> set[str]:
    """Collect FileAsset UUID strings from nested structured content."""

    if value is None:
        return set()
    if isinstance(value, dict):
        ids: set[str] = set()
        for key, nested in value.items():
            if key in {"asset_id", "image_asset_id", "file_asset_id", "document_asset_id", "file_asset", "document"}:
                if nested:
                    ids.add(str(nested))
            else:
                ids.update(_asset_ids_from_value(nested))
        return ids
    if isinstance(value, (list, tuple, set)):
        ids: set[str] = set()
        for nested in value:
            ids.update(_asset_ids_from_value(nested))
        return ids
    return set()


def assigned_page_ids_for_subadmin(user, tenant) -> tuple:
    if not is_object_scoped_subadmin(user, tenant):
        return tuple()
    profile = active_subadmin_profile_for_user(user, tenant)
    if profile is None:
        return tuple()
    if profile.page_scope == SubAdminAccessProfile.PageScope.ALL:
        from apps.public_site.models import PublicPage

        return tuple(PublicPage.objects.for_tenant(tenant).values_list("id", flat=True))
    if profile.page_scope == SubAdminAccessProfile.PageScope.SELECTED:
        return tuple(profile.page_assignments.values_list("id", flat=True))
    return tuple()


def file_asset_ids_from_assigned_pages(user, tenant) -> set[str]:
    if not is_object_scoped_subadmin(user, tenant):
        return set()
    page_ids = assigned_page_ids_for_subadmin(user, tenant)
    if not page_ids:
        return set()
    from apps.public_site.models import PublicPage

    asset_ids: set[str] = set()
    for page in PublicPage.objects.for_tenant(tenant).filter(id__in=page_ids).only("structured_content", "layout"):
        asset_ids.update(_asset_ids_from_value(page.structured_content or {}))
        asset_ids.update(_asset_ids_from_value(page.layout or {}))
    return asset_ids


def filter_notices_for_subadmin(user, tenant, queryset):
    if not is_object_scoped_subadmin(user, tenant):
        return queryset
    areas = _subadmin_area_keys(user, tenant)
    if not areas:
        return queryset.none()
    if areas.intersection({"notices", "communication_gateway"}):
        return queryset
    if "admissions_information" in areas:
        from django.db.models import Q

        return queryset.filter(
            Q(title__icontains="admission")
            | Q(summary__icontains="admission")
            | Q(category__key__icontains="admission")
            | Q(category__name__icontains="admission")
        )
    return queryset.none()


def filter_gallery_albums_for_subadmin(user, tenant, queryset):
    if not is_object_scoped_subadmin(user, tenant):
        return queryset
    areas = _subadmin_area_keys(user, tenant)
    if areas.intersection({"gallery", "media"}):
        return queryset
    return queryset.none()


def filter_gallery_images_for_subadmin(user, tenant, queryset):
    if not is_object_scoped_subadmin(user, tenant):
        return queryset
    areas = _subadmin_area_keys(user, tenant)
    if areas.intersection({"gallery", "media"}):
        return queryset
    return queryset.none()


def filter_file_assets_for_subadmin(user, tenant, queryset):
    """Restrict document/media records to the sub-admin's assigned surface."""

    if not is_object_scoped_subadmin(user, tenant):
        return queryset
    profile = active_subadmin_profile_for_user(user, tenant)
    if profile is None:
        return queryset.none()
    areas = set(profile.area_keys or [])
    if not areas:
        return queryset.none()
    # Dedicated media/document managers are intentionally institution-wide.
    if "media" in areas and profile.page_scope in {SubAdminAccessProfile.PageScope.NONE, SubAdminAccessProfile.PageScope.ALL}:
        return queryset
    from django.db.models import Q
    from apps.public_site.models import GalleryImage, Notice

    if "gallery" in areas and profile.page_scope == SubAdminAccessProfile.PageScope.NONE:
        gallery_asset_ids = GalleryImage.objects.for_tenant(tenant).values_list("file_asset_id", flat=True)
        return queryset.filter(id__in=gallery_asset_ids).distinct()


    allowed_ids: set[str] = set()
    if profile.page_scope == SubAdminAccessProfile.PageScope.ALL:
        return queryset
    if profile.page_scope == SubAdminAccessProfile.PageScope.SELECTED:
        allowed_ids.update(file_asset_ids_from_assigned_pages(user, tenant))
    if areas.intersection({"notices", "communication_gateway"}):
        allowed_ids.update(str(value) for value in Notice.objects.for_tenant(tenant).exclude(file_asset_id__isnull=True).values_list("file_asset_id", flat=True))
    if "gallery" in areas:
        allowed_ids.update(str(value) for value in GalleryImage.objects.for_tenant(tenant).values_list("file_asset_id", flat=True))
    if "compliance" in areas:
        allowed_ids.update(str(value) for value in queryset.filter(disclosure_documents__tenant=tenant).values_list("id", flat=True))
    if not allowed_ids:
        return queryset.filter(uploaded_by=user)
    return queryset.filter(Q(id__in=allowed_ids) | Q(uploaded_by=user)).distinct()


def filter_disclosure_items_for_subadmin(user, tenant, queryset):
    if not is_object_scoped_subadmin(user, tenant):
        return queryset
    if user_has_subadmin_area(user, tenant, "compliance"):
        return queryset
    return queryset.none()


def assert_file_asset_in_subadmin_scope(user, tenant, asset) -> None:
    from rest_framework.exceptions import PermissionDenied

    if asset is None:
        return
    if not is_object_scoped_subadmin(user, tenant):
        return
    allowed = filter_file_assets_for_subadmin(user, tenant, asset.__class__.objects.filter(pk=asset.pk)).exists()
    if not allowed:
        raise PermissionDenied("This document is outside your assigned sub-admin access scope.")


def subadmin_runtime_scope_payload(user, tenant) -> dict:
    profile = active_subadmin_profile_for_user(user, tenant)
    if profile is None:
        return {"is_object_scoped": is_object_scoped_subadmin(user, tenant), "profile": None}
    return {
        "is_object_scoped": True,
        "profile": access_profile_summary(profile),
        "allowed_area_keys": sorted(set(profile.area_keys or [])),
        "assigned_page_ids": [str(value) for value in assigned_page_ids_for_subadmin(user, tenant)],
        "assigned_department_ids": [str(value) for value in department_scope_ids_for_subadmin(user, tenant) or ()],
    }
