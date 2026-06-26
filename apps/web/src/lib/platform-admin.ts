import { listResults, type PaginatedResponse } from "./api-client";
import { authenticatedFetch } from "./auth";
import type { Tenant } from "./tenant";

export interface TenantOnboardingRequest {
  name: string;
  short_name?: string;
  slug: string;
  institution_type: string;
  primary_email?: string;
  primary_phone?: string;
  address?: string;
  city?: string;
  state?: string;
  country?: string;
  admin_full_name: string;
  admin_email: string;
  admin_phone?: string;
  admin_password: string;
  preset_key?: string;
  activate_now?: boolean;
  onboarding_mode?: "platform_assisted" | "self_service" | "demo";
  wizard_preset_key?: string;
  selected_feature_codes?: string[];
  admin_access_code?: string;
  admin_access_code_required?: boolean;
  run_setup_wizard?: boolean;
  target_launch_date?: string | null;
  onboarding_notes?: string;
}

export interface TenantOnboardingProfile {
  id: string;
  onboarding_mode: string;
  lifecycle_status: string;
  requested_by_name?: string;
  requested_by_email?: string;
  requested_by_phone?: string;
  primary_admin_email?: string;
  wizard_preset_key: string;
  design_preset_key: string;
  selected_feature_codes?: string[];
  login_access_code_required?: boolean;
  target_launch_date?: string | null;
  activated_at?: string | null;
  last_handoff_at?: string | null;
  last_checklist_at?: string | null;
  notes?: string;
}

export interface TenantOnboardingStep {
  key: string;
  title: string;
  status: "done" | "warning" | "blocked" | string;
  detail: string;
  url: string;
}

export interface TenantOnboardingHandoff {
  tenant: Tenant;
  profile: TenantOnboardingProfile;
  handoff_status: string;
  admin_login_url: string;
  admin_dashboard_url?: string;
  admin_welcome_url?: string;
  public_preview_url: string;
  master_admin?: {
    email: string;
    role: string;
    login_url: string;
    dashboard_url: string;
    welcome_url: string;
    password_note: string;
    first_steps: string[];
  };
  handoff_links?: {
    summary_markdown_url?: string;
    starter_data_package_url?: string;
  };
  primary_domain: null | {
    id: string;
    domain: string;
    domain_type: string;
    is_primary: boolean;
    verification_status: string;
    ssl_status: string;
  };
  domain_summary: { total: number; verified: number; has_primary: boolean };
  onboarding: { status: string; score: number; summary: Record<string, unknown>; next_actions: TenantOnboardingStep[] };
  launch: { status: string; score: number; blockers: string[]; warnings: string[]; canonical_base_url?: string; public_url?: string };
  billing: { status: string; plan: null | { code?: string; name?: string }; subscription: null | { status?: string; billing_cycle?: string }; warnings: string[]; blockers: string[] };
  handoff_steps: TenantOnboardingStep[];
  generated_at: string;
}

export interface TenantOnboardingResult {
  tenant: Tenant;
  admin_user: { id: string; email: string; full_name: string; was_created?: boolean };
  membership_id: string;
  preset_key: string;
  selected_feature_codes?: string[];
  applied_feature_codes?: string[];
  onboarding_profile?: Pick<TenantOnboardingProfile, "id" | "onboarding_mode" | "lifecycle_status" | "wizard_preset_key" | "design_preset_key" | "selected_feature_codes" | "login_access_code_required">;
  login_access_note?: string;
  handoff?: TenantOnboardingHandoff;
  login_url: string;
  public_site_url: string;
}

export interface PlatformTenantOnboardingOverview {
  summary: Record<string, number>;
  profile_counts: Record<string, number>;
  tenants: TenantOnboardingHandoff[];
  generated_at: string;
}

