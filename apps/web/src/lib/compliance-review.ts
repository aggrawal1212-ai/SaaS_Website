import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface MembershipDisplay {
  id: string;
  user_id: string;
  label: string;
  email: string;
  designation: string;
  membership_type: string;
  status: string;
}

export interface ComplianceReviewItem {
  id: string;
  code: string;
  title: string;
  section: string;
  section_name: string;
  status: string;
  applicability_status: string;
  allow_not_applicable: boolean;
  expected_content_type: string;
  is_mandatory: boolean;
  last_reviewed_at: string | null;
  next_review_due_at: string | null;
  is_review_overdue: boolean;
  is_review_due_soon: boolean;
  published_at: string | null;
  assigned_owner?: MembershipDisplay | null;
  assigned_reviewer?: MembershipDisplay | null;
  owner_due_at?: string | null;
  review_due_at?: string | null;
  priority?: string;
  assignment_notes?: string;
  assignment_updated_at?: string | null;
}

export interface ComplianceReviewSection {
  code: string;
  name: string;
  sequence: number;
  total: number;
  compliant: number;
  attention_required: number;
  mandatory_total: number;
  mandatory_compliant: number;
  status_counts: Record<string, number>;
  last_published_at: string | null;
  compliance_percentage: number;
  mandatory_compliance_percentage: number;
}

export interface ComplianceWorkflowQueue {
  count: number;
  items: ComplianceReviewItem[];
}

export interface CatalogCoverage {
  expected_sections_count: number;
  seeded_sections_count: number;
  expected_items_count: number;
  seeded_item_definitions_count: number;
  tenant_checklist_items_count: number;
  missing_section_codes: string[];
  extra_section_codes: string[];
  missing_item_definition_codes: string[];
  extra_item_definition_codes: string[];
  tenant_missing_item_codes: string[];
  tenant_extra_item_codes: string[];
  is_catalog_complete: boolean;
  is_tenant_checklist_complete: boolean;
}

export interface ComplianceTenantSummary {
  id: string;
  slug: string;
  name: string;
  institution_type: string;
}

export interface ComplianceReview {
  tenant: ComplianceTenantSummary;
  summary: {
    total_items: number;
    compliant_items: number;
    non_compliant_items: number;
    critical_missing_items: number;
    under_review_items: number;
    approved_not_published_items: number;
    blocked_items: number;
    overdue_review_items: number;
    due_soon_review_items: number;
    assigned_owner_items: number;
    assigned_reviewer_items: number;
    unassigned_mandatory_items: number;
    compliance_percentage: number;
    generated_at: string;
  };
  status_counts: Record<string, number>;
  sections: ComplianceReviewSection[];
  workflow_queues: Record<string, ComplianceWorkflowQueue>;
  critical_missing: ComplianceReviewItem[];
  review_calendar: {
    overdue: ComplianceReviewItem[];
    due_soon: ComplianceReviewItem[];
  };
  catalog_coverage: CatalogCoverage;
  recommended_actions: string[];
}

export interface ComplianceFramework {
  id: string;
  code: string;
  name: string;
  short_name: string;
  description: string;
  framework_type: string;
  authority_name: string;
  source_url: string;
  public_page_type_key: string;
  lifecycle_status: string;
  sequence: number;
  is_active: boolean;
  is_primary: boolean;
  sections_count: number;
  item_definitions_count: number;
  tenant_items_count: number;
  tenant_compliant_items_count: number;
  tenant_missing_items_count: number;
  checklist_available: boolean;
}


export interface ComplianceReminderRow extends ComplianceReviewItem {
  kind: string;
  due_at: string | null;
  days_until_due: number | null;
  days_overdue: number | null;
  recipient?: MembershipDisplay | null;
  reason?: string;
  severity?: string;
  suggested_action?: string;
}

export interface ComplianceReminderPolicy {
  owner_due_soon_days: number;
  reviewer_due_soon_days: number;
  public_review_due_soon_days: number;
  escalation_after_overdue_days: number;
  transport: string;
  email_delivery_enabled: boolean;
  notes: string[];
}

