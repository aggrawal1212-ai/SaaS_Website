import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse, type QueryParams } from "./api-client";

export interface AuditActor {
  id: string;
  email: string;
  full_name: string;
}

export interface AuditTenantSummary {
  id: string;
  slug: string;
  name: string;
}

export interface AuditLogItem {
  id: string;
  tenant_summary: AuditTenantSummary | null;
  actor: AuditActor | null;
  actor_display: string;
  action: string;
  action_label: string;
  category: string;
  category_label: string;
  risk_level: "critical" | "high" | "medium" | "low" | string;
  object_type: string;
  object_id: string | null;
  object_label: string;
  summary: string;
  before_data: Record<string, unknown> | null;
  after_data: Record<string, unknown> | null;
  changed_fields: string[];
  ip_address: string;
  user_agent: string;
  created_at: string;
}

export interface AuditCounterRow {
  label: string;
  count: number;
}

export interface AuditSummary {
  total_logs: number;
  last_7_days: number;
  last_30_days: number;
  website_builder_count: number;
  critical_last_30_days: number;
  action_counts: AuditCounterRow[];
  object_type_counts: AuditCounterRow[];
  actor_counts: AuditCounterRow[];
  category_counts: AuditCounterRow[];
  risk_counts: AuditCounterRow[];
  latest_activity: AuditLogItem | null;
  recent_critical_activity: AuditLogItem[];
}

export interface AuditCatalogItem {
  key: string;
  label: string;
  description: string;
  prefixes?: string[];
}

export interface AuditTrackedArea {
  key: string;
  label: string;
  actions: string[];
}

export interface AuditCatalog {
  categories: AuditCatalogItem[];
  risk_levels: AuditCatalogItem[];
  tracked_website_areas: AuditTrackedArea[];
  recommended_filters: Array<{ label: string; category?: string; risk?: string }>;
}


export interface AuditRetentionPolicy {
  scope: string;
  tenant: AuditTenantSummary | null;
  policy: {
    append_only: boolean;
    retention_days: number;
    export_retention_days: number;
    automatic_deletion_enabled: boolean;
    cold_storage_required_before_delete: boolean;
  };
  counts: {
    total_logs: number;
    older_than_retention: number;
    older_than_export_retention: number;
    critical_logs: number;
  };
  recommendations: string[];
  generated_at: string;
}

export interface AuditFilters {
  q?: string;
  action?: string;
  object_type?: string;
  actor?: string;
  category?: string;
  risk?: string;
  start?: string;
  end?: string;
  page?: number;
}

function toQuery(filters: AuditFilters = {}): QueryParams {
  return {
    q: filters.q,
    action: filters.action,
    object_type: filters.object_type,
    actor: filters.actor,
    category: filters.category,
    risk: filters.risk,
    start: filters.start,
    end: filters.end,
    page: filters.page,
  };
}

export async function fetchAuditCatalog(): Promise<AuditCatalog> {
  return authenticatedFetch<AuditCatalog>("/api/v1/audit-logs/catalog/");
}

export async function fetchAuditLogs(filters: AuditFilters = {}): Promise<PaginatedResponse<AuditLogItem>> {
  return authenticatedFetch<PaginatedResponse<AuditLogItem>>("/api/v1/audit-logs/", {
    query: toQuery(filters),
  });
}

export async function fetchAuditSummary(filters: AuditFilters = {}): Promise<AuditSummary> {
  return authenticatedFetch<AuditSummary>("/api/v1/audit-logs/summary/", {
    query: toQuery(filters),
  });
}

export async function fetchAllAuditLogs(filters: AuditFilters = {}): Promise<AuditLogItem[]> {
  const payload = await fetchAuditLogs(filters);
  return listResults(payload);
}

export async function fetchAuditRetentionPolicy(): Promise<AuditRetentionPolicy> {
  return authenticatedFetch<AuditRetentionPolicy>("/api/v1/audit-logs/retention/");
}
