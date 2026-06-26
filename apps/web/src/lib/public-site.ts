import { apiFetch } from "./api-client";

export interface PublicPage {
  slug: string;
  title: string;
  summary: string;
  content_body: string;
  page_type_key: string;
  structured_content: Record<string, unknown>;
  layout: Record<string, unknown>;
  seo_title: string;
  seo_description: string;
  language?: { requested: string; default: string; is_translated: boolean };
}

export interface PublicStructuredPageDetail {
  tenant: string;
  page: PublicPage & { id: string; status: string; public_url: string };
  language?: { requested: string; default: string; is_translated: boolean; translation_id: string | null; translation_status: string | null };
  schema: {
    key: string;
    name: string;
    description: string;
    fields: Array<{ field_key: string; label: string; field_type: string; required: boolean }>;
  };
  validation: {
    missing_required_fields: Array<{ field_key: string; label: string }>;
    field_errors: Record<string, string>;
    warnings: string[];
    publish_ready: boolean;
  };
  rendered_blocks: Array<{ field_key: string; label: string; field_type: string; value: unknown }>;
}

export interface PublicNoticeCategory {
  id: string;
  key: string;
  name: string;
  description: string;
  audience: string;
  sequence: number;
  is_active: boolean;
  notice_count: number;
}

export interface PublicNotice {
  id?: string;
  title: string;
  body: string;
  notice_type: string;
  category_key?: string;
  category_name?: string;
  is_urgent?: boolean;
  show_in_ticker?: boolean;
  published_at: string | null;
  expires_at: string | null;
  file_name?: string;
  file_url?: string;
}

export interface PublicNoticeResponse {
  tenant: string;
  categories: PublicNoticeCategory[];
  results: PublicNotice[];
}

export interface PublicDocumentCategory {
  id: string;
  key: string;
  name: string;
  description: string;
  audience: string;
  public_by_default: boolean;
  sequence: number;
  is_active: boolean;
  asset_count: number;
}

export interface PublicDocumentAsset {
  id: string;
  title: string;
  original_filename: string;
  mime_type: string;
  file_type: string;
  size_bytes: number;
  category_key: string | null;
  category_name: string | null;
  url: string | null;
  public_download_url?: string | null;
  public_download_count?: number;
  last_public_downloaded_at?: string | null;
  metadata: Record<string, unknown>;
  media?: {
    asset_type?: string;
    asset_type_label?: string;
    asset_group?: string;
    is_image?: boolean;
    title?: string;
    alt_text?: string;
    caption?: string;
    tags?: string[];
    image?: Record<string, unknown>;
    responsive?: Record<string, unknown>;
  };
  governance?: {
    is_publicly_accessible: boolean;
    public_url_status: string;
    is_image: boolean;
    alt_text_required: boolean;
    has_required_alt_text: boolean;
    lifecycle_status?: string;
    review_status?: string;
    review_due_at?: string | null;
    expires_at?: string | null;
    document_owner?: { id: string; email?: string | null; name?: string | null } | null;
    version_number?: number;
    public_download_count?: number | null;
    last_public_downloaded_at?: string | null;
    image_dimensions_status?: string | null;
  };
  lifecycle_status?: string;
  review_due_at?: string | null;
  expires_at?: string | null;
  version_number?: number;
  created_at: string;
  updated_at: string;
}

export interface PublicDocumentsResponse {
  tenant: string;
  categories: PublicDocumentCategory[];
  results: PublicDocumentAsset[];
}

export interface PublicGalleryImage {
  id: string;
  caption: string;
  sequence: number;
  file_name: string;
  url: string;
  alt_text?: string;
  alt_text_missing?: boolean;
}

export interface PublicGalleryAlbum {
  id: string;
  title: string;
  slug: string;
  description: string;
  image_count: number;
  images: PublicGalleryImage[];
}

export interface PublicGalleryResponse {
  tenant: string;
  results: PublicGalleryAlbum[];
}

export interface PublicDisclosureDocument {
  label: string;
  filename: string;
  is_primary: boolean;
  url: string;
}

