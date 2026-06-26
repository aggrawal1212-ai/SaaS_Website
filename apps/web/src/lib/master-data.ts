import { authenticatedFetch, getAccessToken } from "./auth";

export type MasterDataDataType = "text" | "long_text" | "email" | "phone" | "number" | "date" | "url";
export type MasterDataTargetEntity = "department" | "person" | "both" | "metadata";

export interface MasterDataColumn {
  id: string;
  column_key: string;
  label: string;
  canonical_field: string;
  target_entity: MasterDataTargetEntity;
  data_type: MasterDataDataType;
  is_required: boolean;
  is_system: boolean;
  is_active: boolean;
  sequence: number;
  help_text: string;
  sample_value: string;
  aliases: string[];
  created_at?: string;
  updated_at?: string;
}

export interface MasterDataColumnSuggestion {
  label: string;
  canonical_field: string;
  target_entity: MasterDataTargetEntity;
  data_type: MasterDataDataType;
  sample_value: string;
  help_text: string;
}

export interface MasterDataSchema {
  columns: MasterDataColumn[];
  active_column_labels: string[];
  required_columns: string[];
  recommended_columns: string[];
  sample_rows: Array<Record<string, string>>;
  optional_column_suggestions: MasterDataColumnSuggestion[];
  preview_rules: string[];
}

export interface MasterDataTemplate {
  columns: string[];
  required_columns: string[];
  recommended_columns: string[];
  sample_rows: Array<Record<string, string>>;
  preview_rules: string[];
}

export interface MasterDataIssue {
  sheet?: string;
  row?: string;
  reason: string;
  column?: string;
}

export interface MasterDataPreviewRow {
  row: string;
  department: string;
  department_action: string;
  employee: string;
  person_action: string;
  extra_columns: string;
}

export interface MasterDataReconciliation {
  created_records?: number;
  updated_records?: number;
  updates_are_not_rollback_reversible?: boolean;
  rollback_supported_created_records?: number;
  [key: string]: unknown;
}

export interface MasterDataBatchSummary {
  has_validation_errors: boolean;
  validation_error_count: number;
  warning_count: number;
  skipped_row_count: number;
  issue_count: number;
  created_records: number;
  updated_records: number;
  rollback_supported_created_records: number;
  updates_are_not_rollback_reversible: boolean;
  rollback_status: string;
  rollback_deleted_count: number;
  rollback_skipped_count: number;
  rollback_blocked_count: number;
  mutation_count: number;
  sheet_counters: Record<string, number>;
  model_action_counters: Record<string, number>;
}

export interface MasterDataIssueGroup {
  sheet: string;
  count: number;
  issues: MasterDataIssue[];
}

export interface MasterDataRollbackResult {
  status: string;
  import_batch_id: string;
  reason?: string;
  deleted_count: number;
  skipped_count: number;
  blocked_count: number;
  policy?: string;
  deleted?: Array<Record<string, string>>;
  skipped?: Array<Record<string, string>>;
  blocked?: Array<Record<string, string>>;
  rolled_back_at?: string;
}

export interface MasterDataImportReport {
  mutation_log?: Array<Record<string, unknown>>;
  reconciliation?: MasterDataReconciliation;
  sheet_counters?: Record<string, number>;
  model_action_counters?: Record<string, number>;
  rollback?: MasterDataRollbackResult;
  [key: string]: unknown;
}

