import { authenticatedFetch } from "./auth";

export interface SecurityTenantIdentity { id: string; slug: string; name: string }
export interface SecurityConfigCheck { key: string; label: string; passing: boolean; severity: string; detail: string }
export interface SecurityConfigurationReport {
  ready: boolean;
  score: number;
  checks: SecurityConfigCheck[];
  blockers: SecurityConfigCheck[];
  warnings: SecurityConfigCheck[];
  headers: Record<string, unknown>;
  generated_at: string;
}
export interface SecurityControlItem {
  id: string;
  scope: string;
  tenant_id: string | null;
  control_key: string;
  category: string;
  title: string;
  description: string;
  asvs_reference: string;
  severity: string;
  status: string;
  evidence: Record<string, unknown>;
  owner: string;
  remediation_notes: string;
  due_at: string | null;
  last_reviewed_at: string | null;
  updated_at: string;
}
export interface PrivacyPurposeItem {
  id: string;
  key: string;
  name: string;
  purpose: string;
  data_categories: string[];
  data_subjects: string[];
  legal_basis: string;
  retention_days: number;
  systems: string[];
  third_parties: string[];
  cross_border_transfer: boolean;
  public_notice_required: boolean;
  status: string;
  owner: string;
  updated_at: string;
}
export interface DataSubjectRequestItem {
  id: string;
  request_type: string;
  status: string;
  requester_email_hash: string;
  requester_email_normalized: string;
  summary: string;
  due_at: string | null;
  completed_at: string | null;
  created_at: string;
}
export interface SecurityIncidentItem {
  id: string;
  tenant_id: string | null;
  incident_type: string;
  severity: string;
  status: string;
  title: string;
  summary: string;
  breach_notification_required: boolean;
  detected_at: string | null;
  resolved_at: string | null;
  created_at: string;
}
export interface TenantSecurityOverview {
  tenant: SecurityTenantIdentity;
  status: string;
  configuration: SecurityConfigurationReport;
  controls: { summary: Record<string, number>; total: number; blocking: number; warnings: number; items: SecurityControlItem[] };
  privacy: {
    tenant: SecurityTenantIdentity;
    purpose_summary: Record<string, number>;
    purposes: PrivacyPurposeItem[];
    data_subject_requests: { summary: Record<string, number>; open: number; overdue: number; recent: DataSubjectRequestItem[] };
    policy: Record<string, unknown>;
  };
  incidents: { summary: Record<string, number>; open_high_or_critical: number; items: SecurityIncidentItem[] };
  blockers: string[];
  warnings: string[];
  generated_at: string;
}
export interface PlatformSecurityOverview {
  configuration: SecurityConfigurationReport;
  platform_controls: { summary: Record<string, number>; items: SecurityControlItem[] };
  tenants: Array<{ tenant: SecurityTenantIdentity; status: string; blockers: string[]; warnings: string[]; open_privacy_requests: number; open_incidents: number }>;
  summary: Record<string, number>;
  generated_at: string;
}

export async function fetchTenantSecurityOverview(): Promise<TenantSecurityOverview> {
  return authenticatedFetch<TenantSecurityOverview>("/api/v1/security/summary/");
}
export async function seedTenantSecurityDefaults(): Promise<{ seeded_controls: number; seeded_privacy_purposes: number; summary: TenantSecurityOverview }> {
  return authenticatedFetch<{ seeded_controls: number; seeded_privacy_purposes: number; summary: TenantSecurityOverview }>("/api/v1/security/summary/", { method: "POST" });
}
export async function updateSecurityControl(controlId: string, payload: { status?: string; remediation_notes?: string; owner?: string }): Promise<SecurityControlItem> {
  return authenticatedFetch<SecurityControlItem>(`/api/v1/security/controls/${controlId}/`, { method: "PATCH", body: JSON.stringify(payload) });
}
export async function createDataSubjectRequest(payload: { request_type: string; requester_email: string; summary?: string }): Promise<DataSubjectRequestItem> {
  return authenticatedFetch<DataSubjectRequestItem>("/api/v1/privacy/requests/", { method: "POST", body: JSON.stringify(payload) });
}
export async function updateDataSubjectRequest(requestId: string, payload: { status: string; response_notes?: string }): Promise<DataSubjectRequestItem> {
  return authenticatedFetch<DataSubjectRequestItem>(`/api/v1/privacy/requests/${requestId}/`, { method: "PATCH", body: JSON.stringify(payload) });
}
export async function createSecurityIncident(payload: { title: string; severity?: string; incident_type?: string; summary?: string; breach_notification_required?: boolean }): Promise<SecurityIncidentItem> {
  return authenticatedFetch<SecurityIncidentItem>("/api/v1/security/incidents/", { method: "POST", body: JSON.stringify(payload) });
}
export async function updateSecurityIncident(incidentId: string, payload: { status?: string; containment_notes?: string }): Promise<SecurityIncidentItem> {
  return authenticatedFetch<SecurityIncidentItem>(`/api/v1/security/incidents/${incidentId}/`, { method: "PATCH", body: JSON.stringify(payload) });
}
export async function fetchPlatformSecurityOverview(limit = 100): Promise<PlatformSecurityOverview> {
  return authenticatedFetch<PlatformSecurityOverview>("/api/v1/platform/security/overview/", { query: { limit } });
}
export async function seedPlatformSecurityControls(): Promise<{ seeded_controls: number; summary: PlatformSecurityOverview }> {
  return authenticatedFetch<{ seeded_controls: number; summary: PlatformSecurityOverview }>("/api/v1/platform/security/overview/", { method: "POST" });
}
export async function fetchPlatformTenantSecurity(tenantSlug: string): Promise<TenantSecurityOverview> {
  return authenticatedFetch<TenantSecurityOverview>(`/api/v1/platform/security/tenants/${tenantSlug}/`);
}
export async function seedPlatformTenantSecurity(tenantSlug: string): Promise<{ seeded_controls: number; seeded_privacy_purposes: number; summary: TenantSecurityOverview }> {
  return authenticatedFetch<{ seeded_controls: number; seeded_privacy_purposes: number; summary: TenantSecurityOverview }>(`/api/v1/platform/security/tenants/${tenantSlug}/`, { method: "POST" });
}

