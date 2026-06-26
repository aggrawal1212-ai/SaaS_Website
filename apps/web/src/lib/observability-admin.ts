import { authenticatedFetch } from "./auth";

export type ObservabilityStatus = "ready" | "warning" | "blocked";

export interface ObservabilityIssue {
  severity: "critical" | "warning" | string;
  code: string;
  message: string;
  check?: string;
}

export interface ApiLatencyCheck {
  key: "api_latency";
  label: string;
  status: ObservabilityStatus;
  window_hours: number;
  total_requests: number;
  error_count: number;
  error_rate_percent: number;
  average_ms: number;
  p95_ms: number;
  slow_request_threshold_ms: number;
  by_status: Array<{ status_code: number; count: number }>;
  slowest_requests: Array<{ path: string; method: string; status_code: number; duration_ms: number; created_at: string }>;
  issues: ObservabilityIssue[];
}

export interface ErrorTrackingCheck {
  key: "errors";
  label: string;
  status: ObservabilityStatus;
  window_days: number;
  total_events: number;
  open_events: number;
  open_critical: number;
  open_error: number;
  by_exception_class: Array<{ exception_class: string; count: number }>;
  recent_events: ObservabilityErrorEvent[];
  issues: ObservabilityIssue[];
}

export interface BackgroundJobCheck {
  key: "background_jobs";
  label: string;
  status: ObservabilityStatus;
  window_hours: number;
  observed_job_metrics: number;
  by_status: Array<{ status: string; count: number }>;
  media_jobs: Record<string, number>;
  recent_failures: Array<{ id: string; task_name: string; task_id: string; error_class: string; error_message: string; created_at: string }>;
  issues: ObservabilityIssue[];
}

export interface StorageUsageCheck {
  key: "storage";
  label: string;
  status: ObservabilityStatus;
  total_bytes: number;
  public_bytes: number;
  private_bytes: number;
  file_count: number;
  quota_bytes: number;
  usage_percent: number;
  warning_threshold_percent: number;
  issues: ObservabilityIssue[];
}

export interface AlertCheck {
  key: "alerts";
  label: string;
  status: ObservabilityStatus;
  open_total: number;
  open_critical: number;
  open_high: number;
  open_warning: number;
  recent_alerts: ObservabilityAlert[];
  issues: ObservabilityIssue[];
}

export interface AuditActivityCheck {
  key: "audit";
  label: string;
  status: ObservabilityStatus;
  window_days: number;
  total_logs: number;
  critical_activity: number;
  issues: ObservabilityIssue[];
}


export interface PublicAnalyticsSummary {
  total_events: number;
  page_views: number;
  document_downloads: number;
  searches: number;
  no_result_searches: number;
  unique_visitor_hashes: number;
}

export interface PublicAnalyticsCheck {
  key: "public_analytics";
  label: string;
  status: ObservabilityStatus;
  window_days: number;
  summary: PublicAnalyticsSummary;
  most_visited_pages: Array<{ path: string; title: string; source_type: string; source_slug: string; count: number }>;
  top_downloads: Array<{ source_id: string | null; title: string; source_type: string; count: number }>;
  search_terms: Array<{ query: string; source_type: string; count: number }>;
  content_insights: {
    low_content_pages: Array<{ id: string; slug: string; title: string; content_length: number; threshold: number; views: number }>;
    zero_view_pages: Array<{ id: string; slug: string; title: string }>;
    stale_public_documents: Array<{ id: string; title: string; lifecycle_status: string; review_due_at: string | null; expires_at: string | null }>;
    unpublished_notices: number;
  };
  issues: ObservabilityIssue[];
}

export interface PublicAnalyticsOverview {
  tenant: { slug: string; name: string };
  period: { days: number; since: string };
  summary: PublicAnalyticsSummary;
  by_day: Array<{ date: string; page_views: number; document_downloads: number; searches: number }>;
  most_visited_pages: PublicAnalyticsCheck["most_visited_pages"];
  top_downloads: PublicAnalyticsCheck["top_downloads"];
  search_terms: PublicAnalyticsCheck["search_terms"];
  no_result_searches: Array<{ query: string; source_type: string; count: number }>;
  content_insights: PublicAnalyticsCheck["content_insights"];
  generated_at: string;
}

