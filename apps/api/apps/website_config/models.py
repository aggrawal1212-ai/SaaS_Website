from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import BaseModel, TenantOwnedModel, TenantOwnedQuerySet


class WebsiteConfig(BaseModel):
    """Canonical tenant-level public website configuration.

    This model deliberately complements the older TenantSettings/TenantTheme
    records. Those records keep low-level tenant and theme details; this record
    controls the website-builder behavior, enabled UI features, selected preset,
    language behavior, homepage metadata, and safe local customisation.
    """

    class RobotsPolicy(models.TextChoices):
        INDEX_FOLLOW = "index_follow", "Index and follow"
        NOINDEX_NOFOLLOW = "noindex_nofollow", "No index / no follow"
        NOINDEX_FOLLOW = "noindex_follow", "No index / follow"

    tenant = models.OneToOneField(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="website_config"
    )
    site_title = models.CharField(max_length=255)
    tagline = models.CharField(max_length=255, blank=True)
    default_template_key = models.CharField(max_length=64, default="university_classic")
    homepage_template_key = models.CharField(max_length=64, default="classic_homepage")
    header_variant = models.CharField(max_length=64, default="standard")
    footer_variant = models.CharField(max_length=64, default="standard")
    default_language = models.CharField(max_length=16, default="en")
    enabled_languages = models.JSONField(default=list, blank=True)
    enable_language_switch = models.BooleanField(default=True)
    enable_notice_ticker = models.BooleanField(default=True)
    enable_admission_alert = models.BooleanField(default=True)
    enable_search = models.BooleanField(default=True)
    enable_accessibility_toolbar = models.BooleanField(default=True)
    enable_dark_mode_toggle = models.BooleanField(default=False)
    enable_breadcrumbs = models.BooleanField(default=True)
    enable_public_login_links = models.BooleanField(default=True)
    maintenance_mode = models.BooleanField(default=False)
    maintenance_message = models.TextField(blank=True)
    robots_policy = models.CharField(
        max_length=32, choices=RobotsPolicy.choices, default=RobotsPolicy.INDEX_FOLLOW
    )
    homepage_meta_title = models.CharField(max_length=255, blank=True)
    homepage_meta_description = models.TextField(blank=True)
    custom_css_limited = models.TextField(blank=True)
    custom_head_scripts_disabled_locally = models.BooleanField(default=True)
    sample_content_metadata = models.JSONField(default=dict, blank=True)

    def clean(self):
        super().clean()
        if self.enabled_languages and self.default_language not in self.enabled_languages:
            raise ValidationError({"default_language": "Default language must be in enabled languages."})
        if self.maintenance_mode and not self.maintenance_message.strip():
            raise ValidationError({"maintenance_message": "Maintenance message is required when maintenance mode is enabled."})

    def __str__(self):
        return f"WebsiteConfig({self.tenant.slug})"


class WebsiteTemplatePreset(BaseModel):
    class InstitutionType(models.TextChoices):
        UNIVERSITY = "university", "University"
        STATE_UNIVERSITY = "state_university", "State university"
        AFFILIATED_COLLEGE = "affiliated_college", "Affiliated college"
        AUTONOMOUS_COLLEGE = "autonomous_college", "Autonomous college"
        TECHNICAL_INSTITUTE = "technical_institute", "Technical institute"
        RESEARCH_UNIVERSITY = "research_university", "Research university"
        OTHER = "other", "Other"

    key = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    institution_type = models.CharField(max_length=32, choices=InstitutionType.choices, default=InstitutionType.OTHER)
    description = models.TextField(blank=True)
    default_theme = models.JSONField(default=dict, blank=True)
    default_navigation = models.JSONField(default=list, blank=True)
    default_homepage_sections = models.JSONField(default=list, blank=True)
    default_footer = models.JSONField(default=list, blank=True)
    default_page_types = models.JSONField(default=list, blank=True)
    is_system = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["institution_type", "name"]

    def __str__(self):
        return self.key


