import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse, type QueryParams } from "./api-client";

export type DocumentVisibility = "public" | "tenant_private" | "restricted";
export type DocumentLifecycleStatus = "active" | "review_due" | "expired" | "archived" | "replaced";

export interface FileAssetGovernance {
  checksum_algorithm: string | null;
  is_publicly_accessible: boolean;
  public_url_status: string;
  is_image: boolean;
  alt_text_required: boolean;
  has_required_alt_text: boolean;
  security_scan?: { status?: string; engine?: string | null; message?: string };
  upload_policy?: Record<string, unknown>;
  image?: ImageAssetMetadata;
  responsive?: ResponsiveImageMetadata;
  image_dimensions_status?: string | null;
  derivative_status?: DocumentDerivativeStatus;
  lifecycle_status?: DocumentLifecycleStatus | string;
  review_status?: DocumentLifecycleStatus | string;
  review_due_at?: string | null;
  expires_at?: string | null;
  document_owner?: { id: string; email?: string | null; name?: string | null } | null;
  version_number?: number;
  public_download_count?: number | null;
  last_public_downloaded_at?: string | null;
  archived_at?: string | null;
  archive_retention_until?: string | null;
  physical_deleted_at?: string | null;
  archive_purge_status?: string | null;
}


export interface ImageAssetMetadata {
  status?: string;
  mime_type?: string;
  width?: number | null;
  height?: number | null;
  orientation?: string | null;
  aspect_ratio?: string | null;
  megapixels?: number;
  warnings?: string[];
  recommended?: Record<string, number>;
  policy?: Record<string, unknown>;
}

export interface ResponsiveImageVariant {
  kind: string;
  width: number | string;
  height?: number | null;
  format: string;
  status: string;
  storage_path?: string;
  url?: string | null;
}

export interface ResponsiveImageMetadata {
  status?: string;
  source_mime_type?: string;
  derivative_worker?: string;
  source_storage_path?: string;
  last_generated_at?: string;
  generated_count?: number;
  failed_count?: number;
  variants?: ResponsiveImageVariant[];
}

export interface DocumentDerivativeStatus {
  variant_count: number;
  status: string;
  status_counts: Record<string, number>;
  generated_count: number;
  queued_count: number;
  planned_count: number;
  failed_count: number;
  missing_generated_count: number;
  total_size_bytes: number;
  last_generated_at?: string | null;
}

export interface FileAssetVersion {
  id: string;
  version_number: number;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  storage_backend: string;
  storage_path: string;
  checksum: string;
  metadata: Record<string, unknown>;
  change_reason: string;
  preserved_public_url: boolean;
  replaced_by_email: string | null;
  replaced_by_name: string | null;
  created_at: string;
}

export interface DocumentLifecycleEvent {
  id: string;
  event_type: string;
  actor_email: string | null;
  actor_name: string | null;
  before_data: Record<string, unknown>;
  after_data: Record<string, unknown>;
  note: string;
  created_at: string;
}