export interface PublicDisclosureFreshness {
  status: "fresh" | "due_soon" | "overdue" | "not_applicable" | "unknown" | string;
  label: string;
  severity: "ok" | "warning" | "critical" | "neutral" | string;
  last_reviewed_at: string | null;
  next_review_due_at: string | null;
  days_until_due: number | null;
  due_soon_threshold_days: number;
}

export interface PublicDisclosure {
  code: string;
  public_code: string;
  section: string;
  section_name: string;
  status: "published" | "not_applicable" | string;
  applicability_status: "applicable" | "not_applicable" | string;
  not_applicable_reason: string;
  title: string;
  content_body: string;
  structured_data: Record<string, unknown>;
  external_links: Array<{ label?: string; title?: string; url?: string } | string>;
  documents: PublicDisclosureDocument[];
  published_at: string | null;
  last_reviewed_at: string | null;
  next_review_due_at: string | null;
  freshness: PublicDisclosureFreshness;
  anchor_id: string;
  public_url: string;
  section_url: string;
}

export interface PublicDisclosureSection {
  code: string;
  name: string;
  sequence: number;
  items_count: number;
}

export interface PublicDisclosureSummary {
  total_public_items: number;
  published_items: number;
  not_applicable_items: number;
  review_overdue_items?: number;
  review_due_soon_items?: number;
}

export interface PublicDisclosureResponse {
  tenant: {
    slug: string;
    name: string;
    institution_type: string;
  };
  summary: PublicDisclosureSummary;
  sections: PublicDisclosureSection[];
  results: PublicDisclosure[];
}

export interface PublicDisclosureDetailResponse {
  tenant: {
    slug: string;
    name: string;
    institution_type: string;
  };
  section: {
    code: string;
    name: string;
    sequence: number;
  };
  item: PublicDisclosure;
}

export interface PublicContact {
  tenant: string;
  institution: {
    name: string;
    email: string;
    phone: string;
    address: string;
    city: string;
    state: string;
    country: string;
    address_display?: string;
  };
  directory: Array<{
    name: string;
    designation: string;
    department: string;
    phone: string;
    email: string;
  }>;
}

export interface PublicSearchResult {
  title: string;
  snippet: string;
  source_type: string;
  source_label: string;
  public_url: string;
}

export interface PublicSearchSourceType {
  key: string;
  label: string;
  count: number;
}

export interface PublicSearchPagination {
  count: number;
  unfiltered_count: number;
  limit: number;
  offset: number;
  next_offset: number | null;
  previous_offset: number | null;
}

export interface PublicSearchResponse {
  tenant: {
    slug: string;
    name: string;
  };
  query: string;
  source_type: string;
  source_types: PublicSearchSourceType[];
  pagination: PublicSearchPagination;
  results: PublicSearchResult[];
}

export interface PublicSiteConfig {
  tenant: {
    slug: string;
    name: string;
    short_name: string;
    institution_type: string;
    primary_email: string;
    primary_phone: string;
    address: string;
    city: string;
    state: string;
    country: string;
  };
  settings: {
    default_language: string;
    supported_languages: string[];
    timezone: string;
    public_site_enabled: boolean;
    search_enabled: boolean;
  };
  theme: {
    primary_color: string;
    secondary_color: string;
    accent_color: string;
    font_family: string;
    homepage_layout_key: string;
    logo_url: string;
    favicon_url: string;
    custom_css: Record<string, unknown>;
  };
  website: {
    site_title: string;
    tagline: string;
    template_key: string;
    homepage_template_key: string;
    header_variant: string;
    footer_variant: string;
    default_language: string;
    enabled_languages: string[];
    language_options?: Array<{ code: string; label: string; is_default: boolean }>;
    features: Record<string, boolean>;
    maintenance: { enabled: boolean; message: string };
    seo: Record<string, string>;
  };
  navigation: PublicNavigationTreeItem[];
  public_urls: {
    canonical_base_url: string;
    homepage_url: string;
    robots_txt_url: string;
    sitemap_xml_url: string;
    route_strategy: string;
    route_prefix: string;
    primary_domain: string;
    request_domain: string;
    is_custom_domain_primary: boolean;
    verified_custom_domains: string[];
  };
}


export const PUBLIC_PAGE_REVALIDATE_SECONDS = 120;
export const PUBLIC_SEARCH_REVALIDATE_SECONDS = 30;