export interface MasterDataImportResult {
  rows_seen: number;
  rows_imported: number;
  rows_ready: number;
  departments_created: number;
  departments_updated: number;
  people_created: number;
  people_updated: number;
  pages_created: number;
  pages_updated: number;
  programmes_created?: number;
  programmes_updated?: number;
  fee_structures_created?: number;
  fee_structures_updated?: number;
  committees_created?: number;
  committees_updated?: number;
  committee_members_created?: number;
  committee_members_updated?: number;
  facilities_created?: number;
  facilities_updated?: number;
  document_categories_created?: number;
  document_categories_updated?: number;
  documents_created?: number;
  documents_updated?: number;
  disclosure_items_created?: number;
  disclosure_items_updated?: number;
  disclosure_documents_created?: number;
  disclosure_documents_updated?: number;
  skipped_rows: MasterDataIssue[];
  warnings: MasterDataIssue[];
  validation_errors: MasterDataIssue[];
  columns_seen: string[];
  preview_rows: MasterDataPreviewRow[];
  is_preview: boolean;
  source_format: "csv" | "xlsx" | string;
  import_batch_id?: string;
  mutation_log?: Array<Record<string, unknown>>;
  reconciliation?: MasterDataReconciliation;
  sheet_counters?: Record<string, number>;
  model_action_counters?: Record<string, number>;
}

export interface MasterDataImportBatch extends MasterDataImportResult {
  id: string;
  original_filename: string;
  mode: "preview" | "import" | string;
  status: "completed" | "failed" | string;
  dry_run: boolean;
  generate_pages: boolean;
  publish_pages: boolean;
  update_existing: boolean;
  report: MasterDataImportReport;
  summary?: MasterDataBatchSummary;
  issues_by_sheet?: MasterDataIssueGroup[];
  mutation_log?: Array<Record<string, unknown>>;
  rollback?: MasterDataRollbackResult | null;
  actor_email?: string;
  created_at: string;
  updated_at: string;
}

export interface MasterDataImportBatchFilters {
  page?: number;
  page_size?: number;
  mode?: string;
  source_format?: string;
  status?: string;
  date_from?: string;
  date_to?: string;
  has_errors?: boolean;
}

export interface MasterDataImportBatchPage {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  results: MasterDataImportBatch[];
}

export interface MasterDataErrorReportPayload {
  import_batch_id: string;
  tenant_id: string;
  filename: string;
  mode: string;
  status: string;
  dry_run: boolean;
  source_format: string;
  rows_seen: number;
  rows_ready: number;
  rows_imported: number;
  validation_errors: MasterDataIssue[];
  warnings: MasterDataIssue[];
  skipped_rows: MasterDataIssue[];
  sheet_counters: Record<string, number>;
  model_action_counters: Record<string, number>;
  reconciliation: MasterDataReconciliation;
}

function extraColumnsQuery(extraColumns: string[]): string {
  return extraColumns.map((item) => item.trim()).filter(Boolean).join(",");
}

function apiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
}

function masterDataDownloadUrl(path: string, extraColumns: string[] = []): string {
  const url = new URL(`${apiBaseUrl()}${path}`);
  const extra = extraColumnsQuery(extraColumns);
  if (extra) url.searchParams.set("extra_columns", extra);
  return url.toString();
}

