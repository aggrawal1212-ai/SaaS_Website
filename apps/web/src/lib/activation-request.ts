import { apiFetch } from "./api-client";
import type { TenantActivationRequestCreatePayload, TenantActivationRequestCreateResult, TenantActivationRequestRecord } from "./platform-admin";

export interface ActivationRequestConfig {
  enabled: boolean;
  review_required: boolean;
  default_wizard_preset: string;
  default_design_preset: string;
  status_lookup: string;
  creates_tenant_automatically: boolean;
}

export async function fetchActivationRequestConfig(): Promise<ActivationRequestConfig> {
  return apiFetch<ActivationRequestConfig>("/api/v1/public/onboarding/activation-requests/config/");
}

export async function submitActivationRequest(payload: TenantActivationRequestCreatePayload): Promise<TenantActivationRequestCreateResult> {
  return apiFetch<TenantActivationRequestCreateResult>("/api/v1/public/onboarding/activation-requests/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchActivationRequestStatus(reference: string, token: string): Promise<TenantActivationRequestRecord> {
  return apiFetch<TenantActivationRequestRecord>(`/api/v1/public/onboarding/activation-requests/${encodeURIComponent(reference)}/status/`, {
    query: { token },
  });
}