class HomepageSection(TenantOwnedModel):
    class SectionType(models.TextChoices):
        HERO_SLIDER = "hero_slider", "Hero slider"
        NOTICE_TICKER = "notice_ticker", "Notice ticker"
        QUICK_LINKS = "quick_links", "Quick links"
        VC_MESSAGE = "vc_message", "Vice-Chancellor message"
        PRINCIPAL_MESSAGE = "principal_message", "Principal message"
        STATISTICS = "statistics", "Statistics"
        NEWS_EVENTS = "news_events", "News and events"
        ADMISSION_PANEL = "admission_panel", "Admission panel"
        EXAM_PANEL = "exam_panel", "Exam panel"
        RESEARCH_HIGHLIGHTS = "research_highlights", "Research highlights"
        GALLERY_STRIP = "gallery_strip", "Gallery strip"
        ACCREDITATION_BADGES = "accreditation_badges", "Accreditation badges"
        DEPARTMENTS_GRID = "departments_grid", "Departments grid"
        PROGRAMS_GRID = "programs_grid", "Programs grid"
        DOCUMENT_LIST = "document_list", "Document list"
        COMMITTEE_HIGHLIGHT = "committee_highlight", "Committee highlight"
        CUSTOM_HTML_LIMITED = "custom_html_limited", "Limited custom HTML"

    class SourceType(models.TextChoices):
        MANUAL = "manual", "Manual"
        NOTICES = "notices", "Notices"
        DOCUMENTS = "documents", "Documents"
        GALLERY = "gallery", "Gallery"
        PROGRAMS = "programs", "Programs"
        DEPARTMENTS = "departments", "Departments"
        DISCLOSURES = "disclosures", "Disclosures"
        EXTERNAL_LINK = "external_link", "External link"

    section_key = models.SlugField(max_length=96)
    title = models.CharField(max_length=255, blank=True)
    subtitle = models.CharField(max_length=255, blank=True)
    section_type = models.CharField(max_length=32, choices=SectionType.choices)
    source_type = models.CharField(max_length=32, choices=SourceType.choices, default=SourceType.MANUAL)
    source_query = models.JSONField(default=dict, blank=True)
    content = models.JSONField(default=dict, blank=True)
    layout = models.JSONField(default=dict, blank=True)
    style = models.JSONField(default=dict, blank=True)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    visibility_rule = models.JSONField(default=dict, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["sequence", "section_key"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "section_key"], name="uniq_home_section_tenant_key"),
        ]

    def clean(self):
        super().clean()
        if self.starts_at and self.ends_at and self.starts_at >= self.ends_at:
            raise ValidationError({"ends_at": "End time must be after start time."})
        if self.section_type == self.SectionType.CUSTOM_HTML_LIMITED and self.source_type != self.SourceType.MANUAL:
            raise ValidationError({"source_type": "Limited custom HTML sections must use manual source."})

    def __str__(self):
        return f"{self.tenant.slug}:{self.section_key}"


class FooterColumn(TenantOwnedModel):
    title = models.CharField(max_length=120)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sequence", "title"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "title"], name="uniq_footer_column_tenant_title"),
        ]

    def __str__(self):
        return f"{self.tenant.slug}:{self.title}"


class FooterLink(TenantOwnedModel):
    class LinkType(models.TextChoices):
        INTERNAL_PAGE = "internal_page", "Internal page"
        EXTERNAL_URL = "external_url", "External URL"
        DOCUMENT = "document", "Document"
        MODULE_ROUTE = "module_route", "Module route"
        ANCHOR = "anchor", "Anchor"

    column = models.ForeignKey(FooterColumn, on_delete=models.CASCADE, related_name="links")
    label = models.CharField(max_length=160)
    url = models.CharField(max_length=512, blank=True)
    link_type = models.CharField(max_length=32, choices=LinkType.choices, default=LinkType.EXTERNAL_URL)
    page = models.ForeignKey("public_site.PublicPage", null=True, blank=True, on_delete=models.SET_NULL, related_name="footer_links")
    document = models.ForeignKey("documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="footer_links")
    sequence = models.PositiveIntegerField(default=0)
    opens_new_tab = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["column__sequence", "sequence", "label"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "column", "label", "url"], name="uniq_footer_link_tenant_column_label_url"),
        ]

    def clean(self):
        super().clean()
        if self.column_id and self.column.tenant_id != self.tenant_id:
            raise ValidationError({"column": "Footer column does not belong to this tenant."})
        if self.page_id and self.page.tenant_id != self.tenant_id:
            raise ValidationError({"page": "Page does not belong to this tenant."})
        if self.document_id and self.document.tenant_id not in (self.tenant_id, None):
            raise ValidationError({"document": "Document does not belong to this tenant."})
        if self.link_type == self.LinkType.INTERNAL_PAGE and not self.page_id and not self.url:
            raise ValidationError({"page": "Internal page links require a page or URL."})
        if self.link_type == self.LinkType.DOCUMENT and not self.document_id and not self.url:
            raise ValidationError({"document": "Document links require a document or URL."})

    def __str__(self):
        return f"{self.label} -> {self.url or self.page_id or self.document_id}"