function publicFetchOptions(tenantSlug: string, tag: string, revalidate = PUBLIC_PAGE_REVALIDATE_SECONDS) {
  return {
    cache: "force-cache" as RequestCache,
    next: { revalidate, tags: [`public:${tenantSlug}`, `public:${tenantSlug}:${tag}`] },
  };
}

interface PublicListResponse<T> {
  tenant: string;
  results: T[];
}

export interface PublicNavigationTreeItem {
  id: string;
  parent: string | null;
  menu_area: string;
  label: string;
  label_i18n: Record<string, string>;
  url: string;
  link_type: string;
  icon_key: string;
  audience: string;
  module_dependency: string;
  permission_visibility: string;
  sequence: number;
  opens_new_tab: boolean;
  children: PublicNavigationTreeItem[];
}

export interface PublicHomepageSection {
  id?: string;
  section_key: string;
  title: string;
  subtitle: string;
  section_type: string;
  source_type: string;
  source_query: Record<string, unknown>;
  content: Record<string, unknown>;
  layout: Record<string, unknown>;
  style: Record<string, unknown>;
  sequence: number;
  is_active?: boolean;
  rendered_content?: {
    items: Array<Record<string, unknown>>;
    item_count: number;
    validation: { errors: string[]; warnings: string[] };
  };
}

export interface PublicQuickLinkGroup {
  id?: string;
  name: string;
  area: string;
  audience: string;
  sequence: number;
  is_active?: boolean;
  links: Array<{ id?: string; label: string; url: string; icon_key: string; module_dependency: string; sequence: number; is_active?: boolean }>;
}

export interface PublicFooterColumn {
  id?: string;
  title: string;
  sequence: number;
  is_active?: boolean;
  links: Array<{ id?: string; label: string; url: string; link_type: string; opens_new_tab: boolean; sequence: number; is_active?: boolean }>;
}

export interface PublicHomepageBuilderPayload {
  tenant: string;
  website: PublicSiteConfig["website"];
  navigation: PublicNavigationTreeItem[];
  sections: PublicHomepageSection[];
  quick_link_groups: PublicQuickLinkGroup[];
  footer: PublicFooterColumn[];
}

export interface PublicHomeData {
  tenantSlug: string;
  siteConfig: PublicSiteConfig;
  homepage: PublicHomepageBuilderPayload;
  pages: PublicPage[];
  notices: PublicNotice[];
  disclosures: PublicDisclosure[];
  disclosureSummary: PublicDisclosureSummary;
  contact: PublicContact;
}