export interface PublicAnalyticsEvent {
  id: string;
  event_type: string;
  path: string;
  host: string;
  canonical_url: string;
  source_type: string;
  source_id: string | null;
  source_slug: string;
  title: string;
  search_query: string;
  search_source_type: string;
  result_count: number;
  metadata: Record<string, unknown>;
  occurred_at: string;
}

export interface TenantHealthReport {
  tenant: { id: string; slug: string; name: string; status: string };
  status: ObservabilityStatus;
  score: number;
  checks: {
    api_latency: ApiLatencyCheck;
    errors: ErrorTrackingCheck;
    background_jobs: BackgroundJobCheck;
    storage: StorageUsageCheck;
    public_analytics: PublicAnalyticsCheck;
    alerts: AlertCheck;
    audit: AuditActivityCheck;
  };
  blockers: ObservabilityIssue[];
  warnings: ObservabilityIssue[];
  generated_at: string;
}

export interface ObservabilityErrorEvent {
  id: string;
  source: string;
  severity: string;
  status: string;
  request_id: string;
  method: string;
  path: string;
  status_code: number;
  exception_class: string;
  message: string;
  fingerprint: string;
  occurrence_count: number;
  first_seen_at?: string | null;
  last_seen_at: string;
  resolved_at?: string | null;
  resolved_by_email?: string;
  context?: Record<string, unknown>;
}

export interface ObservabilityAlert {
  id: string;
  alert_type: string;
  severity: string;
  status: string;
  source?: string;
  object_key?: string;
  title: string;
  message?: string;
  context?: Record<string, unknown>;
  triggered_at: string;
  acknowledged_at?: string | null;
  acknowledged_by_email?: string;
  resolved_at?: string | null;
  resolved_by_email?: string;
}

export interface ObservabilityList<T> {
  count?: number;
  results: T[];
}

export async function fetchTenantHealthReport(): Promise<TenantHealthReport> {
  return authenticatedFetch<TenantHealthReport>("/api/v1/observability/tenant-health/");
}

export async function fetchObservabilityErrors(limit = 10): Promise<ObservabilityList<ObservabilityErrorEvent>> {
  return authenticatedFetch<ObservabilityList<ObservabilityErrorEvent>>("/api/v1/observability/errors/", {
    query: { limit, status: "open" },
  });
}

export async function fetchObservabilityAlerts(limit = 10): Promise<ObservabilityList<ObservabilityAlert>> {
  return authenticatedFetch<ObservabilityList<ObservabilityAlert>>("/api/v1/observability/alerts/", {
    query: { limit, status: "open" },
  });
}

export function formatBytes(value: number): string {
  if (!Number.isFinite(value) || value <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let size = value;
  let unitIndex = 0;
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024;
    unitIndex += 1;
  }
  return `${size.toFixed(size >= 10 || unitIndex === 0 ? 0 : 1)} ${units[unitIndex]}`;
}

export async function fetchPublicAnalyticsOverview(days = 30): Promise<PublicAnalyticsOverview> {
  return authenticatedFetch<PublicAnalyticsOverview>("/api/v1/observability/public-analytics/", {
    query: { days },
  });
}

export async function fetchPublicAnalyticsEvents(limit = 25): Promise<ObservabilityList<PublicAnalyticsEvent>> {
  return authenticatedFetch<ObservabilityList<PublicAnalyticsEvent>>("/api/v1/observability/public-analytics/events/", {
    query: { limit },
  });
}


export async function updateObservabilityErrorStatus(
  eventId: string,
  payload: { status: "open" | "resolved" | "ignored"; note?: string },
): Promise<ObservabilityErrorEvent> {
  return authenticatedFetch<ObservabilityErrorEvent>(`/api/v1/observability/errors/${eventId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function updateObservabilityAlertStatus(
  alertId: string,
  payload: { status: "open" | "acknowledged" | "resolved"; note?: string },
): Promise<ObservabilityAlert> {
  return authenticatedFetch<ObservabilityAlert>(`/api/v1/observability/alerts/${alertId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export interface AlertEvaluationPayload {
  tenant: { id: string; slug: string; name: string };
  summary: { created: number; updated: number; unchanged: number; auto_resolved: number };
  active_alerts: ObservabilityAlert[];
  auto_resolved_alerts: ObservabilityAlert[];
  generated_at: string;
}

export async function evaluateObservabilityAlerts(): Promise<AlertEvaluationPayload> {
  return authenticatedFetch<AlertEvaluationPayload>("/api/v1/observability/alerts/evaluate/", {
    method: "POST",
    body: JSON.stringify({}),
  });
}
