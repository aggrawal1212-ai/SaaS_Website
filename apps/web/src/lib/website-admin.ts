import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface WebsiteSampleContentActionGroup {
  key: string;
  title: string;
  detail: string;
  action_url: string;
  open_count: number;
  total_count: number;
  examples: string[];
}

export interface WebsiteSampleContentGuidance {
  is_sample_site: boolean;
  blueprint_key: string;
  blueprint_label: string;
  status: string;
  summary: string;
  open_sample_marker_count: number;
  tracked_counts: Record<string, number>;
  expected_counts?: Record<string, number>;
  editable_scope?: string[];
  action_groups: WebsiteSampleContentActionGroup[];
  launch_blocking: boolean;
  note?: string;
}

export interface WebsiteSampleContentReviewResult {
  tenant: string;
  group_key: "pages" | "homepage_sections" | "documents" | "gallery" | "all" | string;
  updated: Record<string, number>;
  detail: string;
  acceptance: {
    tenant: string;
    status: string;
    passed: boolean;
    summary: string;
    guidance: WebsiteSampleContentGuidance;
  };
}

export interface WebsiteConfigPayload {
  id: string;
  tenant_slug: string;
  site_title: string;
  tagline: string;
  default_template_key: string;
  homepage_template_key: string;
  header_variant: string;
  footer_variant: string;
  default_language: string;
  enabled_languages: string[];
  enable_language_switch: boolean;
  enable_notice_ticker: boolean;
  enable_admission_alert: boolean;
  enable_search: boolean;
  enable_accessibility_toolbar: boolean;
  enable_dark_mode_toggle: boolean;
  enable_breadcrumbs: boolean;
  enable_public_login_links: boolean;
  maintenance_mode: boolean;
  maintenance_message: string;
  robots_policy: string;
  homepage_meta_title: string;
  homepage_meta_description: string;
  custom_css_limited: string;
  custom_head_scripts_disabled_locally: boolean;
  sample_content_metadata: Record<string, unknown>;
}

export interface WebsiteTemplatePreset {
  id: string;
  key: string;
  name: string;
  institution_type: string;
  description: string;
  is_system: boolean;
  is_active: boolean;
}

export interface WebsiteTemplatePresetPreview {
  key: string;
  name: string;
  institution_type: string;
  description: string;
  theme: Record<string, unknown>;
  navigation: Array<Record<string, unknown>>;
  homepage_sections: Array<Record<string, unknown>>;
  footer: Array<{ title?: string; links?: Array<Record<string, unknown>> }>;
  page_types: string[];
  record_counts: Record<string, number>;
}

export interface WebsiteNavigationItem {
  id: string;
  parent: string | null;
  parent_label: string;
  menu_area: string;
  label: string;
  label_i18n: Record<string, string>;
  url: string;
  page: string | null;
  page_title: string;
  document: string | null;
  document_name: string;
  link_type: string;
  icon_key: string;
  audience: string;
  module_dependency: string;
  permission_visibility: string;
  sequence: number;
  is_active: boolean;
  opens_new_tab: boolean;
  starts_at: string | null;
  ends_at: string | null;
  child_count: number;
}

export interface WebsiteNavigationTreeItem {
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
  children: WebsiteNavigationTreeItem[];
}

export interface WebsiteOverview {
  config: {
    site_title: string;
    tagline: string;
    template_key: string;
    homepage_template_key: string;
    default_language: string;
    enabled_languages: string[];
    features: Record<string, boolean>;
    maintenance: { enabled: boolean; message: string };
    seo: Record<string, string>;
  };
  counts: Record<string, number>;
  recent_homepage_sections: Array<{
    id: string;
    section_key: string;
    title: string;
    section_type: string;
    source_type: string;
    sequence: number;
    is_active: boolean;
  }>;
  footer_columns: Array<{
    id: string;
    title: string;
    sequence: number;
    is_active: boolean;
    link_count: number;
  }>;
  sample_content_guidance: WebsiteSampleContentGuidance;
}

export interface WebsiteHealth {
  tenant: string;
  status: string;
  critical_messages: string[];
  checks: Record<string, unknown>;
  onboarding?: { status: string; score: number; summary: WebsiteOnboardingChecklist["summary"] };
  checked_at: string;
}

export interface WebsiteBrokenLinks {
  tenant: string;
  status: string;
  critical_count: number;
  warning_count: number;
  issues: Array<{ source: string; id: string; label: string; severity: string; message: string }>;
}

export interface WebsiteCompliancePageItem {
  key: string;
  title: string;
  severity: string;
  passed: boolean;
  detail: string;
  public_url: string;
  dashboard_url: string;
  page_id: string | null;
  page_slug: string | null;
}

export interface WebsiteCompliancePages {
  tenant: string;
  summary: {
    total: number;
    passed: number;
    critical_missing: number;
    warning_missing: number;
    disclosure_coverage_percent: number;
  };
  disclosures: Record<string, number>;
  items: WebsiteCompliancePageItem[];
}

export interface WebsitePublishReadinessCriterion {
  key: string;
  title: string;
  category: string;
  severity: string;
  passed: boolean;
  detail: string;
  action_url: string;
}

export interface WebsitePublishReadiness {
  tenant: string;
  status: string;
  score: number;
  summary: { total: number; passed: number; critical_failed: number; warning_failed: number };
  criteria: WebsitePublishReadinessCriterion[];
  next_actions: Array<{ title: string; severity: string; detail: string; action_url: string }>;
  compliance_pages: WebsiteCompliancePages;
  broken_links: WebsiteBrokenLinks;
  published_page_issues: Array<Record<string, unknown>>;
  reusable_block_issues: Array<Record<string, unknown>>;
  sample_content_guidance: WebsiteSampleContentGuidance;
  checked_at: string;
}

export interface WebsiteLocalizationLanguage {
  code: string;
  label: string;
  is_default: boolean;
  published_page_translations: number;
  draft_or_review_translations: number;
  translation_records: number;
  coverage_percent: number;
}

export interface WebsiteLocalizationSummary {
  tenant: string;
  default_language: string;
  enabled_languages: WebsiteLocalizationLanguage[];
  language_switch_enabled: boolean;
  published_page_count: number;
  translation_status_counts: Record<string, number>;
  missing_public_page_translations: Record<string, Array<{ id: string; title: string; slug: string; page_type_key: string }>>;
  summary: { languages_total: number; non_default_languages: number; lowest_coverage_percent: number };
  checked_at: string;
}