export function publicAssetUrl(pathOrUrl: string): string {
  if (!pathOrUrl) return "";
  if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) {
    return pathOrUrl;
  }
  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return `${apiBase}${pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`}`;
}

export function groupDisclosuresBySection(disclosures: PublicDisclosure[]) {
  const grouped = new Map<string, { sectionName: string; items: PublicDisclosure[] }>();
  for (const item of disclosures) {
    const current = grouped.get(item.section) ?? { sectionName: item.section_name, items: [] };
    current.items.push(item);
    grouped.set(item.section, current);
  }
  return Array.from(grouped.entries()).map(([sectionCode, value]) => ({
    sectionCode,
    sectionName: value.sectionName,
    items: value.items,
  }));
}

export function normalizeExternalLink(link: PublicDisclosure["external_links"][number]) {
  if (typeof link === "string") {
    return { label: link, url: link };
  }
  const url = link.url ?? "";
  const label = link.label ?? link.title ?? url;
  return { label, url };
}

export async function fetchPublicPages(tenantSlug: string, languageCode?: string): Promise<PublicPage[]> {
  const query = languageCode ? { lang: languageCode } : undefined;
  const payload = await apiFetch<PublicListResponse<PublicPage>>(`/api/v1/public/${tenantSlug}/pages/`, { ...publicFetchOptions(tenantSlug, "pages"), query });
  return payload.results;
}

export async function fetchPublicPageDetail(tenantSlug: string, slug: string, languageCode?: string): Promise<PublicStructuredPageDetail> {
  const query = languageCode ? { lang: languageCode } : undefined;
  return apiFetch<PublicStructuredPageDetail>(`/api/v1/public/${tenantSlug}/pages/${slug}/`, { ...publicFetchOptions(tenantSlug, `page:${slug}`), query });
}

export async function fetchPublicNoticePayload(
  tenantSlug: string,
  filters: { category?: string; noticeType?: string; q?: string } = {},
): Promise<PublicNoticeResponse> {
  const query = {
    category: filters.category || undefined,
    notice_type: filters.noticeType || undefined,
    q: filters.q || undefined,
  };
  return apiFetch<PublicNoticeResponse>(`/api/v1/public/${tenantSlug}/notices/`, {
    ...publicFetchOptions(tenantSlug, "notices"),
    query,
  });
}

export async function fetchPublicNotices(tenantSlug: string): Promise<PublicNotice[]> {
  const payload = await fetchPublicNoticePayload(tenantSlug);
  return payload.results;
}

export async function fetchPublicDocuments(tenantSlug: string, category?: string, q?: string): Promise<PublicDocumentsResponse> {
  return apiFetch<PublicDocumentsResponse>(`/api/v1/public/${tenantSlug}/documents/`, {
    ...publicFetchOptions(tenantSlug, "documents"),
    query: { category: category || undefined, q: q || undefined },
  });
}

export async function fetchPublicGallery(tenantSlug: string): Promise<PublicGalleryAlbum[]> {
  const payload = await apiFetch<PublicGalleryResponse>(`/api/v1/public/${tenantSlug}/gallery/`, publicFetchOptions(tenantSlug, "gallery"));
  return payload.results;
}

export async function fetchPublicDisclosures(tenantSlug: string): Promise<PublicDisclosureResponse> {
  return apiFetch<PublicDisclosureResponse>(`/api/v1/public/${tenantSlug}/disclosures/`, publicFetchOptions(tenantSlug, "disclosures"));
}

export async function fetchPublicDisclosureDetail(tenantSlug: string, code: string): Promise<PublicDisclosureDetailResponse> {
  return apiFetch<PublicDisclosureDetailResponse>(`/api/v1/public/${tenantSlug}/disclosures/${code}/`, publicFetchOptions(tenantSlug, `disclosure:${code}`));
}

export async function fetchPublicContact(tenantSlug: string): Promise<PublicContact> {
  return apiFetch<PublicContact>(`/api/v1/public/${tenantSlug}/contact/`, publicFetchOptions(tenantSlug, "contact"));
}

export async function fetchPublicSearch(
  tenantSlug: string,
  queryText: string,
  options: { sourceType?: string; limit?: number; offset?: number } = {},
): Promise<PublicSearchResponse> {
  return apiFetch<PublicSearchResponse>(`/api/v1/public/${tenantSlug}/search/`, {
    ...publicFetchOptions(tenantSlug, "search", PUBLIC_SEARCH_REVALIDATE_SECONDS),
    query: {
      q: queryText,
      source_type: options.sourceType && options.sourceType !== "all" ? options.sourceType : undefined,
      limit: options.limit,
      offset: options.offset,
    },
  });
}

export async function fetchPublicSiteConfig(tenantSlug: string): Promise<PublicSiteConfig> {
  return apiFetch<PublicSiteConfig>(`/api/v1/public/${tenantSlug}/site-config/`, publicFetchOptions(tenantSlug, "site-config"));
}

export async function fetchPublicHomepageBuilder(tenantSlug: string): Promise<PublicHomepageBuilderPayload> {
  return apiFetch<PublicHomepageBuilderPayload>(`/api/v1/public/${tenantSlug}/homepage/`, publicFetchOptions(tenantSlug, "homepage"));
}

export async function fetchPublicHomeData(tenantSlug: string): Promise<PublicHomeData> {
  const [siteConfig, homepage, pages, notices, disclosurePayload, contact] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    fetchPublicHomepageBuilder(tenantSlug),
    fetchPublicPages(tenantSlug),
    fetchPublicNotices(tenantSlug),
    fetchPublicDisclosures(tenantSlug),
    fetchPublicContact(tenantSlug),
  ]);

  return {
    tenantSlug,
    siteConfig,
    homepage,
    pages,
    notices,
    disclosures: disclosurePayload.results,
    disclosureSummary: disclosurePayload.summary,
    contact,
  };
}