export interface ComplianceReminderSummary {
  owner_overdue: number;
  owner_due_soon: number;
  reviewer_overdue: number;
  reviewer_due_soon: number;
  public_review_overdue: number;
  public_review_due_soon: number;
  unassigned_mandatory: number;
  missing_reviewer: number;
  total_reminders: number;
  total_escalations: number;
  critical_escalations: number;
}

export interface ComplianceReminderReport {
  tenant: ComplianceTenantSummary;
  generated_at: string;
  dry_run: boolean;
  email_delivery_enabled: boolean;
  transport: string;
  policy: ComplianceReminderPolicy;
  summary: ComplianceReminderSummary;
  buckets: Record<string, ComplianceReminderRow[]>;
  escalations: ComplianceReminderRow[];
  admin_escalation_recipients: MembershipDisplay[];
  emitted: boolean;
}

export interface ComplianceDashboardCard {
  key: string;
  label: string;
  value: number;
  unit: string;
  severity: "ok" | "warning" | "critical" | string;
}

export interface ComplianceWorkflowDashboard {
  summary: Record<string, number>;
  queues: Record<string, ComplianceReviewItem[]>;
  generated_at: string;
}

export interface ComplianceReconciliationSummary {
  is_catalog_complete: boolean;
  is_tenant_checklist_complete: boolean;
  missing_section_codes: string[];
  missing_item_definition_codes: string[];
  tenant_missing_item_codes: string[];
  tenant_extra_item_codes: string[];
  missing_items: Array<{
    id: string;
    code: string;
    title: string;
    section: string;
    section_name: string;
    sequence: number;
    is_mandatory: boolean;
    allow_not_applicable: boolean;
    expected_content_type: string;
  }>;
  missing_items_count: number;
  can_reconcile: boolean;
  reconcile_endpoint: string;
}

export interface ComplianceDashboard {
  tenant: ComplianceTenantSummary;
  generated_at: string;
  summary: ComplianceReview["summary"];
  cards: ComplianceDashboardCard[];
  status_counts: Record<string, number>;
  sections: ComplianceReviewSection[];
  workflow: ComplianceWorkflowDashboard;
  reconciliation: ComplianceReconciliationSummary;
  reminders?: Pick<ComplianceReminderReport, "summary" | "policy" | "buckets" | "escalations" | "admin_escalation_recipients" | "email_delivery_enabled" | "transport"> & { endpoint: string };
  attention: {
    critical_missing: ComplianceReviewItem[];
    unassigned_mandatory?: ComplianceReviewItem[];
    review_calendar: {
      overdue: ComplianceReviewItem[];
      due_soon: ComplianceReviewItem[];
    };
    recommended_actions: string[];
  };
}

export interface AssignedDisclosureQueue {
  membership: MembershipDisplay | null;
  summary: {
    owned_items: number;
    review_items: number;
    total_unique_items: number;
  };
  owned_items: ComplianceReviewItem[];
  review_items: ComplianceReviewItem[];
}

export function fetchComplianceReview(): Promise<ComplianceReview> {
  return authenticatedFetch<ComplianceReview>("/api/v1/disclosures/compliance-review/");
}

export async function fetchComplianceFrameworks(): Promise<ComplianceFramework[]> {
  const payload = await authenticatedFetch<ComplianceFramework[] | PaginatedResponse<ComplianceFramework>>(
    "/api/v1/disclosures/frameworks/",
  );
  return listResults(payload);
}

export function fetchComplianceDashboard(): Promise<ComplianceDashboard> {
  return authenticatedFetch<ComplianceDashboard>("/api/v1/disclosures/dashboard/");
}

export function fetchAssignedDisclosures(): Promise<AssignedDisclosureQueue> {
  return authenticatedFetch<AssignedDisclosureQueue>("/api/v1/disclosures/assigned-to-me/");
}


export function fetchComplianceReminders(): Promise<ComplianceReminderReport> {
  return authenticatedFetch<ComplianceReminderReport>("/api/v1/disclosures/reminders/");
}