class PublicLinkGroup(TenantOwnedModel):
    class Area(models.TextChoices):
        HOMEPAGE = "homepage", "Homepage"
        TOPBAR = "topbar", "Topbar"
        STUDENT_ZONE = "student_zone", "Student zone"
        ADMISSION_PANEL = "admission_panel", "Admission panel"
        FOOTER = "footer", "Footer"
        MOBILE = "mobile", "Mobile"

    class Audience(models.TextChoices):
        PUBLIC = "public", "Public"
        STUDENT = "student", "Student"
        APPLICANT = "applicant", "Applicant"
        FACULTY = "faculty", "Faculty"
        STAFF = "staff", "Staff"
        ALUMNI = "alumni", "Alumni"

    name = models.CharField(max_length=120)
    area = models.CharField(max_length=32, choices=Area.choices, default=Area.HOMEPAGE)
    audience = models.CharField(max_length=32, choices=Audience.choices, default=Audience.PUBLIC)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["area", "sequence", "name"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "area", "name"], name="uniq_link_group_tenant_area_name"),
        ]

    def __str__(self):
        return f"{self.tenant.slug}:{self.area}:{self.name}"


class PublicQuickLink(TenantOwnedModel):
    group = models.ForeignKey(PublicLinkGroup, on_delete=models.CASCADE, related_name="links")
    label = models.CharField(max_length=160)
    url = models.CharField(max_length=512)
    icon_key = models.CharField(max_length=64, blank=True)
    module_dependency = models.CharField(max_length=64, blank=True)
    sequence = models.PositiveIntegerField(default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["group__area", "group__sequence", "sequence", "label"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "group", "label", "url"], name="uniq_quick_link_tenant_group_label_url"),
        ]

    def clean(self):
        super().clean()
        if self.group_id and self.group.tenant_id != self.tenant_id:
            raise ValidationError({"group": "Quick-link group does not belong to this tenant."})
        if self.starts_at and self.ends_at and self.starts_at >= self.ends_at:
            raise ValidationError({"ends_at": "End time must be after start time."})

    def __str__(self):
        return f"{self.label} -> {self.url}"


class ReusableContentBlock(TenantOwnedModel):
    """Tenant-owned reusable content fragment for public pages and homepage sections.

    Blocks are intentionally JSON-backed in Phase 1 so different universities can
    model hero banners, authority messages, contact panels, document lists,
    gallery strips, and statistics without schema migrations for every layout.
    """

    class BlockType(models.TextChoices):
        HERO = "hero", "Hero block"
        CONTACT = "contact", "Contact block"
        AUTHORITY_MESSAGE = "authority_message", "Authority message"
        DOCUMENT_LIST = "document_list", "Document list"
        GALLERY = "gallery", "Gallery block"
        STATISTICS = "statistics", "Statistics block"
        CALL_TO_ACTION = "call_to_action", "Call to action"
        CUSTOM_CARD = "custom_card", "Custom card"

    class BlockStatus(models.TextChoices):
        DRAFT = "draft", "Draft"
        READY = "ready", "Ready"
        ARCHIVED = "archived", "Archived"

    block_key = models.SlugField(max_length=96)
    title = models.CharField(max_length=180)
    block_type = models.CharField(max_length=32, choices=BlockType.choices, default=BlockType.CUSTOM_CARD)
    summary = models.TextField(blank=True)
    content = models.JSONField(default=dict, blank=True)
    style = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=BlockStatus.choices, default=BlockStatus.DRAFT)
    is_active = models.BooleanField(default=True)
    linked_assets = models.ManyToManyField("documents.FileAsset", blank=True, related_name="website_content_blocks")

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["block_type", "title"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "block_key"], name="uniq_reusable_block_tenant_key"),
        ]

    def clean(self):
        super().clean()
        if self.content is not None and not isinstance(self.content, dict):
            raise ValidationError({"content": "Reusable block content must be a JSON object."})
        if self.style is not None and not isinstance(self.style, dict):
            raise ValidationError({"style": "Reusable block style must be a JSON object."})

    def __str__(self):
        return f"{self.tenant.slug}:{self.block_key}"


