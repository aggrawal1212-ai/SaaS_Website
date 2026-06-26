from django.db.models import Q
from django.utils import timezone

from .models import SearchIndexEntry

DISCLOSURE_SOURCE = "disclosure_item"
PUBLIC_PAGE_SOURCE = "public_page"
NOTICE_SOURCE = "notice"
DOCUMENT_SOURCE = "document"
PUBLIC_SOURCE_TYPES = [DISCLOSURE_SOURCE, PUBLIC_PAGE_SOURCE, NOTICE_SOURCE, DOCUMENT_SOURCE]
PUBLIC_SOURCE_LABELS = {
    DISCLOSURE_SOURCE: "UGC disclosure",
    PUBLIC_PAGE_SOURCE: "Public page",
    NOTICE_SOURCE: "Notice",
    DOCUMENT_SOURCE: "Document",
}


class InvalidSearchSourceType(ValueError):
    """Raised when a public search filter requests an unsupported source type."""


def _tenant_public_url_for_payload(tenant, path: str = "") -> str:
    from apps.public_site.public_urls import tenant_public_url

    return tenant_public_url(tenant, path)



def _delete_entry(tenant, source_type, source_id):
    SearchIndexEntry.objects.filter(
        tenant=tenant, source_type=source_type, source_id=source_id
    ).delete()



def normalize_public_source_type(source_type):
    """Normalize a public search source filter.

    Empty values and "all" mean no source-type filter. Any other value must be
    one of the explicitly public index source types; this prevents callers from
    probing internal or future search-index source namespaces.
    """
    if source_type is None:
        return ""
    normalized = str(source_type).strip().lower()
    if normalized in {"", "all"}:
        return ""
    if normalized not in PUBLIC_SOURCE_TYPES:
        raise InvalidSearchSourceType(normalized)
    return normalized