export interface AdminFileAsset {
  id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  visibility: DocumentVisibility | string;
  lifecycle_status: DocumentLifecycleStatus | string;
  public_download_count: number;
  last_public_downloaded_at: string | null;
  document_owner: string | null;
  document_owner_email: string | null;
  document_owner_name: string | null;
  review_due_at: string | null;
  expires_at: string | null;
  archived_at?: string | null;
  archive_retention_until?: string | null;
  physical_deleted_at?: string | null;
  version_number: number;
  is_current_version: boolean;
  replaced_by: string | null;
  storage_backend: string;
  storage_path: string;
  url: string | null;
  local_admin_url: string | null;
  checksum: string;
  metadata: Record<string, unknown>;
  governance?: FileAssetGovernance;
  version_history?: FileAssetVersion[];
  lifecycle_events?: DocumentLifecycleEvent[];
  media?: MediaAssetExtra;
  category?: string | null;
  category_key?: string | null;
  category_name?: string | null;
  uploaded_by_email: string | null;
  uploaded_by_name: string | null;
  disclosure_attachment_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentUpdatePayload {
  visibility?: DocumentVisibility;
  category?: string | null;
  metadata?: Record<string, unknown>;
  document_owner?: string | null;
  review_due_at?: string | null;
  expires_at?: string | null;
  lifecycle_status?: DocumentLifecycleStatus | string;
}

export interface DocumentUploadOptions {
  visibility?: DocumentVisibility;
  category?: string | null;
  metadata?: Record<string, unknown>;
}

export async function fetchDocuments(query?: QueryParams): Promise<AdminFileAsset[]> {
  const payload = await authenticatedFetch<AdminFileAsset[] | PaginatedResponse<AdminFileAsset>>("/api/v1/documents/", {
    query,
  });
  return listResults(payload);
}

export function uploadAdminDocument(file: File, options: DocumentUploadOptions = {}): Promise<AdminFileAsset> {
  const formData = new FormData();
  formData.append("file", file);
  if (options.visibility) formData.append("visibility", options.visibility);
  if (options.category) formData.append("category", options.category);
  if (options.metadata) formData.append("metadata", JSON.stringify(options.metadata));
  return authenticatedFetch<AdminFileAsset>("/api/v1/documents/", {
    method: "POST",
    body: formData,
  });
}

export function updateDocument(assetId: string, payload: DocumentUpdatePayload): Promise<AdminFileAsset> {
  return authenticatedFetch<AdminFileAsset>(`/api/v1/documents/${assetId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export interface DocumentReplaceOptions {
  metadata?: Record<string, unknown>;
  preserve_public_url?: boolean;
  change_reason?: string;
}

export function replaceDocumentFile(assetId: string, file: File, options: DocumentReplaceOptions = {}): Promise<AdminFileAsset> {
  const formData = new FormData();
  formData.append("file", file);
  if (options.metadata) formData.append("metadata", JSON.stringify(options.metadata));
  if (options.preserve_public_url !== undefined) formData.append("preserve_public_url", String(options.preserve_public_url));
  if (options.change_reason) formData.append("change_reason", options.change_reason);
  return authenticatedFetch<AdminFileAsset>(`/api/v1/documents/${assetId}/replace/`, {
    method: "POST",
    body: formData,
  });
}

export interface DocumentDownloadUrlPayload {
  id: string;
  visibility: string;
  lifecycle_status: string;
  url: string | null;
  signed: boolean;
  storage_backend: string;
  expires_at?: string | null;
  expires_in_seconds?: number | null;
  disposition?: string;
  provider_status?: string;
  cache_control?: string;
  cdn_enabled?: boolean;
  direct_url?: string | null;
  object_path?: string;
}

export function getDocumentDownloadUrl(assetId: string): Promise<DocumentDownloadUrlPayload> {
  return authenticatedFetch<DocumentDownloadUrlPayload>(`/api/v1/documents/${assetId}/download/`);
}

export function deleteDocument(assetId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/documents/${assetId}/`, { method: "DELETE" });
}

export interface DocumentUsageItem {
  type: string;
  label: string;
  object_id?: string;
  blocking_delete?: boolean;
  blocking_archive?: boolean;
}

export interface DocumentUsagePayload {
  asset_id: string;
  original_filename: string;
  usage_count: number;
  usage: DocumentUsageItem[];
  can_delete: boolean;
  can_archive: boolean;
  warnings: string[];
}

export function fetchDocumentUsage(assetId: string): Promise<DocumentUsagePayload> {
  return authenticatedFetch<DocumentUsagePayload>(`/api/v1/documents/${assetId}/usage/`);
}

export function archiveDocument(assetId: string, force = false): Promise<AdminFileAsset> {
  return authenticatedFetch<AdminFileAsset>(`/api/v1/documents/${assetId}/archive/`, {
    method: "POST",
    body: JSON.stringify({ force }),
  });
}

export interface DocumentDerivativeQueuePayload {
  asset: AdminFileAsset;
  result: { queued: boolean; variant_count: number; total_variants?: number; status?: string; reason?: string; policy?: Record<string, unknown> };
}

export interface DocumentDerivativeGeneratePayload {
  asset: AdminFileAsset;
  result: { generated: boolean; generated_count: number; failed_count?: number; total_variants?: number; status?: string; reason?: string; errors?: string[]; policy?: Record<string, unknown> };
}

export function queueDocumentDerivatives(assetId: string, force = false): Promise<DocumentDerivativeQueuePayload> {
  return authenticatedFetch<DocumentDerivativeQueuePayload>(`/api/v1/documents/${assetId}/derivatives/queue/`, {
    method: "POST",
    body: JSON.stringify({ force }),
  });
}

export function generateDocumentDerivatives(assetId: string, force = false): Promise<DocumentDerivativeGeneratePayload> {
  return authenticatedFetch<DocumentDerivativeGeneratePayload>(`/api/v1/documents/${assetId}/derivatives/generate/`, {
    method: "POST",
    body: JSON.stringify({ force }),
  });
}

export interface MediaJobPayload {
  id: string;
  tenant: string | null;
  tenant_slug: string | null;
  asset: string | null;
  asset_filename: string | null;
  job_type: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled" | string;
  priority: number;
  attempts: number;
  max_attempts: number;
  scheduled_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_by_email: string | null;
  last_error: string;
  payload: Record<string, unknown>;
  result: Record<string, unknown>;
  can_retry: boolean;
  created_at: string;
  updated_at: string;
}

export interface MediaJobSummary {
  tenant: string | null;
  generated_at: string;
  total: number;
  status_counts: Record<string, number>;
  job_type_counts: Record<string, number>;
  retryable_failed: number;
  policy?: Record<string, unknown>;
}

export interface MediaJobListPayload {
  summary: MediaJobSummary;
  results: MediaJobPayload[];
}

export interface DerivativeJobCreatePayload {
  job: MediaJobPayload;
}

export function enqueueDocumentDerivativeJob(assetId: string, force = false): Promise<DerivativeJobCreatePayload> {
  return authenticatedFetch<DerivativeJobCreatePayload>(`/api/v1/documents/${assetId}/derivatives/jobs/`, {
    method: "POST",
    body: JSON.stringify({ force, queue_first: true }),
  });
}

export function fetchMediaJobs(query?: QueryParams): Promise<MediaJobListPayload> {
  return authenticatedFetch<MediaJobListPayload>("/api/v1/documents/jobs/", { query });
}

export function retryMediaJob(jobId: string): Promise<MediaJobPayload> {
  return authenticatedFetch<MediaJobPayload>(`/api/v1/documents/jobs/${jobId}/retry/`, { method: "POST", body: JSON.stringify({}) });
}

export function runMediaJobNow(jobId: string): Promise<MediaJobPayload> {
  return authenticatedFetch<MediaJobPayload>(`/api/v1/documents/jobs/${jobId}/run/`, { method: "POST", body: JSON.stringify({}) });
}

export interface DocumentMaintenancePayload {
  tenant: string | null;
  generated_at: string;
  assets: {
    total: number;
    images: number;
    public: number;
    private: number;
    restricted: number;
    archived: number;
    review_due: number;
    expired: number;
    archived_physical_pending_delete?: number;
    archived_physical_deleted?: number;
    total_size_bytes: number;
    public_downloads: number;
  };
  derivatives: {
    variant_count: number;
    generated_count: number;
    queued_count: number;
    planned_count: number;
    failed_count: number;
    missing_generated_count: number;
    total_size_bytes: number;
    assets_needing_generation: number;
  };
  storage: Record<string, unknown>;
  storage_provider?: MediaStorageHealthPayload | Record<string, unknown>;
  jobs?: MediaJobSummary;
}

export function fetchDocumentMaintenance(): Promise<DocumentMaintenancePayload> {
  return authenticatedFetch<DocumentMaintenancePayload>("/api/v1/documents/maintenance/");
}

export function formatBytes(size: number): string {
  if (!Number.isFinite(size) || size <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(size) / Math.log(1024)), units.length - 1);
  const value = size / 1024 ** index;
  return `${value.toFixed(value >= 10 || index === 0 ? 0 : 1)} ${units[index]}`;
}