async function downloadAuthenticatedFile(path: string, filename: string, extraColumns: string[] = []): Promise<void> {
  const token = getAccessToken();
  const response = await fetch(masterDataDownloadUrl(path, extraColumns), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`Could not download ${filename}.`);
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function fetchMasterDataSchema(): Promise<MasterDataSchema> {
  return authenticatedFetch<MasterDataSchema>("/api/v1/master-data/schema/");
}

export async function resetMasterDataSchema(): Promise<MasterDataSchema> {
  return authenticatedFetch<MasterDataSchema>("/api/v1/master-data/schema/reset/", { method: "POST" });
}

export async function fetchMasterDataTemplate(extraColumns: string[] = []): Promise<MasterDataTemplate> {
  return authenticatedFetch<MasterDataTemplate>("/api/v1/master-data/template/", {
    query: { extra_columns: extraColumnsQuery(extraColumns) },
  });
}

export function masterDataSampleUrl(extraColumns: string[] = []): string {
  return masterDataDownloadUrl("/api/v1/master-data/sample.csv", extraColumns);
}

export function masterDataSampleXlsxUrl(extraColumns: string[] = []): string {
  return masterDataDownloadUrl("/api/v1/master-data/sample.xlsx", extraColumns);
}

export function masterDataExportXlsxUrl(): string {
  return masterDataDownloadUrl("/api/v1/master-data/export.xlsx");
}

export async function createMasterDataColumn(payload: Partial<MasterDataColumn>): Promise<MasterDataColumn> {
  return authenticatedFetch<MasterDataColumn>("/api/v1/master-data/columns/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateMasterDataColumn(id: string, payload: Partial<MasterDataColumn>): Promise<MasterDataColumn> {
  return authenticatedFetch<MasterDataColumn>(`/api/v1/master-data/columns/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteMasterDataColumn(id: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/master-data/columns/${id}/`, { method: "DELETE" });
}

export async function previewMasterData(file: File, options: { generatePages: boolean; publishPages: boolean }): Promise<MasterDataImportResult> {
  const form = new FormData();
  form.append("file", file);
  form.append("generate_pages", String(options.generatePages));
  form.append("publish_pages", String(options.publishPages));
  return authenticatedFetch<MasterDataImportResult>("/api/v1/master-data/preview/", {
    method: "POST",
    body: form,
  });
}

export async function importMasterData(file: File, options: { generatePages: boolean; publishPages: boolean }): Promise<MasterDataImportResult> {
  const form = new FormData();
  form.append("file", file);
  form.append("generate_pages", String(options.generatePages));
  form.append("publish_pages", String(options.publishPages));
  return authenticatedFetch<MasterDataImportResult>("/api/v1/master-data/import/", {
    method: "POST",
    body: form,
  });
}

export async function fetchMasterDataImportBatchPage(filters: MasterDataImportBatchFilters = {}): Promise<MasterDataImportBatchPage> {
  return authenticatedFetch<MasterDataImportBatchPage>("/api/v1/master-data/batches/", {
    query: {
      paginated: true,
      page: filters.page ?? 1,
      page_size: filters.page_size ?? 20,
      mode: filters.mode,
      source_format: filters.source_format,
      status: filters.status,
      date_from: filters.date_from,
      date_to: filters.date_to,
      has_errors: filters.has_errors,
    },
  });
}

export async function fetchMasterDataImportBatches(): Promise<MasterDataImportBatch[]> {
  return authenticatedFetch<MasterDataImportBatch[]>("/api/v1/master-data/batches/");
}

export async function fetchMasterDataImportBatch(id: string): Promise<MasterDataImportBatch> {
  return authenticatedFetch<MasterDataImportBatch>(`/api/v1/master-data/batches/${id}/`);
}

export async function fetchMasterDataErrorReport(id: string): Promise<MasterDataErrorReportPayload> {
  return authenticatedFetch<MasterDataErrorReportPayload>(`/api/v1/master-data/batches/${id}/error-report.json`);
}

export async function rollbackMasterDataImportBatch(id: string): Promise<MasterDataRollbackResult> {
  return authenticatedFetch<MasterDataRollbackResult>(`/api/v1/master-data/batches/${id}/rollback/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function deleteMasterDataImportBatch(id: string): Promise<{ status: string; import_batch_id: string }> {
  return authenticatedFetch<{ status: string; import_batch_id: string }>(`/api/v1/master-data/batches/${id}/`, {
    method: "DELETE",
  });
}

export async function downloadMasterDataSampleCsv(): Promise<void> {
  await downloadAuthenticatedFile("/api/v1/master-data/sample.csv", "university-master-data-sample.csv");
}

export async function downloadMasterDataSampleXlsx(): Promise<void> {
  await downloadAuthenticatedFile("/api/v1/master-data/sample.xlsx", "university-master-data-sample.xlsx");
}

export async function downloadMasterDataExportXlsx(): Promise<void> {
  await downloadAuthenticatedFile("/api/v1/master-data/export.xlsx", "university-master-data-export.xlsx");
}

export async function downloadMasterDataBatchErrorReport(id: string): Promise<void> {
  await downloadAuthenticatedFile(`/api/v1/master-data/batches/${id}/error-report.json`, `master-data-import-${id}-error-report.json`);
}