def build_search_snippet(body_text, query, max_length=280):
    """Return a compact, whitespace-normalized snippet around the query term."""
    text = " ".join(str(body_text or "").split())
    if not text:
        return ""
    query_text = " ".join(str(query or "").split())
    if not query_text:
        return text[:max_length]

    lower_text = text.lower()
    lower_query = query_text.lower()
    match_index = lower_text.find(lower_query)
    if match_index < 0:
        return text[:max_length]

    context = max((max_length - len(query_text)) // 2, 40)
    start = max(match_index - context, 0)
    end = min(match_index + len(query_text) + context, len(text))
    snippet = text[start:end]
    if start > 0:
        snippet = f"…{snippet.lstrip()}"
    if end < len(text):
        snippet = f"{snippet.rstrip()}…"
    return snippet[: max_length + 2]



def _external_links_to_text(external_links):
    """Flatten flexible external_links JSON into searchable public text."""
    if not external_links:
        return ""
    chunks = []
    if isinstance(external_links, list):
        for link in external_links:
            if isinstance(link, dict):
                chunks.extend(str(link.get(key, "")) for key in ("label", "title", "url"))
            else:
                chunks.append(str(link))
    elif isinstance(external_links, dict):
        chunks.extend(str(value) for value in external_links.values())
    else:
        chunks.append(str(external_links))
    return " ".join(chunk for chunk in chunks if chunk and chunk.strip())



def index_disclosure_item(item):
    """Index/de-index a tenant disclosure item based on public visibility."""
    from apps.disclosures.models import TenantDisclosureItem

    version = item.current_version
    if item.status != TenantDisclosureItem.Status.PUBLISHED or version is None:
        _delete_entry(item.tenant, DISCLOSURE_SOURCE, item.id)
        return None

    document_names = " ".join(
        document.file_asset.original_filename
        for document in version.documents.select_related("file_asset")
    )
    body_parts = [
        version.content_body or "",
        _external_links_to_text(version.external_links),
        document_names,
    ]

    entry, _ = SearchIndexEntry.objects.update_or_create(
        tenant=item.tenant,
        source_type=DISCLOSURE_SOURCE,
        source_id=item.id,
        defaults={
            "title": version.title or item.definition.title,
            "body_text": "\n".join(part for part in body_parts if part),
            "public_url": _tenant_public_url_for_payload(item.tenant, f"disclosures#{item.definition.code}"),
            "is_public": True,
        },
    )
    return entry



def index_public_page(page):
    """Index/de-index a published public CMS page."""
    from apps.public_site.models import ContentStatus

    if page.status != ContentStatus.PUBLISHED:
        _delete_entry(page.tenant, PUBLIC_PAGE_SOURCE, page.id)
        return None

    entry, _ = SearchIndexEntry.objects.update_or_create(
        tenant=page.tenant,
        source_type=PUBLIC_PAGE_SOURCE,
        source_id=page.id,
        defaults={
            "title": page.title,
            "body_text": page.content_body or page.seo_description or "",
            "public_url": _tenant_public_url_for_payload(page.tenant, f"pages/{page.slug}"),
            "is_public": True,
        },
    )
    return entry



def index_notice(notice):
    """Index/de-index a published and non-expired public notice."""
    from apps.public_site.models import ContentStatus

    if notice.status != ContentStatus.PUBLISHED or (
        notice.expires_at is not None and notice.expires_at < timezone.now()
    ):
        _delete_entry(notice.tenant, NOTICE_SOURCE, notice.id)
        return None

    attachment_name = notice.file_asset.original_filename if notice.file_asset_id else ""
    category_name = notice.category.name if getattr(notice, "category_id", None) else ""
    entry, _ = SearchIndexEntry.objects.update_or_create(
        tenant=notice.tenant,
        source_type=NOTICE_SOURCE,
        source_id=notice.id,
        defaults={
            "title": notice.title,
            "body_text": "\n".join(part for part in [notice.body or "", category_name, attachment_name] if part),
            "public_url": _tenant_public_url_for_payload(notice.tenant, f"notices#notice-{notice.id}"),
            "is_public": True,
        },
    )
    return entry



def index_public_document(asset):
    """Index/de-index a public document file.

    Public document library results are driven by FileAsset visibility and
    category metadata, so indexing happens only for tenant-owned public assets.
    """
    from apps.documents.models import FileAsset

    if asset.tenant_id is None or asset.visibility != FileAsset.Visibility.PUBLIC:
        if asset.tenant_id is not None:
            _delete_entry(asset.tenant, DOCUMENT_SOURCE, asset.id)
        return None

    category_name = asset.category.name if getattr(asset, "category_id", None) else ""
    metadata_text = _external_links_to_text(asset.metadata)
    entry, _ = SearchIndexEntry.objects.update_or_create(
        tenant=asset.tenant,
        source_type=DOCUMENT_SOURCE,
        source_id=asset.id,
        defaults={
            "title": asset.original_filename,
            "body_text": "\n".join(part for part in [asset.mime_type or "", category_name, metadata_text] if part),
            "public_url": _tenant_public_url_for_payload(asset.tenant, f"documents#document-{asset.id}"),
            "is_public": True,
        },
    )
    return entry



def reindex_tenant(tenant):
    """Rebuild the tenant's public search index from published content."""
    from apps.disclosures.models import TenantDisclosureItem
    from apps.documents.models import FileAsset
    from apps.public_site.models import ContentStatus, Notice, PublicPage

    SearchIndexEntry.objects.for_tenant(tenant).filter(
        source_type__in=PUBLIC_SOURCE_TYPES
    ).delete()

    count = 0
    disclosure_items = (
        TenantDisclosureItem.objects.for_tenant(tenant)
        .filter(status=TenantDisclosureItem.Status.PUBLISHED)
        .select_related("definition", "current_version")
        .prefetch_related("current_version__documents__file_asset")
    )
    for item in disclosure_items:
        if index_disclosure_item(item) is not None:
            count += 1

    pages = PublicPage.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED)
    for page in pages:
        if index_public_page(page) is not None:
            count += 1

    notices = (
        Notice.objects.for_tenant(tenant)
        .filter(status=ContentStatus.PUBLISHED)
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.now()))
        .select_related("category", "file_asset")
    )
    for notice in notices:
        if index_notice(notice) is not None:
            count += 1

    documents = FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).select_related("category")
    for asset in documents:
        if index_public_document(asset) is not None:
            count += 1

    return count



def public_search(tenant, query, source_type=None):
    """Public search across indexed public content only."""
    if not query or not query.strip():
        return SearchIndexEntry.objects.none()
    query = " ".join(str(query).split())
    normalized_source_type = normalize_public_source_type(source_type)
    queryset = (
        SearchIndexEntry.objects.for_tenant(tenant)
        .filter(is_public=True, source_type__in=PUBLIC_SOURCE_TYPES)
        .filter(Q(title__icontains=query) | Q(body_text__icontains=query))
    )
    if normalized_source_type:
        queryset = queryset.filter(source_type=normalized_source_type)
    return queryset.order_by("source_type", "title", "id")