export interface WebsiteAccessibilityAudit {
  tenant: string;
  status: string;
  score: number;
  summary: { total: number; passed: number; critical_failed: number; warning_failed: number };
  criteria: Array<{ key: string; title: string; severity: string; passed: boolean; detail: string; action_url: string }>;
  next_actions: Array<{ title: string; severity: string; detail: string; action_url: string }>;
  checked_at: string;
}

export interface PresetApplyResult {
  preset_key: string;
  created: Record<string, number>;
  updated: Record<string, number>;
  skipped_existing: Record<string, number>;
}


export interface WebsiteHomepageSection {
  id: string;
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
  is_active: boolean;
  visibility_rule?: Record<string, unknown>;
  validation?: { errors: string[]; warnings: string[] };
  rendered_content?: {
    items: Array<Record<string, unknown>>;
    item_count: number;
    validation: { errors: string[]; warnings: string[] };
  };
}



export interface HomepageEditorField {
  key: string;
  label: string;
  field_type: "short_text" | "long_text" | "url" | "number" | "date" | string;
  required?: boolean;
  default?: string | number;
  minimum?: number;
  maximum?: number;
}

export interface HomepageSectionEditorDefinition {
  key: string;
  label: string;
  description: string;
  editor_mode: string;
  default_source_type: string;
  max_items: number;
  item_label: string;
  content_collection_key: string;
  fields: HomepageEditorField[];
  source_fields: HomepageEditorField[];
  sample_content: Record<string, unknown>;
  sample_source_query: Record<string, unknown>;
  sample_layout: Record<string, unknown>;
  sample_style: Record<string, unknown>;
}

export interface HomepageSectionEditorCatalog {
  section_types: Array<{ key: string; label: string }>;
  source_types: Array<{ key: string; label: string }>;
  editor_modes: Array<{ key: string; label: string }>;
  sections: HomepageSectionEditorDefinition[];
}

export interface WebsitePageTypeField {
  field_key: string;
  label: string;
  field_type: string;
  required: boolean;
  help_text?: string;
  validation?: Record<string, unknown>;
  sequence: number;
}

export interface WebsitePageType {
  id: string;
  key: string;
  name: string;
  description: string;
  requires_approval: boolean;
  fields: WebsitePageTypeField[];
}


export interface WebsitePageWorkflowState {
  latest_status: string;
  latest_version_id: string | null;
  latest_version_number: number | null;
  pending_review_version_id: string | null;
  approved_version_id: string | null;
  can_submit: boolean;
  can_publish_approved: boolean;
}