export interface CspReportItem {
  id: string;
  status: string;
  effective_directive: string;
  violated_directive: string;
  blocked_uri: string;
  document_uri: string;
  source_file: string;
  line_number: number | null;
  sample: string;
  created_at: string;
}
export interface CspReportSummary {
  window_days: number;
  summary: Record<string, number>;
  total: number;
  new: number;
  top_directives: Array<{ effective_directive: string; count: number }>;
  top_blocked_uris: Array<{ blocked_uri: string; count: number }>;
  recent: CspReportItem[];
  policy: Record<string, unknown>;
  generated_at: string;
}
export interface DependencyScanRunItem {
  id: string;
  scan_type: string;
  status: string;
  tool: string;
  command: string[];
  manifest_paths: string[];
  findings: Record<string, unknown>;
  exit_code: number | null;
  completed_at: string | null;
  created_at: string;
}
export interface DependencyScanSummary {
  manifest_status: { manifests: Array<{ key: string; path: string; type: string; exists: boolean }>; missing: Array<Record<string, unknown>>; tools: Record<string, boolean> };
  summary: Record<string, number>;
  latest: DependencyScanRunItem | null;
  recent: DependencyScanRunItem[];
  policy: Record<string, unknown>;
  generated_at: string;
}

export interface ProductionEnvironmentItem {
  key: string;
  category: string;
  label: string;
  severity: string;
  description: string;
  passing: boolean;
  evidence: unknown;
  release_impact: string;
}
export interface ProductionEnvironmentChecklist {
  status: string;
  strict: boolean;
  environment: string;
  release_id: string;
  summary: { total: number; passed: number; blockers: number; warnings: number };
  items: ProductionEnvironmentItem[];
  blockers: ProductionEnvironmentItem[];
  warnings: ProductionEnvironmentItem[];
  generated_at: string;
}
export interface ProductionHardeningCloseoutReport {
  part: string;
  status: string;
  source: { ready: boolean; missing: string[] };
  environment: ProductionEnvironmentChecklist;
  security: SecurityCloseoutReport;
  launch?: { status?: string; blockers?: unknown[]; warnings?: unknown[] } | null;
  observability?: Record<string, unknown> | null;
  billing?: Record<string, unknown> | null;
  blockers: string[];
  warnings: string[];
  generated_at: string;
}

export interface SecurityCloseoutReport {
  status: string;
  configuration: SecurityConfigurationReport;
  csp_reports: CspReportSummary;
  dependency_scans: DependencyScanSummary;
  tenant_security?: TenantSecurityOverview | null;
  blockers: string[];
  warnings: string[];
  generated_at: string;
}
export async function fetchTenantCspReports(days = 14): Promise<CspReportSummary> {
  return authenticatedFetch<CspReportSummary>("/api/v1/security/csp-reports/", { query: { days } });
}
export async function updateTenantCspReport(reportId: string, payload: { status: string; reviewed?: boolean }): Promise<CspReportItem> {
  return authenticatedFetch<CspReportItem>(`/api/v1/security/csp-reports/${reportId}/`, { method: "PATCH", body: JSON.stringify(payload) });
}
export async function fetchPlatformDependencyScans(limit = 50): Promise<DependencyScanSummary> {
  return authenticatedFetch<DependencyScanSummary>("/api/v1/platform/security/dependency-scans/", { query: { limit } });
}
export async function createPlatformDependencyScan(payload: { scan_type?: string; execute?: boolean }): Promise<DependencyScanRunItem> {
  return authenticatedFetch<DependencyScanRunItem>("/api/v1/platform/security/dependency-scans/", { method: "POST", body: JSON.stringify(payload) });
}
export async function fetchPlatformSecurityCloseout(tenantSlug?: string): Promise<SecurityCloseoutReport> {
  const options = tenantSlug ? { query: { tenant: tenantSlug } } : {};
  return authenticatedFetch<SecurityCloseoutReport>("/api/v1/platform/security/closeout/", options);
}

export async function fetchPlatformProductionEnvironment(strict?: boolean): Promise<ProductionEnvironmentChecklist> {
  const query = strict === undefined ? undefined : { strict: strict ? "1" : "0" };
  return authenticatedFetch<ProductionEnvironmentChecklist>("/api/v1/platform/security/production-environment/", query ? { query } : {});
}
export async function fetchPlatformProductionCloseout(options: { tenantSlug?: string; strict?: boolean; includeLaunch?: boolean } = {}): Promise<ProductionHardeningCloseoutReport> {
  const query: Record<string, string> = {};
  if (options.tenantSlug) query.tenant = options.tenantSlug;
  if (options.strict !== undefined) query.strict = options.strict ? "1" : "0";
  if (options.includeLaunch !== undefined) query.include_launch = options.includeLaunch ? "1" : "0";
  return authenticatedFetch<ProductionHardeningCloseoutReport>("/api/v1/platform/security/production-closeout/", { query });
}
