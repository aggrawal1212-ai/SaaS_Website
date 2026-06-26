import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface AdmissionsSummary {
  modules: { admissions_enabled: boolean; payments_enabled: boolean };
  counts: Record<string, number>;
  session_status_counts: Record<string, number>;
  application_status_counts: Record<string, number>;
  fee_collection: Record<string, number>;
  readiness_percentage: number;
  missing_steps: string[];
}

export interface AdmissionSessionItem {
  id: string;
  name: string;
  academic_year: string;
  status: string;
  start_date: string | null;
  end_date: string | null;
  application_count?: number;
  offering_count?: number;
}

export interface AdmissionOfferingItem {
  id: string;
  session: string;
  session_name: string;
  program: string;
  program_name: string;
  program_code: string;
  seats: number;
  eligibility: string;
}

export interface ApplicationFormItem {
  id: string;
  session: string;
  session_name: string;
  name: string;
  status: string;
  field_count?: number;
}

export interface ApplicationFormFieldItem {
  id: string;
  form: string;
  form_name: string;
  field_key: string;
  label: string;
  field_type: string;
  is_required: boolean;
  validation_rules: Record<string, unknown>;
  options: string[];
  sequence: number;
}

export interface FeeHeadItem {
  id: string;
  code: string;
  name: string;
  amount_paise: number;
  amount_rupees: number;
  is_active: boolean;
}

export interface ApplicationItem {
  id: string;
  session: string;
  session_name: string;
  program: string;
  program_name: string;
  program_code: string;
  applicant_user: string;
  applicant_email: string;
  applicant_name: string;
  application_number: string;
  status: string;
  form_data: Record<string, unknown>;
  submitted_at: string | null;
  latest_payment_status: null | { order_id: string; status: string; amount_paise: number };
}

async function fetchList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export function fetchAdmissionsSummary(): Promise<AdmissionsSummary> {
  return authenticatedFetch<AdmissionsSummary>("/api/v1/admissions/summary/");
}

export function fetchAdmissionSessions(): Promise<AdmissionSessionItem[]> {
  return fetchList<AdmissionSessionItem>("/api/v1/admissions/sessions/");
}

export function createAdmissionSession(payload: Partial<AdmissionSessionItem>): Promise<AdmissionSessionItem> {
  return authenticatedFetch<AdmissionSessionItem>("/api/v1/admissions/sessions/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchAdmissionOfferings(): Promise<AdmissionOfferingItem[]> {
  return fetchList<AdmissionOfferingItem>("/api/v1/admissions/offerings/");
}

export function createAdmissionOffering(payload: { session: string; program: string; seats: number; eligibility?: string }): Promise<AdmissionOfferingItem> {
  return authenticatedFetch<AdmissionOfferingItem>("/api/v1/admissions/offerings/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchApplicationForms(): Promise<ApplicationFormItem[]> {
  return fetchList<ApplicationFormItem>("/api/v1/admissions/forms/");
}

export function createApplicationForm(payload: { session: string; name: string; status?: string }): Promise<ApplicationFormItem> {
  return authenticatedFetch<ApplicationFormItem>("/api/v1/admissions/forms/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchApplicationFormFields(formId?: string): Promise<ApplicationFormFieldItem[]> {
  return fetchList<ApplicationFormFieldItem>(formId ? `/api/v1/admissions/form-fields/?form=${formId}` : "/api/v1/admissions/form-fields/");
}

export function createApplicationFormField(payload: Partial<ApplicationFormFieldItem>): Promise<ApplicationFormFieldItem> {
  return authenticatedFetch<ApplicationFormFieldItem>("/api/v1/admissions/form-fields/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchFeeHeads(): Promise<FeeHeadItem[]> {
  return fetchList<FeeHeadItem>("/api/v1/admissions/fee-heads/");
}

export function createFeeHead(payload: { code: string; name: string; amount_paise: number; is_active?: boolean }): Promise<FeeHeadItem> {
  return authenticatedFetch<FeeHeadItem>("/api/v1/admissions/fee-heads/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchApplications(): Promise<ApplicationItem[]> {
  return fetchList<ApplicationItem>("/api/v1/admissions/applications/");
}

export function submitApplication(id: string): Promise<ApplicationItem> {
  return authenticatedFetch<ApplicationItem>(`/api/v1/admissions/applications/${id}/submit/`, { method: "POST" });
}

export function createApplicationFeeOrder(id: string, feeHeadId: string): Promise<{ order_id: string; order_status: string; gateway_order_id: string; checkout_url: string }> {
  return authenticatedFetch(`/api/v1/admissions/applications/${id}/create-fee-order/`, { method: "POST", body: JSON.stringify({ fee_head_id: feeHeadId }) });
}
