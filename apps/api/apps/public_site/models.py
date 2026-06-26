from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class ContentStatus(models.TextChoices):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class PublicPage(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="public_pages")
    slug = models.SlugField(max_length=128)
    title = models.CharField(max_length=255)
    summary = models.TextField(blank=True)
    page_type_key = models.SlugField(max_length=64, default="generic_page")
    content_body = models.TextField(blank=True)
    structured_content = models.JSONField(default=dict, blank=True)
    layout = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=ContentStatus.choices, default=ContentStatus.DRAFT)
    seo_title = models.CharField(max_length=255, blank=True)
    seo_description = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "slug"], name="uniq_page_tenant_slug")]


class NoticeCategory(BaseModel):
    """Tenant-owned taxonomy for public notices and circulars.

    This lets each institution define its own notice buckets without source-code
    changes while preserving default notice_type for broad compatibility.
    """

    class Audience(models.TextChoices):
        PUBLIC = "public", "Public"
        STUDENT = "student", "Student"
        FACULTY = "faculty", "Faculty"
        STAFF = "staff", "Staff"
        APPLICANT = "applicant", "Applicant"
        ALUMNI = "alumni", "Alumni"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="notice_categories")
    key = models.SlugField(max_length=80)
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    audience = models.CharField(max_length=24, choices=Audience.choices, default=Audience.PUBLIC)
    show_in_public_filters = models.BooleanField(default=True)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["sequence", "name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "key"], name="uniq_notice_category_tenant_key"),
        ]

    def __str__(self):
        return f"{self.tenant_id}:{self.key}"


class Notice(BaseModel):
    class NoticeType(models.TextChoices):
        CIRCULAR = "circular"
        NOTICE = "notice"
        ANNOUNCEMENT = "announcement"
        JOB_OPENING = "job_opening"
        TENDER = "tender"
        EXAM = "exam"
        ADMISSION = "admission"
        OTHER = "other"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="notices")
    category = models.ForeignKey(
        "public_site.NoticeCategory",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notices",
    )
    title = models.CharField(max_length=255)
    body = models.TextField(blank=True)
    notice_type = models.CharField(max_length=16, choices=NoticeType.choices, default=NoticeType.NOTICE)
    status = models.CharField(max_length=16, choices=ContentStatus.choices, default=ContentStatus.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_urgent = models.BooleanField(default=False)
    show_in_ticker = models.BooleanField(default=True)
    file_asset = models.ForeignKey("documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    objects = TenantOwnedQuerySet.as_manager()

    def clean(self):
        super().clean()
        if self.category_id and self.category.tenant_id != self.tenant_id:
            raise ValidationError({"category": "Notice category does not belong to this tenant."})
        if self.file_asset_id and self.file_asset.tenant_id not in (self.tenant_id, None):
            raise ValidationError({"file_asset": "Notice attachment does not belong to this tenant."})


class GalleryAlbum(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="gallery_albums")
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=128)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=ContentStatus.choices, default=ContentStatus.DRAFT)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "slug"], name="uniq_album_tenant_slug")]


class GalleryImage(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="gallery_images")
    album = models.ForeignKey(GalleryAlbum, on_delete=models.CASCADE, related_name="images")
    file_asset = models.ForeignKey("documents.FileAsset", on_delete=models.CASCADE, related_name="+")
    caption = models.CharField(max_length=255, blank=True)
    sequence = models.PositiveIntegerField(default=0)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["sequence"]


class ContactDirectoryEntry(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="contact_entries")
    name = models.CharField(max_length=255)
    designation = models.CharField(max_length=255, blank=True)
    department_name = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=64, blank=True)
    email = models.EmailField(blank=True)
    sequence = models.PositiveIntegerField(default=0)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["sequence"]
        verbose_name_plural = "contact directory entries"

class PublicNavigationItem(BaseModel):
    class MenuArea(models.TextChoices):
        TOPBAR = "topbar", "Topbar"
        MAIN = "main", "Main menu"
        FOOTER = "footer", "Footer"
        SIDEBAR = "sidebar", "Sidebar"
        MOBILE_QUICK = "mobile_quick", "Mobile quick"

    class LinkType(models.TextChoices):
        # Legacy values retained so old local data remains valid.
        INTERNAL = "internal", "Internal"
        EXTERNAL = "external", "External"
        ANCHOR = "anchor", "Anchor"
        # Website-builder canonical values.
        INTERNAL_PAGE = "internal_page", "Internal page"
        EXTERNAL_URL = "external_url", "External URL"
        DOCUMENT = "document", "Document"
        MODULE_ROUTE = "module_route", "Module route"

    class Audience(models.TextChoices):
        PUBLIC = "public", "Public"
        APPLICANT = "applicant", "Applicant"
        STUDENT = "student", "Student"
        FACULTY = "faculty", "Faculty"
        STAFF = "staff", "Staff"
        ALUMNI = "alumni", "Alumni"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="public_navigation_items")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children")
    menu_area = models.CharField(max_length=32, choices=MenuArea.choices, default=MenuArea.MAIN)
    label = models.CharField(max_length=120)
    label_i18n = models.JSONField(default=dict, blank=True)
    url = models.CharField(max_length=512, blank=True)
    page = models.ForeignKey("public_site.PublicPage", null=True, blank=True, on_delete=models.SET_NULL, related_name="navigation_items")
    document = models.ForeignKey("documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="navigation_items")
    link_type = models.CharField(max_length=32, choices=LinkType.choices, default=LinkType.INTERNAL)
    icon_key = models.CharField(max_length=64, blank=True)
    audience = models.CharField(max_length=32, choices=Audience.choices, default=Audience.PUBLIC)
    module_dependency = models.CharField(max_length=64, blank=True)
    permission_visibility = models.CharField(max_length=128, blank=True)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    opens_new_tab = models.BooleanField(default=False)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["menu_area", "sequence", "label"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "menu_area", "parent", "label", "url"],
                name="uniq_nav_tenant_area_parent_label_url",
            ),
        ]

    def clean(self):
        super().clean()
        if self.parent_id and self.parent.tenant_id != self.tenant_id:
            raise ValidationError({"parent": "Parent navigation item does not belong to this tenant."})
        if self.parent_id and self.parent_id == self.id:
            raise ValidationError({"parent": "A navigation item cannot be its own parent."})
        if self.page_id and self.page.tenant_id != self.tenant_id:
            raise ValidationError({"page": "Page does not belong to this tenant."})
        if self.document_id and self.document.tenant_id not in (self.tenant_id, None):
            raise ValidationError({"document": "Document does not belong to this tenant."})
        if self.starts_at and self.ends_at and self.starts_at >= self.ends_at:
            raise ValidationError({"ends_at": "End time must be after start time."})
        if self.link_type in {self.LinkType.INTERNAL_PAGE, self.LinkType.INTERNAL} and not self.url and not self.page_id:
            raise ValidationError({"url": "Internal navigation items require either a URL or page."})
        if self.link_type in {self.LinkType.EXTERNAL_URL, self.LinkType.EXTERNAL} and not self.url:
            raise ValidationError({"url": "External navigation items require a URL."})
        if self.link_type == self.LinkType.DOCUMENT and not self.document_id and not self.url:
            raise ValidationError({"document": "Document navigation items require a document or URL."})

    def __str__(self):
        return f"{self.menu_area}:{self.label} -> {self.url}"