export interface DocumentCategoryOption {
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


export interface DocumentOwnerOption {
  id: string;
  membership_id: string;
  email: string;
  name: string;
  designation: string;
  roles: string[];
}

export interface DocumentManagerOptions {
  tenant: string;
  categories: DocumentCategoryOption[];
  owner_options: DocumentOwnerOption[];
  lifecycle_status_options: Array<{ key: string; label: string }>;
  access_policy?: {
    can_publish: boolean;
    can_archive: boolean;
    can_view_restricted: boolean;
    restricted_owner_override: string;
  };
  direct_upload_events?: Record<string, unknown>;
  provider_checklist_summary?: Record<string, unknown>;
}

export function fetchDocumentManagerOptions(): Promise<DocumentManagerOptions> {
  return authenticatedFetch<DocumentManagerOptions>("/api/v1/documents/options/");
}

export interface MediaAssetPurpose {
  key: string;
  label: string;
  group: string;
  description: string;
  category_key: string;
  recommended_visibility: DocumentVisibility;
  accept: string[];
  example_metadata: Record<string, unknown>;
}

export interface MediaRecommendedCategory {
  key: string;
  name: string;
  description: string;
  audience: string;
  public_by_default: boolean;
  sequence: number;
  exists: boolean;
  id: string | null;
  asset_count: number;
}

export interface MediaManagerCatalog {
  asset_purposes: MediaAssetPurpose[];
  recommended_categories: MediaRecommendedCategory[];
  visibility_options: Array<{ key: DocumentVisibility; label: string; description: string }>;
  filters: { groups: string[]; image_purposes: string[]; document_purposes: string[] };
  upload_policy?: {
    max_upload_bytes: number;
    max_image_upload_bytes: number;
    dangerous_extensions: string[];
    generic_allowed_mime_types: string[];
    scanner_mode: string;
    public_image_alt_text_required: boolean;
    image_dimension_policy?: Record<string, unknown>;
  };
  storage_policy?: {
    supported_backends: string[];
    default_backend: string;
    signed_url_ttl_seconds: number;
    local_signed_urls: boolean;
    cloud_signed_urls_ready: boolean;
    cdn_base_url_configured?: boolean;
    cache_control?: Record<string, unknown>;
    provider_settings?: Record<string, boolean>;
  };
  derivative_worker_policy?: Record<string, unknown>;
  media_job_policy?: Record<string, unknown>;
}

export interface MediaAssetSummary {
  total_assets: number;
  public_assets: number;
  private_assets: number;
  restricted_assets: number;
  image_assets: number;
  document_assets: number;
  total_size_bytes: number;
  by_purpose: Record<string, number>;
  by_group: Record<string, number>;
  by_visibility: Record<string, number>;
  theme_assets: Array<{ key: string; label: string; present: boolean; asset_id: string | null }>;
  missing_recommended: Array<{ key: string; label: string; present: boolean; asset_id: string | null }>;
}

export interface MediaAssetExtra {
  asset_type: string;
  asset_type_label: string;
  asset_group: string;
  is_image: boolean;
  title?: string;
  alt_text?: string;
  caption?: string;
  tags?: string[];
  image?: ImageAssetMetadata;
  responsive?: ResponsiveImageMetadata;
  usage?: Array<{ type: string; label: string }>;
}

export interface MediaManagerAsset extends AdminFileAsset {
  category: string | null;
  category_key: string | null;
  category_name: string | null;
  media: MediaAssetExtra;
}

export interface MediaManagerResponse {
  tenant: string;
  catalog: MediaManagerCatalog;
  categories: DocumentCategoryOption[];
  summary: MediaAssetSummary;
  assets: MediaManagerAsset[];
}

export interface MediaUploadOptions {
  asset_type?: string;
  visibility?: DocumentVisibility;
  category?: string;
  title?: string;
  alt_text?: string;
  caption?: string;
  tags?: string;
  usage_context?: string;
  metadata?: Record<string, unknown>;
}

export async function fetchMediaManager(query?: QueryParams): Promise<MediaManagerResponse> {
  return authenticatedFetch<MediaManagerResponse>("/api/v1/media-manager/", { query });
}

export function uploadMediaAsset(file: File, options: MediaUploadOptions = {}): Promise<MediaManagerAsset> {
  const formData = new FormData();
  formData.append("file", file);
  for (const [key, value] of Object.entries(options)) {
    if (value === undefined || value === null || value === "") continue;
    if (key === "metadata") {
      formData.append(key, JSON.stringify(value));
    } else {
      formData.append(key, String(value));
    }
  }
  return authenticatedFetch<MediaManagerAsset>("/api/v1/media-manager/", {
    method: "POST",
    body: formData,
  });
}

export async function seedMediaManagerCategories(keys?: string[]): Promise<{ tenant: string; result: { created: number; updated: number }; categories: DocumentCategoryOption[]; catalog: MediaManagerCatalog }> {
  return authenticatedFetch<{ tenant: string; result: { created: number; updated: number }; categories: DocumentCategoryOption[]; catalog: MediaManagerCatalog }>("/api/v1/media-manager/seed-categories/", {
    method: "POST",
    body: JSON.stringify(keys ? { keys } : {}),
  });
}

export interface DirectUploadPolicyPayload {
  enabled?: boolean;
  configured_provider?: string;
  supported_providers?: string[];
  local_supported?: boolean;
  max_size_bytes?: number;
  ttl_seconds?: number;
  require_object_exists?: boolean;
  require_clean_scan?: boolean;
  scan_callback_configured?: boolean;
  status?: string;
}

export interface MediaStorageHealthPayload {
  generated_at: string;
  configured_backend: string;
  status: string;
  blockers: string[];
  warnings: Array<{ provider: string; status: string; blockers: string[] }>;
  write_storage?: Record<string, unknown>;
  delivery?: Record<string, unknown>;
  providers?: Record<string, Record<string, unknown>>;
  direct_uploads?: DirectUploadPolicyPayload;
  cdn_invalidation?: Record<string, unknown>;
  storage_lifecycle?: Record<string, unknown>;
  billing_hooks?: Record<string, unknown>;
  tenant?: string | null;
}

export function fetchMediaStorageHealth(): Promise<MediaStorageHealthPayload> {
  return authenticatedFetch<MediaStorageHealthPayload>("/api/v1/documents/storage/health/");
}

export interface DirectUploadSessionPayload {
  id: string;
  provider: string;
  status: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  visibility: DocumentVisibility | string;
  category: string | null;
  category_key: string | null;
  category_name: string | null;
  storage_path: string;
  upload_url: string;
  upload_fields: Record<string, unknown>;
  metadata: Record<string, unknown>;
  policy: Record<string, unknown>;
  expires_at: string;
  completed_at: string | null;
  object_verified_at?: string | null;
  object_size_bytes?: number | null;
  object_checksum?: string;
  scan_status?: string;
  scan_engine?: string;
  scan_reference?: string;
  scan_completed_at?: string | null;
  provider_event_reference?: string;
  provider_event_payload?: Record<string, unknown>;
  provider_event_completed_at?: string | null;
  error_message: string;
  asset: string | null;
  asset_filename: string | null;
  requested_by_email: string | null;
  created_at: string;
  updated_at: string;
}

export interface DirectUploadListPayload {
  storage_health: MediaStorageHealthPayload;
  provider_events?: Record<string, unknown>;
  results: DirectUploadSessionPayload[];
}

export interface DirectUploadPreparePayload {
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  visibility?: DocumentVisibility;
  category?: string | null;
  metadata?: Record<string, unknown>;
}

export function fetchDirectUploadSessions(query?: QueryParams): Promise<DirectUploadListPayload> {
  return authenticatedFetch<DirectUploadListPayload>("/api/v1/documents/direct-uploads/", { query });
}

export function prepareDirectUploadSession(payload: DirectUploadPreparePayload): Promise<DirectUploadSessionPayload> {
  return authenticatedFetch<DirectUploadSessionPayload>("/api/v1/documents/direct-uploads/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function completeDirectUploadSession(sessionId: string): Promise<{ session: DirectUploadSessionPayload; asset: AdminFileAsset }> {
  return authenticatedFetch<{ session: DirectUploadSessionPayload; asset: AdminFileAsset }>(`/api/v1/documents/direct-uploads/${sessionId}/complete/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export interface DocumentLifecycleEventListPayload {
  tenant: string;
  event_type_options: Array<{ key: string; label: string }>;
  results: DocumentLifecycleEvent[];
}

export function fetchDocumentLifecycleEvents(query?: QueryParams): Promise<DocumentLifecycleEventListPayload> {
  return authenticatedFetch<DocumentLifecycleEventListPayload>("/api/v1/documents/lifecycle-events/", { query });
}

export function documentLifecycleEventsCsvUrl(query?: QueryParams): string {
  const params = new URLSearchParams();
  params.set("format", "csv");
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    params.set(key, String(value));
  }
  return `/api/v1/documents/lifecycle-events/?${params.toString()}`;
}

export interface MediaQuotaPayload {
  tenant: string;
  policy: Record<string, unknown>;
  usage: {
    file_count: number;
    total_size_bytes: number;
    public_size_bytes: number;
    private_size_bytes: number;
    by_category: Array<{ category_id: string | null; category_key: string | null; category_name: string; file_count: number; size_bytes: number }>;
  };
  thresholds: { blocked: boolean; warning: boolean; checks: Array<{ key: string; used: number; limit: number; percent: number | null; state: string }> };
  status: string;
}

export interface MediaAnalyticsPayload {
  tenant: string;
  generated_at: string;
  period: { days: number; since: string };
  library: { asset_count: number; public_count: number; restricted_count: number; archived_count: number; total_size_bytes: number; lifetime_public_downloads: number };
  downloads: {
    period_total: number;
    by_day: Array<{ date: string; count: number }>;
    by_category: Array<{ key: string; count: number }>;
    by_file_type: Array<{ key: string; count: number }>;
    top_assets: Array<{ asset_id: string; filename: string; count: number }>;
  };
  quota: MediaQuotaPayload;
}

export interface CDNInvalidationPayload {
  id: string;
  asset: string | null;
  asset_filename: string | null;
  requested_by_email: string | null;
  provider: string;
  status: string;
  paths: string[];
  reason: string;
  result: Record<string, unknown>;
  execution_mode?: string;
  provider_reference?: string;
  sent_at: string | null;
  completed_at?: string | null;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface CDNInvalidationListPayload {
  policy: Record<string, unknown>;
  results: CDNInvalidationPayload[];
}

export interface RestrictedAccessGrantPayload {
  id: string;
  asset: string;
  asset_filename: string | null;
  requested_by_email: string | null;
  requested_by_name: string | null;
  reviewed_by_email: string | null;
  reviewed_by_name: string | null;
  status: string;
  reason: string;
  review_note: string;
  notification_status?: string;
  notification_sent_at?: string | null;
  notification_error?: string;
  expires_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RestrictedAccessListPayload {
  summary: Record<string, number>;
  results: RestrictedAccessGrantPayload[];
}

export interface BulkDocumentActionPayload {
  result: Record<string, unknown>;
  documents: AdminFileAsset[];
}

export function fetchMediaAnalytics(days = 30): Promise<MediaAnalyticsPayload> {
  return authenticatedFetch<MediaAnalyticsPayload>("/api/v1/documents/analytics/", { query: { days } });
}

export function fetchMediaQuota(): Promise<{ quota: MediaQuotaPayload; policy_row: Record<string, unknown> | null }> {
  return authenticatedFetch<{ quota: MediaQuotaPayload; policy_row: Record<string, unknown> | null }>("/api/v1/documents/quota/");
}

export function bulkDocumentAction(payload: { action: string; asset_ids: string[]; force?: boolean; category?: string | null; document_owner?: string | null; visibility?: DocumentVisibility; lifecycle_status?: string }): Promise<BulkDocumentActionPayload> {
  return authenticatedFetch<BulkDocumentActionPayload>("/api/v1/documents/bulk-actions/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function verifyDirectUploadSession(sessionId: string): Promise<{ verification: Record<string, unknown>; session: DirectUploadSessionPayload }> {
  return authenticatedFetch<{ verification: Record<string, unknown>; session: DirectUploadSessionPayload }>(`/api/v1/documents/direct-uploads/${sessionId}/verify/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function recordDirectUploadScan(sessionId: string, payload: { scan_status: string; engine?: string; reference?: string; metadata?: Record<string, unknown> }): Promise<DirectUploadSessionPayload> {
  return authenticatedFetch<DirectUploadSessionPayload>(`/api/v1/documents/direct-uploads/${sessionId}/scan-callback/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchCDNInvalidations(query?: QueryParams): Promise<CDNInvalidationListPayload> {
  return authenticatedFetch<CDNInvalidationListPayload>("/api/v1/documents/cdn-invalidations/", { query });
}

export function queueCDNInvalidation(assetId: string, reason = "Manual CDN invalidation"): Promise<CDNInvalidationPayload> {
  return authenticatedFetch<CDNInvalidationPayload>("/api/v1/documents/cdn-invalidations/", {
    method: "POST",
    body: JSON.stringify({ asset_id: assetId, reason }),
  });
}

export function processCDNInvalidations(limit = 25): Promise<Record<string, unknown>> {
  return authenticatedFetch<Record<string, unknown>>("/api/v1/documents/cdn-invalidations/process/", {
    method: "POST",
    body: JSON.stringify({ limit }),
  });
}

export function fetchRestrictedAccessRequests(query?: QueryParams): Promise<RestrictedAccessListPayload> {
  return authenticatedFetch<RestrictedAccessListPayload>("/api/v1/documents/restricted-access/", { query });
}

export function requestRestrictedDocumentAccess(assetId: string, reason: string): Promise<RestrictedAccessGrantPayload> {
  return authenticatedFetch<RestrictedAccessGrantPayload>(`/api/v1/documents/${assetId}/restricted-access/`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export function reviewRestrictedDocumentAccess(grantId: string, decision: "approve" | "deny" | "revoke", review_note = ""): Promise<RestrictedAccessGrantPayload> {
  return authenticatedFetch<RestrictedAccessGrantPayload>(`/api/v1/documents/restricted-access/${grantId}/review/`, {
    method: "POST",
    body: JSON.stringify({ decision, review_note }),
  });
}

export interface StorageLifecyclePolicyPayload {
  generated_at: string;
  backend: string;
  dry_run: boolean;
  prefix: string;
  archive_retention_days: number;
  direct_upload_abort_days: number;
  status: string;
  supported_backends: string[];
  s3_lifecycle_configuration?: Record<string, unknown>;
  gcs_lifecycle_rules?: Array<Record<string, unknown>>;
  note?: string;
}

export function fetchStorageLifecyclePolicy(): Promise<StorageLifecyclePolicyPayload> {
  return authenticatedFetch<StorageLifecyclePolicyPayload>("/api/v1/documents/storage/lifecycle-policy/");
}

export function applyStorageLifecyclePolicy(force = false): Promise<Record<string, unknown>> {
  return authenticatedFetch<Record<string, unknown>>("/api/v1/documents/storage/lifecycle-policy/", {
    method: "POST",
    body: JSON.stringify({ force }),
  });
}

export interface MediaBillingEventPayload {
  id: string;
  tenant: string;
  tenant_slug: string | null;
  asset: string | null;
  asset_filename: string | null;
  event_type: string;
  status: string;
  quantity: number;
  unit: string;
  idempotency_key: string;
  external_reference: string;
  metadata: Record<string, unknown>;
  emitted_at: string | null;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface MediaBillingEventListPayload {
  policy: Record<string, unknown>;
  results: MediaBillingEventPayload[];
}

export function fetchMediaBillingEvents(query?: QueryParams): Promise<MediaBillingEventListPayload> {
  return authenticatedFetch<MediaBillingEventListPayload>("/api/v1/documents/billing-events/", { query });
}

export function runMediaBillingAction(action: "snapshot" | "emit", limit = 100): Promise<Record<string, unknown>> {
  return authenticatedFetch<Record<string, unknown>>("/api/v1/documents/billing-events/", {
    method: "POST",
    body: JSON.stringify({ action, limit }),
  });
}


export interface DocumentReviewReminderPayload {
  scanned_assets: number;
  recipient_count: number;
  created_count: number;
  existing_count: number;
  email_sent_count?: number;
  email_skipped_count?: number;
  email_error_count?: number;
  email_enabled?: boolean;
  dry_run: boolean;
  rows: Array<Record<string, unknown>>;
}

export interface MediaProviderChecklistPayload {
  backend: string;
  summary: { ready_items: number; total_items: number; blocker_count: number; warning_count: number; production_ready: boolean };
  groups: Array<{ key: string; label: string; items: Array<Record<string, unknown>> }>;
  next_steps: string[];
}

export interface DocumentMetadataImportPayload {
  checked: number;
  updated: number;
  skipped: number;
  conflict_count: number;
  conflicts: Array<Record<string, unknown>>;
  errors: Array<Record<string, unknown>>;
  dry_run: boolean;
  force: boolean;
}

export function fetchDocumentReviewReminderPreview(windowDays = 14): Promise<DocumentReviewReminderPayload> {
  return authenticatedFetch<DocumentReviewReminderPayload>("/api/v1/documents/review-reminders/", { query: { window_days: windowDays } });
}

export function runDocumentReviewReminders(windowDays = 14, dryRun = false): Promise<DocumentReviewReminderPayload> {
  return authenticatedFetch<DocumentReviewReminderPayload>("/api/v1/documents/review-reminders/", {
    method: "POST",
    body: JSON.stringify({ window_days: windowDays, dry_run: dryRun }),
  });
}

export function fetchMediaProviderChecklist(): Promise<MediaProviderChecklistPayload> {
  return authenticatedFetch<MediaProviderChecklistPayload>("/api/v1/documents/provider-checklist/");
}

export function documentMetadataCsvUrl(query?: QueryParams): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    params.set(key, String(value));
  }
  const suffix = params.toString();
  return `/api/v1/documents/metadata-csv/${suffix ? `?${suffix}` : ""}`;
}

export function documentMetadataTemplateCsvUrl(): string {
  return "/api/v1/documents/metadata-csv/?template=1";
}

export function importDocumentMetadataCsv(file: File, dryRun = false, force = false): Promise<DocumentMetadataImportPayload> {
  const form = new FormData();
  form.append("file", file);
  form.append("dry_run", dryRun ? "1" : "0");
  form.append("force", force ? "1" : "0");
  return authenticatedFetch<DocumentMetadataImportPayload>("/api/v1/documents/metadata-csv/", {
    method: "POST",
    body: form,
  });
}

export function mediaAnalyticsCsvUrl(days = 30): string {
  return `/api/v1/documents/analytics/?format=csv&days=${encodeURIComponent(String(days))}`;
}

export interface MediaAuditReportPayload {
  tenant: string;
  generated_at: string;
  period: Record<string, unknown>;
  summary: Record<string, number | string | boolean>;
  assets_by_visibility: Record<string, number>;
  assets_by_lifecycle: Record<string, number>;
  events_by_type: Record<string, number>;
  media_jobs_by_status: Record<string, number>;
  direct_uploads_by_status: Record<string, number>;
  cdn_invalidations_by_status: Record<string, number>;
  billing_events_by_status: Record<string, number>;
  restricted_access_by_status: Record<string, number>;
  provider_events_by_status?: Record<string, number>;
  audit_deliveries_by_status?: Record<string, number>;
  top_downloads: Array<Record<string, unknown>>;
  risky_assets: Array<Record<string, unknown>>;
  provider_checklist_summary: Record<string, unknown>;
  provider_next_steps: string[];
}

export function fetchMediaAuditReport(days = 30): Promise<MediaAuditReportPayload> {
  return authenticatedFetch<MediaAuditReportPayload>("/api/v1/documents/audit-report/", { query: { days } });
}

export function mediaAuditReportCsvUrl(days = 30): string {
  return `/api/v1/documents/audit-report/?format=csv&days=${encodeURIComponent(String(days))}`;
}

export function mediaBillingEventsCsvUrl(query?: QueryParams): string {
  const params = new URLSearchParams();
  params.set("format", "csv");
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    params.set(key, String(value));
  }
  return `/api/v1/documents/billing-events/?${params.toString()}`;
}


export interface DirectUploadProviderEventLogPayload {
  id: string;
  tenant: string | null;
  tenant_slug: string | null;
  session: string | null;
  session_filename: string | null;
  asset: string | null;
  asset_filename: string | null;
  provider: string;
  shape: string;
  event_reference: string;
  storage_path: string;
  status: string;
  signature_status: string;
  signature_detail: string;
  payload: Record<string, unknown>;
  result: Record<string, unknown>;
  error_message: string;
  replay_count: number;
  last_replayed_at: string | null;
  last_replayed_by: string | null;
  last_replayed_by_email: string | null;
  created_at: string;
  updated_at: string;
}

export interface DirectUploadProviderEventLogListPayload {
  policy: Record<string, unknown>;
  signature_policy: Record<string, unknown>;
  summary: Record<string, number>;
  results: DirectUploadProviderEventLogPayload[];
}

export function fetchDirectUploadProviderEventLogs(query?: QueryParams): Promise<DirectUploadProviderEventLogListPayload> {
  return authenticatedFetch<DirectUploadProviderEventLogListPayload>("/api/v1/documents/direct-uploads/provider-event-logs/", { query });
}

export function replayDirectUploadProviderEvent(eventLogId: string): Promise<{ result: Record<string, unknown>; event: DirectUploadProviderEventLogPayload }> {
  return authenticatedFetch<{ result: Record<string, unknown>; event: DirectUploadProviderEventLogPayload }>("/api/v1/documents/direct-uploads/provider-event-logs/", {
    method: "POST",
    body: JSON.stringify({ event_log_id: eventLogId }),
  });
}

export interface MediaAuditReportDeliveryPayload {
  id: string;
  tenant: string;
  tenant_slug: string | null;
  requested_by: string | null;
  requested_by_email: string | null;
  period_days: number;
  recipient_email: string;
  status: string;
  dry_run: boolean;
  report_summary: Record<string, unknown>;
  delivery_metadata: Record<string, unknown>;
  sent_at: string | null;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface MediaAuditReportDeliveryListPayload {
  policy: Record<string, unknown>;
  summary: Record<string, number>;
  results: MediaAuditReportDeliveryPayload[];
}

export function fetchMediaAuditReportDeliveries(query?: QueryParams): Promise<MediaAuditReportDeliveryListPayload> {
  return authenticatedFetch<MediaAuditReportDeliveryListPayload>("/api/v1/documents/audit-report/deliveries/", { query });
}

export function runMediaAuditReportDelivery(payload: { days?: number; period_days?: number; recipient_email?: string; dry_run?: boolean }): Promise<MediaAuditReportDeliveryPayload> {
  return authenticatedFetch<MediaAuditReportDeliveryPayload>("/api/v1/documents/audit-report/deliveries/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface MediaGovernanceSLAPayload {
  tenant: string;
  generated_at: string;
  period: { days: number; since: string };
  status: string;
  summary: Record<string, number>;
  blockers: Array<{ key: string; count: number; label: string }>;
  warnings: Array<{ key: string; count: number; label: string }>;
  events_by_type: Record<string, number>;
  risky_assets: Array<Record<string, unknown>>;
  recent_failed_events: Array<Record<string, unknown>>;
}

export function fetchMediaGovernanceSLA(days = 30): Promise<MediaGovernanceSLAPayload> {
  return authenticatedFetch<MediaGovernanceSLAPayload>("/api/v1/documents/governance-sla/", { query: { days } });
}

export function mediaGovernanceSlaCsvUrl(days = 30): string {
  return `/api/v1/documents/governance-sla/?format=csv&days=${encodeURIComponent(String(days))}`;
}

export interface P7MediaCloseoutPayload {
  phase: string;
  part: string;
  generated_at: string;
  tenant: string | null;
  period: { days: number };
  status: "ready" | "warning" | "blocked" | string;
  summary: {
    blocker_count: number;
    warning_count: number;
    source_ready?: boolean;
    acceptance_ready?: boolean;
    provider_production_ready?: boolean;
    tenant_data_ready?: boolean | null;
  };
  blockers: Array<{ key?: string; label?: string; count?: number }>;
  warnings: Array<{ key?: string; label?: string; count?: number }>;
  source_readiness?: Record<string, unknown>;
  acceptance_criteria?: { summary?: Record<string, unknown>; items?: Array<Record<string, unknown>> };
  provider_checklist?: MediaProviderChecklistPayload;
  tenant_health?: { summary?: Record<string, unknown>; counts?: Record<string, number>; blockers?: Array<Record<string, unknown>>; warnings?: Array<Record<string, unknown>> } | null;
  recommended_commands?: string[];
}

export function fetchP7MediaCloseout(days = 30): Promise<P7MediaCloseoutPayload> {
  return authenticatedFetch<P7MediaCloseoutPayload>("/api/v1/documents/p7-closeout/", { query: { days } });
}

export function p7MediaCloseoutCsvUrl(days = 30): string {
  return `/api/v1/documents/p7-closeout/?format=csv&days=${encodeURIComponent(String(days))}`;
}