class PageTypeCatalog(BaseModel):
    key = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_system = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    default_template_key = models.CharField(max_length=64, default="standard")
    requires_approval = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.key


class PublicPageTemplateField(BaseModel):
    class FieldType(models.TextChoices):
        SHORT_TEXT = "short_text", "Short text"
        LONG_TEXT = "long_text", "Long text"
        RICH_TEXT_LIMITED = "rich_text_limited", "Limited rich text"
        NUMBER = "number", "Number"
        DATE = "date", "Date"
        DATETIME = "datetime", "Date/time"
        URL = "url", "URL"
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        IMAGE = "image", "Image"
        FILE = "file", "File"
        SELECT = "select", "Select"
        MULTI_SELECT = "multi_select", "Multi select"
        BOOLEAN = "boolean", "Boolean"
        REPEATER = "repeater", "Repeater"
        JSON_LIMITED = "json_limited", "Limited JSON"

    page_type = models.ForeignKey(PageTypeCatalog, on_delete=models.CASCADE, related_name="fields")
    field_key = models.SlugField(max_length=64)
    label = models.CharField(max_length=160)
    field_type = models.CharField(max_length=32, choices=FieldType.choices)
    required = models.BooleanField(default=False)
    help_text = models.TextField(blank=True)
    validation = models.JSONField(default=dict, blank=True)
    sequence = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["page_type__name", "sequence", "field_key"]
        constraints = [
            models.UniqueConstraint(fields=["page_type", "field_key"], name="uniq_template_field_page_type_key"),
        ]

    def __str__(self):
        return f"{self.page_type.key}:{self.field_key}"


class ContentStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    UNDER_REVIEW = "under_review", "Under review"
    CHANGES_REQUESTED = "changes_requested", "Changes requested"
    APPROVED = "approved", "Approved"
    PUBLISHED = "published", "Published"
    ARCHIVED = "archived", "Archived"
    NOT_APPLICABLE = "not_applicable", "Not applicable"
    EXPIRED = "expired", "Expired"


class ContentVersion(TenantOwnedModel):
    content_type = models.CharField(max_length=100)
    object_id = models.UUIDField()
    version_number = models.PositiveIntegerField(default=1)
    snapshot = models.JSONField(default=dict)
    status = models.CharField(max_length=32, choices=ContentStatus.choices, default=ContentStatus.DRAFT)
    change_summary = models.TextField(blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="website_versions_created")
    published_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="website_versions_published")
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "content_type", "object_id", "version_number"],
                name="uniq_content_version_tenant_object_version",
            ),
        ]

    def __str__(self):
        return f"{self.content_type}:{self.object_id}:v{self.version_number}"


class ContentTranslation(TenantOwnedModel):
    content_type = models.CharField(max_length=100)
    object_id = models.UUIDField()
    language_code = models.CharField(max_length=16)
    translated_title = models.CharField(max_length=255, blank=True)
    translated_summary = models.TextField(blank=True)
    translated_body = models.TextField(blank=True)
    translated_json = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=32, choices=ContentStatus.choices, default=ContentStatus.DRAFT)
    version_number = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="website_translations_created")
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="website_translations_reviewed")
    published_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="website_translations_published")
    published_at = models.DateTimeField(null=True, blank=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["content_type", "language_code", "-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "content_type", "object_id", "language_code", "version_number"],
                name="uniq_content_translation_tenant_object_lang_version",
            ),
        ]

    def __str__(self):
        return f"{self.content_type}:{self.object_id}:{self.language_code}:v{self.version_number}"