export interface WebsiteReviewQueueItem {
  id: string;
  content_type: string;
  object_id: string;
  version_number: number;
  status: string;
  change_summary: string;
  snapshot: Record<string, unknown>;
  page: { id: string; slug: string; title: string; status: string; page_type_key: string };
  created_by_email: string;
  published_by_email: string;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WebsiteReviewQueue {
  tenant: string;
  summary: { total: number; under_review: number; changes_requested: number; approved: number };
  items: WebsiteReviewQueueItem[];
  checked_at: string;
}

export interface WebsiteWorkflowActionResult {
  action: string;
  page: Record<string, unknown>;
  version: WebsiteReviewQueueItem;
  workflow_state: WebsitePageWorkflowState;
}

export interface WebsiteStructuredPageReadiness {
  page_type: WebsitePageType;
  missing_required_fields: Array<{ field_key: string; label: string }>;
  field_errors: Record<string, string>;
  warnings: string[];
  publish_ready: boolean;
}

export interface WebsiteStructuredPage {
  id: string;
  slug: string;
  title: string;
  summary: string;
  page_type_key: string;
  content_body: string;
  structured_content: Record<string, unknown>;
  layout: Record<string, unknown>;
  status: string;
  seo_title: string;
  seo_description: string;
  published_at: string | null;
  page_readiness: WebsiteStructuredPageReadiness;
  workflow_state: WebsitePageWorkflowState;
  public_url: string;
  created_at: string;
  updated_at: string;
}

export interface WebsiteStructuredPagePublishCheck {
  tenant: string;
  page: { id: string; slug: string; title: string; status: string; page_type_key: string; public_url: string };
  status: "ready" | "blocked" | string;
  publish_ready: boolean;
  blocking_issues: Array<{ key: string; title: string; detail: string }>;
  warnings: string[];
  readiness: WebsiteStructuredPageReadiness;
  workflow_state: WebsitePageWorkflowState;
  checked_at: string;
}

export interface WebsiteStructuredPagePreview {
  tenant: string;
  page: WebsiteStructuredPage & { public_url: string };
  schema: WebsitePageType;
  validation: Omit<WebsiteStructuredPageReadiness, "page_type">;
  rendered_blocks: Array<{ field_key: string; label: string; field_type: string; value: unknown }>;
  publish_check?: WebsiteStructuredPagePublishCheck;
  preview_mode?: { is_dashboard_preview: boolean; can_show_unpublished: boolean; note: string };
}

export interface WebsiteStructuredPagePublishResult {
  action: string;
  page: Record<string, unknown>;
  version: WebsiteReviewQueueItem;
  publish_check: WebsiteStructuredPagePublishCheck;
  preview: WebsiteStructuredPagePreview;
  workflow_state: WebsitePageWorkflowState;
}


export interface WebsiteMediaAsset {
  id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  visibility: string;
  storage_path: string;
  url: string | null;
  is_image: boolean;
  is_public_safe: boolean;
  metadata: Record<string, unknown>;
}

export interface WebsiteReusableContentBlock {
  id: string;
  block_key: string;
  title: string;
  block_type: string;
  summary: string;
  content: Record<string, unknown>;
  style: Record<string, unknown>;
  status: string;
  is_active: boolean;
  linked_assets: string[];
  linked_asset_details: WebsiteMediaAsset[];
  validation: { errors: string[]; warnings: string[] };
  created_at: string;
  updated_at: string;
}


export interface WebsiteOnboardingItem {
  key: string;
  title: string;
  category: string;
  severity: string;
  status: string;
  passed: boolean;
  detail: string;
  action_url: string;
  examples: string[];
}

export interface WebsiteOnboardingStage {
  key: string;
  title: string;
  description: string;
  status: string;
  score: number;
  summary: { total: number; completed: number; critical_open: number };
  items: WebsiteOnboardingItem[];
}

export interface WebsiteOnboardingChecklist {
  tenant: string;
  status: string;
  score: number;
  summary: { total: number; completed: number; critical_open: number; stages: number };
  stages: WebsiteOnboardingStage[];
  next_actions: WebsiteOnboardingItem[];
  public_preview_url: string;
  dashboard_urls: Record<string, string>;
  checked_at: string;
}

export interface WebsitePhase1HandoffSummary {
  tenant: string;
  status: string;
  score: number;
  public_demo_url: string;
  dashboard_url: string;
  admin_routes: string[];
  public_routes: string[];
  module_counts: Record<string, number>;
  readiness: { status: string; score: number; summary: WebsitePublishReadiness["summary"] };
  accessibility: { status: string; score: number; summary: WebsiteAccessibilityAudit["summary"] };
  localization: { default_language: string; summary: WebsiteLocalizationSummary["summary"] };
  onboarding: { status: string; score: number; summary: WebsiteOnboardingChecklist["summary"] };
  review_queue: WebsiteReviewQueue["summary"];
  health: { status: string; critical_messages: string[] };
  validation_commands: { backend: Array<{ label: string; command: string }>; frontend: Array<{ label: string; command: string }> };
  handoff_notes: string[];
  checked_at: string;
}


export interface WebsiteHomepageReadinessCriterion {
  key: string;
  title: string;
  category: string;
  severity: string;
  passed: boolean;
  detail: string;
  action_url: string;
  count?: number;
  minimum?: number;
}

export interface WebsiteHomepageReadiness {
  tenant: string;
  status: string;
  score: number;
  summary: { total: number; passed: number; critical_failed: number; warning_failed: number };
  criteria: WebsiteHomepageReadinessCriterion[];
  next_actions: Array<{ title: string; severity: string; detail: string; action_url: string }>;
  section_issues: {
    errors: Array<{ section_key: string; title: string; errors: string[] }>;
    warnings: Array<{ section_key: string; title: string; warnings: string[] }>;
  };
  content_counts: Record<string, number>;
  public_preview_url: string;
  checked_at: string;
}

export interface WebsiteHomepageVisualPreview {
  tenant: { slug: string; name: string; institution_type: string };
  website: WebsiteOverview["config"];
  theme: { primary_color: string; secondary_color: string; accent_color: string; font_family: string; homepage_layout_key: string; logo_url: string; favicon_url: string; custom_css: Record<string, unknown> };
  contact: {
    institution: { name: string; email: string; phone: string; address: string; city: string; state: string; country: string };
    directory: Array<{ name: string; designation: string; department: string; phone: string; email: string }>;
  };
  navigation: WebsiteNavigationTreeItem[];
  sections: WebsiteHomepageSection[];
  quick_link_groups: Array<{
    id: string;
    name: string;
    area: string;
    audience: string;
    sequence: number;
    is_active: boolean;
    links: Array<{ id: string; label: string; url: string; icon_key: string; module_dependency?: string; sequence: number; is_active: boolean }>;
  }>;
  footer: Array<{
    id: string;
    title: string;
    sequence: number;
    is_active: boolean;
    links: Array<{ id: string; label: string; url: string; link_type: string; sequence: number; opens_new_tab: boolean; is_active: boolean }>;
  }>;
  readiness: WebsiteHomepageReadiness;
  preview_mode: { is_dashboard_preview: boolean; can_show_unpublished: boolean; note: string };
  public_preview_url: string;
}

export interface WebsiteRenderPreview {
  tenant: { slug: string; name: string; institution_type: string };
  website: WebsiteOverview["config"];
  navigation: Record<string, WebsiteNavigationTreeItem[]>;
  homepage_sections: WebsiteHomepageSection[];
  homepage_readiness: WebsiteHomepageReadiness;
  homepage_visual_preview: WebsiteHomepageVisualPreview;
  public_preview_url: string;
  preview_mode: { is_dashboard_preview: boolean; can_show_unpublished: boolean; note: string };
  quick_link_groups: Array<{
    id: string;
    name: string;
    area: string;
    audience: string;
    sequence: number;
    is_active: boolean;
    links: Array<{ id: string; label: string; url: string; icon_key: string; sequence: number; is_active: boolean }>;
  }>;
  footer: Array<{
    id: string;
    title: string;
    sequence: number;
    is_active: boolean;
    links: Array<{ id: string; label: string; url: string; link_type: string; sequence: number; opens_new_tab: boolean; is_active: boolean }>;
  }>;
  reusable_blocks: WebsiteReusableContentBlock[];
  publish_readiness: WebsitePublishReadiness;
  broken_links: WebsiteBrokenLinks;
  localization: WebsiteLocalizationSummary;
  accessibility: WebsiteAccessibilityAudit;
}

export async function fetchWebsiteOverview(): Promise<WebsiteOverview> {
  return authenticatedFetch<WebsiteOverview>("/api/v1/website/overview/");
}

export async function markWebsiteSampleContentReviewed(payload: {
  group_key: "pages" | "homepage_sections" | "documents" | "gallery" | "all" | string;
  item_ids?: string[];
  reason?: string;
}): Promise<WebsiteSampleContentReviewResult> {
  return authenticatedFetch<WebsiteSampleContentReviewResult>("/api/v1/website/sample-content/review/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsiteConfig(): Promise<WebsiteConfigPayload> {
  return authenticatedFetch<WebsiteConfigPayload>("/api/v1/website/config/");
}

export async function updateWebsiteConfig(payload: Partial<WebsiteConfigPayload>): Promise<WebsiteConfigPayload> {
  return authenticatedFetch<WebsiteConfigPayload>("/api/v1/website/config/", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsitePresets(): Promise<WebsiteTemplatePreset[]> {
  const payload = await authenticatedFetch<WebsiteTemplatePreset[] | PaginatedResponse<WebsiteTemplatePreset>>("/api/v1/website/presets/");
  return listResults(payload);
}

export async function fetchWebsitePresetPreview(presetKey: string): Promise<WebsiteTemplatePresetPreview> {
  return authenticatedFetch<WebsiteTemplatePresetPreview>(`/api/v1/website/presets/${presetKey}/preview/`);
}

export async function applyWebsitePreset(presetKey: string, forceUpdateExisting = false): Promise<PresetApplyResult> {
  return authenticatedFetch<PresetApplyResult>("/api/v1/website/presets/apply/", {
    method: "POST",
    body: JSON.stringify({ preset_key: presetKey, force_update_existing: forceUpdateExisting }),
  });
}

export async function fetchWebsiteNavigation(menuArea?: string): Promise<WebsiteNavigationItem[]> {
  const query = menuArea ? `?menu_area=${encodeURIComponent(menuArea)}` : "";
  const payload = await authenticatedFetch<WebsiteNavigationItem[] | PaginatedResponse<WebsiteNavigationItem>>(`/api/v1/website/navigation/${query}`);
  return listResults(payload);
}

export async function createWebsiteNavigationItem(payload: Partial<WebsiteNavigationItem>): Promise<WebsiteNavigationItem> {
  return authenticatedFetch<WebsiteNavigationItem>("/api/v1/website/navigation/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsiteNavigationTree(): Promise<Record<string, WebsiteNavigationTreeItem[]>> {
  return authenticatedFetch<Record<string, WebsiteNavigationTreeItem[]>>("/api/v1/website/navigation/tree/?include_inactive=1");
}

export async function fetchWebsiteRenderPreview(): Promise<WebsiteRenderPreview> {
  return authenticatedFetch<WebsiteRenderPreview>("/api/v1/website/render-preview/");
}

export async function fetchWebsiteHomepagePreview(includeInactive = true): Promise<WebsiteHomepageVisualPreview> {
  const query = includeInactive ? "?include_inactive=1" : "?include_inactive=0";
  return authenticatedFetch<WebsiteHomepageVisualPreview>(`/api/v1/website/homepage-preview/${query}`);
}

export async function fetchWebsiteHomepageReadiness(includeInactive = false): Promise<WebsiteHomepageReadiness> {
  const query = includeInactive ? "?include_inactive=1" : "";
  return authenticatedFetch<WebsiteHomepageReadiness>(`/api/v1/website/homepage-readiness/${query}`);
}

export async function fetchWebsiteOnboardingChecklist(): Promise<WebsiteOnboardingChecklist> {
  return authenticatedFetch<WebsiteOnboardingChecklist>("/api/v1/website/onboarding-checklist/");
}

export async function fetchWebsitePhase1HandoffSummary(): Promise<WebsitePhase1HandoffSummary> {
  return authenticatedFetch<WebsitePhase1HandoffSummary>("/api/v1/website/phase1-handoff/");
}

export async function fetchWebsiteBrokenLinks(): Promise<WebsiteBrokenLinks> {
  return authenticatedFetch<WebsiteBrokenLinks>("/api/v1/website/broken-links/");
}

export async function fetchWebsitePublishReadiness(): Promise<WebsitePublishReadiness> {
  return authenticatedFetch<WebsitePublishReadiness>("/api/v1/website/publish-readiness/");
}

export async function fetchWebsiteLocalizationSummary(): Promise<WebsiteLocalizationSummary> {
  return authenticatedFetch<WebsiteLocalizationSummary>("/api/v1/website/localization/summary/");
}

export async function fetchWebsiteAccessibilityAudit(): Promise<WebsiteAccessibilityAudit> {
  return authenticatedFetch<WebsiteAccessibilityAudit>("/api/v1/website/accessibility/audit/");
}

export async function fetchWebsiteCompliancePages(): Promise<WebsiteCompliancePages> {
  return authenticatedFetch<WebsiteCompliancePages>("/api/v1/website/compliance-pages/");
}

export async function fetchWebsiteHealth(): Promise<WebsiteHealth> {
  return authenticatedFetch<WebsiteHealth>("/api/v1/website/health/");
}


export async function fetchHomepageSectionEditorCatalog(): Promise<HomepageSectionEditorCatalog> {
  return authenticatedFetch<HomepageSectionEditorCatalog>("/api/v1/website/homepage-section-types/");
}

export async function createHomepageSection(payload: Partial<WebsiteHomepageSection>): Promise<WebsiteHomepageSection> {
  return authenticatedFetch<WebsiteHomepageSection>("/api/v1/website/homepage-sections/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deleteHomepageSection(sectionId: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/website/homepage-sections/${sectionId}/`, {
    method: "DELETE",
  });
}

export async function fetchHomepageSections(): Promise<WebsiteHomepageSection[]> {
  const payload = await authenticatedFetch<WebsiteHomepageSection[] | PaginatedResponse<WebsiteHomepageSection>>("/api/v1/website/homepage-sections/");
  return listResults(payload);
}

export async function updateHomepageSection(sectionId: string, payload: Partial<WebsiteHomepageSection>): Promise<WebsiteHomepageSection> {
  return authenticatedFetch<WebsiteHomepageSection>(`/api/v1/website/homepage-sections/${sectionId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function reorderHomepageSections(items: Array<{ id: string; sequence: number; is_active?: boolean }>): Promise<{ updated: number; items: Array<{ id: string; sequence: number; is_active: boolean }> }> {
  return authenticatedFetch<{ updated: number; items: Array<{ id: string; sequence: number; is_active: boolean }> }>("/api/v1/website/homepage-sections/reorder/", {
    method: "POST",
    body: JSON.stringify({ items }),
  });
}


export async function fetchWebsitePageTypes(): Promise<WebsitePageType[]> {
  const payload = await authenticatedFetch<WebsitePageType[] | PaginatedResponse<WebsitePageType>>("/api/v1/website/page-types/");
  return listResults(payload);
}

export async function fetchWebsiteStructuredPages(): Promise<WebsiteStructuredPage[]> {
  const payload = await authenticatedFetch<WebsiteStructuredPage[] | PaginatedResponse<WebsiteStructuredPage>>("/api/v1/website/pages/");
  return listResults(payload);
}

export async function createWebsiteStructuredPage(payload: Partial<WebsiteStructuredPage>): Promise<WebsiteStructuredPage> {
  return authenticatedFetch<WebsiteStructuredPage>("/api/v1/website/pages/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteStructuredPage(pageId: string, payload: Partial<WebsiteStructuredPage>): Promise<WebsiteStructuredPage> {
  return authenticatedFetch<WebsiteStructuredPage>(`/api/v1/website/pages/${pageId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsiteStructuredPagePreview(pageId: string): Promise<WebsiteStructuredPagePreview> {
  return authenticatedFetch<WebsiteStructuredPagePreview>(`/api/v1/website/pages/${pageId}/preview/`);
}

export async function fetchWebsiteStructuredPagePublishCheck(pageId: string): Promise<WebsiteStructuredPagePublishCheck> {
  return authenticatedFetch<WebsiteStructuredPagePublishCheck>(`/api/v1/website/pages/${pageId}/publish-check/`);
}

export async function publishWebsiteStructuredPage(pageId: string, changeSummary = ""): Promise<WebsiteStructuredPagePublishResult> {
  return authenticatedFetch<WebsiteStructuredPagePublishResult>(`/api/v1/website/pages/${pageId}/publish/`, {
    method: "POST",
    body: JSON.stringify({ change_summary: changeSummary }),
  });
}

export async function validateWebsiteStructuredPage(payload: {
  page_type_key: string;
  structured_content?: Record<string, unknown>;
  content_body?: string;
}): Promise<WebsiteStructuredPageReadiness> {
  return authenticatedFetch<WebsiteStructuredPageReadiness>("/api/v1/website/pages/validate/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsiteMediaAssets(filters?: { visibility?: string; media_type?: string; q?: string }): Promise<WebsiteMediaAsset[]> {
  const params = new URLSearchParams();
  if (filters?.visibility) params.set("visibility", filters.visibility);
  if (filters?.media_type) params.set("media_type", filters.media_type);
  if (filters?.q) params.set("q", filters.q);
  const query = params.toString() ? `?${params.toString()}` : "";
  const payload = await authenticatedFetch<WebsiteMediaAsset[] | PaginatedResponse<WebsiteMediaAsset>>(`/api/v1/website/media-assets/${query}`);
  return listResults(payload);
}


export async function fetchWebsiteReviewQueue(status?: string): Promise<WebsiteReviewQueue> {
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  return authenticatedFetch<WebsiteReviewQueue>(`/api/v1/website/review-queue/${query}`);
}

export async function runWebsitePageWorkflowAction(
  pageId: string,
  action: "submit_for_review" | "approve" | "request_changes" | "publish_approved" | "archive",
  changeSummary = "",
): Promise<WebsiteWorkflowActionResult> {
  return authenticatedFetch<WebsiteWorkflowActionResult>(`/api/v1/website/pages/${pageId}/workflow/`, {
    method: "POST",
    body: JSON.stringify({ action, change_summary: changeSummary }),
  });
}

export async function fetchWebsiteReusableBlocks(): Promise<WebsiteReusableContentBlock[]> {
  const payload = await authenticatedFetch<WebsiteReusableContentBlock[] | PaginatedResponse<WebsiteReusableContentBlock>>("/api/v1/website/reusable-blocks/");
  return listResults(payload);
}

export async function createWebsiteReusableBlock(payload: Partial<WebsiteReusableContentBlock>): Promise<WebsiteReusableContentBlock> {
  return authenticatedFetch<WebsiteReusableContentBlock>("/api/v1/website/reusable-blocks/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteReusableBlock(blockId: string, payload: Partial<WebsiteReusableContentBlock>): Promise<WebsiteReusableContentBlock> {
  return authenticatedFetch<WebsiteReusableContentBlock>(`/api/v1/website/reusable-blocks/${blockId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsiteReusableBlockPreview(blockId: string): Promise<WebsiteReusableContentBlock> {
  return authenticatedFetch<WebsiteReusableContentBlock>(`/api/v1/website/reusable-blocks/${blockId}/preview/`);
}

export interface AcademicWebsiteFeature {
  key: string;
  name: string;
  group_key: string;
  description: string;
  page_type_key: string;
  slug: string;
  title: string;
  summary: string;
  menu_label: string;
  sequence: number;
  recommended_for: string[];
  required_by: string[];
  data_source: string;
  owner_hint: string;
  homepage_section_type: string | null;
  tags: string[];
  public_url?: string;
  existing?: {
    page_id: string | null;
    page_status: string | null;
    has_page: boolean;
    has_navigation: boolean;
    has_homepage_section: boolean;
  };
  page_type?: WebsitePageType;
}

export interface AcademicWebsiteFeatureGroup {
  key: string;
  title: string;
  description: string;
  features: AcademicWebsiteFeature[];
}

export interface AcademicWebsiteFeatureCatalog {
  groups: AcademicWebsiteFeatureGroup[];
  summary: {
    groups: number;
    features: number;
    ugc_marked_features: number;
    system_page_types: number;
  };
}

export interface AcademicWebsiteFeatureGenerationResult {
  requested: number;
  created: Record<string, number>;
  updated: Record<string, number>;
  skipped: Record<string, number>;
  invalid_feature_keys: string[];
  feature_results: Array<{ key: string; name: string; actions: Array<Record<string, unknown>> }>;
  dry_run: boolean;
}

export async function fetchAcademicWebsiteFeatureCatalog(): Promise<AcademicWebsiteFeatureCatalog> {
  return authenticatedFetch<AcademicWebsiteFeatureCatalog>("/api/v1/website/academic-features/");
}

export async function generateAcademicWebsiteFeatures(payload: {
  feature_keys: string[];
  publish_pages?: boolean;
  create_navigation?: boolean;
  create_homepage_sections?: boolean;
  force_update_existing?: boolean;
  dry_run?: boolean;
}): Promise<AcademicWebsiteFeatureGenerationResult> {
  return authenticatedFetch<AcademicWebsiteFeatureGenerationResult>("/api/v1/website/academic-features/generate/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface WebsiteSetupWizardTenantIdentity {
  slug: string;
  name: string;
  short_name: string;
  institution_type: string;
  status: string;
  primary_email: string;
  primary_phone: string;
  address: string;
  city: string;
  state: string;
  country: string;
}

export interface WebsiteSetupWizardPreset {
  key: string;
  name: string;
  institution_type: string;
  description: string;
  design_preset_key: string;
  feature_keys: string[];
  homepage_section_keys: string[];
  languages: string[];
  default_language: string;
  audience: string;
  feature_count: number;
  existing_feature_count: number;
  selected?: boolean;
}

export interface WebsiteSetupWizardHomepageSectionOption {
  key: string;
  name: string;
  description: string;
  source: string;
  recommended: boolean;
}


export interface WebsiteSetupStarterMode {
  key: "blank" | "sample" | string;
  name: string;
  description: string;
  recommended: boolean;
}

export interface WebsiteDemoBlueprintSummary {
  key: string;
  institution_type: string;
  label: string;
  sample_institution_name: string;
  sample_short_name: string;
  theme_hint: string;
  summary: string;
  route_keys: string[];
  editable_scope: string[];
  counts: Record<string, number>;
}

export interface WebsiteDemoBlueprintApplyResult {
  blueprint_key: string;
  tenant_slug: string;
  dry_run: boolean;
  force_update_existing: boolean;
  use_tenant_identity: boolean;
  created: Record<string, number>;
  updated: Record<string, number>;
  skipped: Record<string, number>;
  warnings: string[];
  public_preview_url: string;
}

export interface WebsiteSetupWizardCatalog {
  tenant: WebsiteSetupWizardTenantIdentity;
  current_config: {
    site_title: string;
    tagline: string;
    default_template_key: string;
    homepage_template_key: string;
    default_language: string;
    enabled_languages: string[];
    enable_language_switch: boolean;
    enable_search: boolean;
    enable_accessibility_toolbar: boolean;
    enable_notice_ticker: boolean;
    enable_breadcrumbs: boolean;
  };
  setup_state: {
    applied: boolean;
    status: string;
    dashboard_url: string;
    setup_url: string;
    public_preview_url: string;
    counts: Record<string, number>;
  };
  wizard_presets: WebsiteSetupWizardPreset[];
  design_presets: WebsiteTemplatePreset[];
  homepage_sections: WebsiteSetupWizardHomepageSectionOption[];
  academic_feature_catalog: AcademicWebsiteFeatureCatalog;
  starter_modes: WebsiteSetupStarterMode[];
  demo_blueprints: WebsiteDemoBlueprintSummary[];
  recommended_demo_blueprint: WebsiteDemoBlueprintSummary;
  recommended: WebsiteSetupWizardPreset;
  onboarding: WebsiteOnboardingChecklist;
  publish_readiness: WebsitePublishReadiness;
  sample_content_guidance: WebsiteSampleContentGuidance;
}

export interface WebsiteSetupWizardPayload {
  wizard_preset_key?: string;
  design_preset_key?: string;
  institution_type?: string;
  site_title?: string;
  tagline?: string;
  default_language?: string;
  enabled_languages?: string[];
  primary_email?: string;
  primary_phone?: string;
  address?: string;
  city?: string;
  state?: string;
  homepage_meta_title?: string;
  homepage_meta_description?: string;
  feature_keys?: string[];
  homepage_section_keys?: string[];
  apply_design_preset?: boolean;
  create_navigation?: boolean;
  create_homepage_sections?: boolean;
  deactivate_unselected_homepage_sections?: boolean;
  publish_pages?: boolean;
  force_update_existing?: boolean;
  enable_language_switch?: boolean;
  enable_search?: boolean;
  enable_accessibility_toolbar?: boolean;
  enable_notice_ticker?: boolean;
  enable_breadcrumbs?: boolean;
  starter_mode?: "blank" | "sample" | string;
  demo_blueprint_key?: string;
  mark_active?: boolean;
}

export interface WebsiteSetupWizardPlan {
  dry_run: boolean;
  wizard_preset: WebsiteSetupWizardPreset;
  design_preset_key: string;
  valid_design_preset: boolean;
  starter: {
    mode: "blank" | "sample" | string;
    demo_blueprint_key: string;
    demo_blueprint_valid: boolean;
    demo_blueprint: WebsiteDemoBlueprintSummary;
    demo_blueprint_result: WebsiteDemoBlueprintApplyResult | null;
  };
  site_identity: {
    site_title: string;
    tagline: string;
    default_language: string;
    enabled_languages: string[];
  };
  selected: {
    feature_keys: string[];
    homepage_section_keys: string[];
    feature_count: number;
    homepage_section_count: number;
    invalid_feature_keys: string[];
    invalid_homepage_section_keys: string[];
  };
  actions: {
    apply_design_preset: boolean;
    create_pages: boolean;
    create_navigation: boolean;
    create_homepage_sections: boolean;
    publish_pages: boolean;
    force_update_existing: boolean;
  };
  planned_records: Record<string, number>;
  feature_preview: Record<string, unknown>;
  preset_preview: WebsiteTemplatePresetPreview | null;
  warnings: string[];
}

export interface WebsiteSetupWizardApplyResult {
  wizard_preset_key: string;
  dry_run: boolean;
  updated: Record<string, number>;
  preset_result: PresetApplyResult | null;
  feature_result: AcademicWebsiteFeatureGenerationResult | null;
  demo_blueprint_result: WebsiteDemoBlueprintApplyResult | null;
  selected_homepage_sections: Record<string, number>;
  warnings: string[];
  next_actions: Array<{ title: string; detail: string; url: string }>;
  public_preview_url: string;
}

export async function fetchWebsiteSetupWizard(): Promise<WebsiteSetupWizardCatalog> {
  return authenticatedFetch<WebsiteSetupWizardCatalog>("/api/v1/website/setup-wizard/");
}

export async function previewWebsiteSetupWizard(payload: WebsiteSetupWizardPayload): Promise<WebsiteSetupWizardPlan> {
  return authenticatedFetch<WebsiteSetupWizardPlan>("/api/v1/website/setup-wizard/preview/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function applyWebsiteSetupWizard(payload: WebsiteSetupWizardPayload): Promise<WebsiteSetupWizardApplyResult> {
  return authenticatedFetch<WebsiteSetupWizardApplyResult>("/api/v1/website/setup-wizard/apply/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface WebsiteChoiceOption {
  key: string;
  label: string;
}

export interface WebsiteRecommendedNavigationItem {
  label: string;
  url: string;
  menu_area: string;
  link_type: string;
  sequence: number;
  icon_key?: string;
}

export interface WebsiteRecommendedFooterColumn {
  title: string;
  sequence: number;
  links: Array<{ label: string; url: string; link_type: string; sequence: number }>;
}

export interface WebsiteRecommendedQuickLinkGroup {
  name: string;
  area: string;
  audience: string;
  sequence: number;
  links: Array<{ label: string; url: string; icon_key: string; sequence: number }>;
}

export interface WebsiteLinkBuilderCatalog {
  menu_areas: WebsiteChoiceOption[];
  navigation_link_types: WebsiteChoiceOption[];
  footer_link_types: WebsiteChoiceOption[];
  quick_link_areas: WebsiteChoiceOption[];
  audiences: WebsiteChoiceOption[];
  icons: WebsiteChoiceOption[];
  recommended_navigation: WebsiteRecommendedNavigationItem[];
  recommended_footer: WebsiteRecommendedFooterColumn[];
  recommended_quick_link_groups: WebsiteRecommendedQuickLinkGroup[];
  help: Record<string, string>;
}

export interface WebsiteFooterColumn {
  id: string;
  title: string;
  sequence: number;
  is_active: boolean;
  link_count: number;
}

export interface WebsiteFooterLink {
  id: string;
  column: string;
  column_title: string;
  label: string;
  url: string;
  link_type: string;
  page: string | null;
  page_title: string;
  document: string | null;
  document_name: string;
  sequence: number;
  opens_new_tab: boolean;
  is_active: boolean;
}

export interface WebsiteQuickLinkGroup {
  id: string;
  name: string;
  area: string;
  audience: string;
  sequence: number;
  is_active: boolean;
  link_count: number;
  links: WebsiteQuickLink[];
}

export interface WebsiteQuickLink {
  id: string;
  group: string;
  group_name: string;
  group_area: string;
  label: string;
  url: string;
  icon_key: string;
  module_dependency: string;
  sequence: number;
  starts_at: string | null;
  ends_at: string | null;
  is_active: boolean;
}

export async function fetchWebsiteLinkBuilderCatalog(): Promise<WebsiteLinkBuilderCatalog> {
  return authenticatedFetch<WebsiteLinkBuilderCatalog>("/api/v1/website/link-builder-catalog/");
}

export async function updateWebsiteNavigationItem(itemId: string, payload: Partial<WebsiteNavigationItem>): Promise<WebsiteNavigationItem> {
  return authenticatedFetch<WebsiteNavigationItem>(`/api/v1/website/navigation/${itemId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteWebsiteNavigationItem(itemId: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/website/navigation/${itemId}/`, { method: "DELETE" });
}

export async function fetchWebsiteFooterColumns(): Promise<WebsiteFooterColumn[]> {
  const payload = await authenticatedFetch<WebsiteFooterColumn[] | PaginatedResponse<WebsiteFooterColumn>>("/api/v1/website/footer-columns/");
  return listResults(payload);
}

export async function createWebsiteFooterColumn(payload: Partial<WebsiteFooterColumn>): Promise<WebsiteFooterColumn> {
  return authenticatedFetch<WebsiteFooterColumn>("/api/v1/website/footer-columns/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteFooterColumn(columnId: string, payload: Partial<WebsiteFooterColumn>): Promise<WebsiteFooterColumn> {
  return authenticatedFetch<WebsiteFooterColumn>(`/api/v1/website/footer-columns/${columnId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteWebsiteFooterColumn(columnId: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/website/footer-columns/${columnId}/`, { method: "DELETE" });
}

export async function fetchWebsiteFooterLinks(column?: string): Promise<WebsiteFooterLink[]> {
  const query = column ? `?column=${encodeURIComponent(column)}` : "";
  const payload = await authenticatedFetch<WebsiteFooterLink[] | PaginatedResponse<WebsiteFooterLink>>(`/api/v1/website/footer-links/${query}`);
  return listResults(payload);
}

export async function createWebsiteFooterLink(payload: Partial<WebsiteFooterLink>): Promise<WebsiteFooterLink> {
  return authenticatedFetch<WebsiteFooterLink>("/api/v1/website/footer-links/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteFooterLink(linkId: string, payload: Partial<WebsiteFooterLink>): Promise<WebsiteFooterLink> {
  return authenticatedFetch<WebsiteFooterLink>(`/api/v1/website/footer-links/${linkId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteWebsiteFooterLink(linkId: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/website/footer-links/${linkId}/`, { method: "DELETE" });
}

export async function fetchWebsiteQuickLinkGroups(): Promise<WebsiteQuickLinkGroup[]> {
  const payload = await authenticatedFetch<WebsiteQuickLinkGroup[] | PaginatedResponse<WebsiteQuickLinkGroup>>("/api/v1/website/quick-link-groups/");
  return listResults(payload);
}

export async function createWebsiteQuickLinkGroup(payload: Partial<WebsiteQuickLinkGroup>): Promise<WebsiteQuickLinkGroup> {
  return authenticatedFetch<WebsiteQuickLinkGroup>("/api/v1/website/quick-link-groups/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteQuickLinkGroup(groupId: string, payload: Partial<WebsiteQuickLinkGroup>): Promise<WebsiteQuickLinkGroup> {
  return authenticatedFetch<WebsiteQuickLinkGroup>(`/api/v1/website/quick-link-groups/${groupId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteWebsiteQuickLinkGroup(groupId: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/website/quick-link-groups/${groupId}/`, { method: "DELETE" });
}

export async function fetchWebsiteQuickLinks(filters?: { group?: string; area?: string }): Promise<WebsiteQuickLink[]> {
  const params = new URLSearchParams();
  if (filters?.group) params.set("group", filters.group);
  if (filters?.area) params.set("area", filters.area);
  const query = params.toString() ? `?${params.toString()}` : "";
  const payload = await authenticatedFetch<WebsiteQuickLink[] | PaginatedResponse<WebsiteQuickLink>>(`/api/v1/website/quick-links/${query}`);
  return listResults(payload);
}

export async function createWebsiteQuickLink(payload: Partial<WebsiteQuickLink>): Promise<WebsiteQuickLink> {
  return authenticatedFetch<WebsiteQuickLink>("/api/v1/website/quick-links/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteQuickLink(linkId: string, payload: Partial<WebsiteQuickLink>): Promise<WebsiteQuickLink> {
  return authenticatedFetch<WebsiteQuickLink>(`/api/v1/website/quick-links/${linkId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteWebsiteQuickLink(linkId: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/website/quick-links/${linkId}/`, { method: "DELETE" });
}

export interface WebsiteBrandingMediaAsset {
  id: string;
  original_filename: string;
  mime_type: string;
  visibility: string;
  url: string;
}

export interface WebsiteBrandingChoice {
  key: string;
  name: string;
  description?: string;
  primary_color?: string;
  secondary_color?: string;
  accent_color?: string;
  recommended_for?: string[];
}

export interface WebsiteBrandingCatalog {
  color_palettes: WebsiteBrandingChoice[];
  font_options: WebsiteBrandingChoice[];
  header_variants: WebsiteBrandingChoice[];
  footer_variants: WebsiteBrandingChoice[];
  homepage_layouts: WebsiteBrandingChoice[];
  design_token_options: Record<string, Array<{ key: string; name: string }>>;
  help: Record<string, string>;
}

export interface WebsiteBrandingState {
  tenant: {
    id: string;
    slug: string;
    name: string;
    short_name: string;
    institution_type: string;
    status: string;
    primary_email: string;
    primary_phone: string;
    address: string;
    city: string;
    state: string;
    country: string;
  };
  website: {
    site_title: string;
    tagline: string;
    homepage_meta_title: string;
    homepage_meta_description: string;
    header_variant: string;
    footer_variant: string;
    enable_accessibility_toolbar: boolean;
    enable_dark_mode_toggle: boolean;
    enable_search: boolean;
    enable_language_switch: boolean;
  };
  theme: {
    logo_file: string | null;
    favicon_file: string | null;
    logo: WebsiteBrandingMediaAsset | null;
    favicon: WebsiteBrandingMediaAsset | null;
    primary_color: string;
    secondary_color: string;
    accent_color: string;
    font_family: string;
    homepage_layout_key: string;
    design_tokens: Record<string, unknown>;
    custom_css: Record<string, unknown>;
  };
}

export interface WebsiteBrandingReadinessCriterion {
  key: string;
  title: string;
  category: string;
  severity: string;
  passed: boolean;
  detail: string;
}

export interface WebsiteBrandingReadiness {
  tenant: string;
  status: string;
  score: number;
  summary: { total: number; passed: number; critical_failed: number; warning_failed: number };
  criteria: WebsiteBrandingReadinessCriterion[];
  contrast: { primary_on_white: number; secondary_on_white: number; accent_on_dark: number };
}

export interface WebsiteBrandingDesignerPayload {
  name?: string;
  short_name?: string;
  primary_email?: string;
  primary_phone?: string;
  address?: string;
  city?: string;
  state?: string;
  country?: string;
  site_title?: string;
  tagline?: string;
  homepage_meta_title?: string;
  homepage_meta_description?: string;
  header_variant?: string;
  footer_variant?: string;
  enable_accessibility_toolbar?: boolean;
  enable_dark_mode_toggle?: boolean;
  enable_search?: boolean;
  enable_language_switch?: boolean;
  logo_file?: string | null;
  favicon_file?: string | null;
  primary_color?: string;
  secondary_color?: string;
  accent_color?: string;
  font_family?: string;
  homepage_layout_key?: string;
  design_tokens?: Record<string, unknown>;
}

export interface WebsiteBrandingDesignerResponse {
  tenant: string;
  catalog: WebsiteBrandingCatalog;
  branding: WebsiteBrandingState;
  readiness: WebsiteBrandingReadiness;
  media_assets: WebsiteBrandingMediaAsset[];
  public_preview_url: string;
  homepage_preview: WebsiteHomepageVisualPreview;
  preview_note: string;
}

export async function fetchWebsiteBrandingDesigner(): Promise<WebsiteBrandingDesignerResponse> {
  return authenticatedFetch<WebsiteBrandingDesignerResponse>("/api/v1/website/branding-designer/");
}

export async function previewWebsiteBrandingDesigner(payload: WebsiteBrandingDesignerPayload): Promise<WebsiteBrandingDesignerResponse> {
  return authenticatedFetch<WebsiteBrandingDesignerResponse>("/api/v1/website/branding-designer/preview/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateWebsiteBrandingDesigner(payload: WebsiteBrandingDesignerPayload): Promise<WebsiteBrandingDesignerResponse> {
  return authenticatedFetch<WebsiteBrandingDesignerResponse>("/api/v1/website/branding-designer/", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchWebsiteBrandingReadiness(): Promise<WebsiteBrandingReadiness> {
  return authenticatedFetch<WebsiteBrandingReadiness>("/api/v1/website/branding-readiness/");
}

export interface WebsiteLaunchCheckItem {
  key: string;
  title: string;
  category: string;
  severity: string;
  status: string;
  passed: boolean;
  detail: string;
  action_url: string;
  examples?: string[];
}

export interface WebsiteLaunchStage {
  key: string;
  title: string;
  description: string;
  status: string;
  score: number;
  summary: { total: number; completed: number; critical_open: number };
  items: WebsiteLaunchCheckItem[];
}

export interface WebsiteLaunchCenter {
  tenant: { id: string; slug: string; name: string; short_name: string; status: string };
  status: string;
  score: number;
  summary: { total: number; completed: number; critical_open: number; warnings_open: number; stages: number };
  public_status: {
    public_site_enabled: boolean;
    maintenance_mode: boolean;
    maintenance_message: string;
    robots_policy: string;
    tenant_status: string;
    public_url: string;
    local_public_url: string;
    canonical_base_url: string;
    route_strategy: string;
    robots_txt_url: string;
    sitemap_xml_url: string;
    primary_domain: string;
    custom_domain_count: number;
    verified_custom_domain_count: number;
  };
  stages: WebsiteLaunchStage[];
  next_actions: WebsiteLaunchCheckItem[];
  source_reports: Record<string, unknown>;
  counts: Record<string, number>;
  launch_actions: {
    can_open_public_site: boolean;
    open_blocked_reason: string;
    available: Array<{ key: string; label: string; requires_no_critical_blockers: boolean }>;
  };
  checked_at: string;
  last_action?: { action: string; actor: string; forced: boolean; at: string };
}


export interface WebsitePublicOperationsReport {
  tenant: string;
  status: string;
  score: number;
  summary: {
    total: number;
    completed: number;
    critical_open: number;
    warnings_open: number;
    broken_link_critical_count: number;
    broken_link_warning_count: number;
    unpublished_count: number;
    review_pending_count: number;
    alt_issue_count: number;
    disclosure_issue_count: number;
  };
  checks: WebsiteLaunchCheckItem[];
  sections: Record<string, unknown>;
  next_actions: WebsiteLaunchCheckItem[];
  checked_at: string;
}

export interface WebsiteLaunchActionPayload {
  action: "open_public_site" | "put_under_maintenance" | "enable_indexing" | "disable_indexing" | "mark_tenant_active";
  force?: boolean;
  maintenance_message?: string;
}

export async function fetchWebsiteLaunchCenter(): Promise<WebsiteLaunchCenter> {
  return authenticatedFetch<WebsiteLaunchCenter>("/api/v1/website/launch-center/");
}

export async function fetchWebsitePublicOperations(): Promise<WebsitePublicOperationsReport> {
  return authenticatedFetch<WebsitePublicOperationsReport>("/api/v1/website/public-operations/");
}

export async function runWebsiteLaunchAction(payload: WebsiteLaunchActionPayload): Promise<WebsiteLaunchCenter> {
  return authenticatedFetch<WebsiteLaunchCenter>("/api/v1/website/launch-center/action/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