export async function onboardTenant(payload: TenantOnboardingRequest): Promise<TenantOnboardingResult> {
  return authenticatedFetch<TenantOnboardingResult>("/api/v1/platform/tenants/onboard/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchPlatformTenantOnboardingOverview(): Promise<PlatformTenantOnboardingOverview> {
  return authenticatedFetch<PlatformTenantOnboardingOverview>("/api/v1/platform/tenants/onboarding/");
}

export async function fetchPlatformTenantList(): Promise<Tenant[]> {
  const payload = await authenticatedFetch<Tenant[] | PaginatedResponse<Tenant>>("/api/v1/tenants/");
  return listResults(payload);
}

export async function fetchPlatformTenantOnboardingDetail(tenantSlug: string): Promise<TenantOnboardingHandoff> {
  return authenticatedFetch<TenantOnboardingHandoff>(`/api/v1/platform/tenants/${tenantSlug}/onboarding/`);
}

export async function runTenantStarterSetup(tenantSlug: string, payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return authenticatedFetch<Record<string, unknown>>(`/api/v1/platform/tenants/${tenantSlug}/starter-setup/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}


export interface TenantFeatureAccessUpdateRequest {
  institution_type?: string;
  selected_feature_codes?: string[];
  admin_access_code?: string;
  admin_access_code_required?: boolean;
  wizard_preset_key?: string;
  design_preset_key?: string;
  notes?: string;
}

export async function updateTenantFeatureAccess(tenantSlug: string, payload: TenantFeatureAccessUpdateRequest): Promise<TenantOnboardingHandoff> {
  return authenticatedFetch<TenantOnboardingHandoff>(`/api/v1/platform/tenants/${tenantSlug}/feature-access/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function updateTenantOnboardingAction(tenantSlug: string, action: "mark_ready" | "activate" | "reopen" | "block", notes = ""): Promise<TenantOnboardingHandoff> {
  return authenticatedFetch<TenantOnboardingHandoff>(`/api/v1/platform/tenants/${tenantSlug}/onboarding/action/`, {
    method: "POST",
    body: JSON.stringify({ action, notes }),
  });
}

export interface TenantActivationRequestCreatePayload {
  institution_name: string;
  institution_type?: string;
  preferred_slug?: string;
  website_url?: string;
  city?: string;
  state?: string;
  country?: string;
  contact_name: string;
  contact_designation?: string;
  contact_email: string;
  contact_phone?: string;
  requested_plan_code?: string;
  target_launch_date?: string | null;
  message?: string;
  consent_contact: boolean;
  consent_terms: boolean;
  honeypot?: string;
}

export interface TenantActivationRequestRecord {
  id?: string;
  public_reference: string;
  status: string;
  priority?: string;
  source_channel?: string;
  institution_name: string;
  institution_type: string;
  preferred_slug?: string;
  website_url?: string;
  city?: string;
  state?: string;
  country?: string;
  contact_name?: string;
  contact_designation?: string;
  contact_email?: string;
  contact_phone?: string;
  requested_plan_code?: string;
  onboarding_mode?: string;
  wizard_preset_key?: string;
  design_preset_key?: string;
  target_launch_date?: string | null;
  message?: string;
  review_notes?: string;
  platform_notes?: string;
  reviewed_by_email?: string;
  reviewed_at?: string | null;
  converted_tenant?: Tenant | null;
  converted_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface TenantActivationRequestCreateResult {
  accepted: boolean;
  created?: boolean;
  public_reference: string;
  status: string;
  status_lookup_token?: string;
  message: string;
  request?: TenantActivationRequestRecord;
}

export interface PlatformActivationRequestOverview {
  summary: Record<string, number>;
  status_counts: Record<string, number>;
  requests: TenantActivationRequestRecord[];
  generated_at: string;
}

export async function fetchPlatformActivationRequests(): Promise<PlatformActivationRequestOverview> {
  return authenticatedFetch<PlatformActivationRequestOverview>("/api/v1/platform/tenants/activation-requests/");
}

export async function updateActivationRequestAction(requestId: string, action: "mark_review" | "shortlist" | "approve" | "reject" | "duplicate" | "spam" | "link_tenant", notes = "", tenantSlug = ""): Promise<TenantActivationRequestRecord> {
  return authenticatedFetch<TenantActivationRequestRecord>(`/api/v1/platform/tenants/activation-requests/${requestId}/action/`, {
    method: "POST",
    body: JSON.stringify({ action, notes, tenant_slug: tenantSlug }),
  });
}

export interface LocalPilotReadinessCheck {
  key: string;
  title: string;
  passed: boolean;
  severity: "critical" | "recommended" | string;
  detail: string;
  action?: string;
}

export interface LocalPilotReadinessSampleSite {
  slug: string;
  institution_type: string;
  blueprint_key: string;
  exists: boolean;
  status?: string;
  public_url: string;
  counts: Record<string, number>;
  sample_acceptance?: {
    status?: string;
    passed?: boolean;
    open_markers?: number;
  };
}

export interface LocalPilotReadinessReport {
  status: "ready" | "warning" | "blocked" | string;
  summary: {
    total: number;
    passed: number;
    critical_failed: number;
    recommended_failed: number;
    sample_site_count: number;
    sample_sites_ready: number;
  };
  scope_note: string;
  sample_sites: LocalPilotReadinessSampleSite[];
  checks: LocalPilotReadinessCheck[];
  next_actions: LocalPilotReadinessCheck[];
  commands: {
    prepare_samples: string;
    browser_smoke: string;
    l6_acceptance: string;
  };
}

export async function fetchLocalPilotReadiness(): Promise<LocalPilotReadinessReport> {
  return authenticatedFetch<LocalPilotReadinessReport>("/api/v1/platform/local-pilot-readiness/");
}


export interface HierarchyFeatureSurface {
  key: string;
  label: string;
  enabled: boolean;
  reason: string;
  selected_feature_code: string | null;
  backend_module_code: string | null;
  admin_routes: string[];
  public_routes: string[];
  note: string;
}

export interface HierarchyFeatureAccessPayload {
  tenant: { id: string; slug: string; name: string; institution_type: string };
  selected_feature_codes: string[];
  enabled_module_codes: string[];
  expected_backend_module_codes: string[];
  informational_only_features: string[];
  platform_enableable_optional_modules: string[];
  workflow_modules_blocked_in_local_phase: string[];
  surfaces: HierarchyFeatureSurface[];
  blockers: string[];
  warnings: string[];
  status: "ready" | "warning" | "blocked";
  hierarchy: string[];
}

export async function fetchHierarchyFeatureAccess(): Promise<HierarchyFeatureAccessPayload> {
  return authenticatedFetch<HierarchyFeatureAccessPayload>("/api/v1/tenant-modules/feature-access/");
}

export async function changePlatformTenantAdminPassword(tenantSlug: string, newPassword?: string, newEmail?: string): Promise<{ detail: string; email?: string }> {
  return authenticatedFetch<{ detail: string; email?: string }>(`/api/v1/platform/tenants/${tenantSlug}/change-admin-password/`, {
    method: "POST",
    body: JSON.stringify({ new_password: newPassword, new_email: newEmail }),
  });
}

