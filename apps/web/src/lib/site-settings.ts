import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface TenantSettings {
  id: string;
  default_language: string;
  supported_languages: string[];
  timezone: string;
  academic_year_start_month: number;
  public_site_enabled: boolean;
  search_enabled: boolean;
}

export interface TenantTheme {
  id: string;
  logo_file: string | null;
  favicon_file: string | null;
  primary_color: string;
  secondary_color: string;
  accent_color: string;
  font_family: string;
  homepage_layout_key: string;
  custom_css: Record<string, unknown>;
}

export interface TenantDomainDnsInstruction {
  type: string;
  host: string;
  value: string;
  purpose: string;
  required_for_verification: boolean;
}

export interface TenantDomain {
  id: string;
  domain: string;
  domain_type: string;
  is_primary: boolean;
  verification_status: string;
  verification_method: string;
  verification_token: string;
  verification_attempts: number;
  last_checked_at: string | null;
  verified_at: string | null;
  failure_reason: string;
  expected_cname_target: string;
  ssl_status: string;
  ssl_last_checked_at: string | null;
  ssl_failure_reason: string;
  redirect_mode: string;
  is_https_enforced: boolean;
  provider_status: Record<string, unknown>;
  can_make_primary: boolean;
  dns_instructions: {
    mode: string;
    txt_record_host: string;
    txt_record_value: string;
    cname_target: string;
    records: TenantDomainDnsInstruction[];
    redirect_modes: string[];
    ssl: { provider: string; status: string; note: string };
    local_note: string;
  };
  created_at: string;
  updated_at: string;
}

export type NavigationLinkType = "internal" | "external" | "anchor";

export interface PublicNavigationItem {
  id: string;
  label: string;
  url: string;
  link_type: NavigationLinkType | string;
  sequence: number;
  is_active: boolean;
  opens_new_tab: boolean;
  created_at: string;
  updated_at: string;
}

export interface TenantSettingsPayload {
  default_language?: string;
  supported_languages?: string[];
  timezone?: string;
  academic_year_start_month?: number;
  public_site_enabled?: boolean;
  search_enabled?: boolean;
}

export interface TenantThemePayload {
  logo_file?: string | null;
  favicon_file?: string | null;
  primary_color?: string;
  secondary_color?: string;
  accent_color?: string;
  font_family?: string;
  homepage_layout_key?: string;
  custom_css?: Record<string, unknown>;
}

export interface PublicNavigationPayload {
  label: string;
  url: string;
  link_type: NavigationLinkType;
  sequence: number;
  is_active: boolean;
  opens_new_tab: boolean;
}

export interface TenantDomainCreatePayload {
  domain: string;
  make_primary?: boolean;
  redirect_mode?: string;
}

export interface TenantDomainUpdatePayload {
  make_primary?: boolean;
  redirect_mode?: string;
  is_https_enforced?: boolean;
}

export interface TenantDomainVerifyPayload {
  observed_txt_values?: string[];
  observed_cname_target?: string;
}

export interface TenantDomainVerifyResult {
  domain: TenantDomain;
  verification_result: Record<string, unknown>;
}

async function fetchList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export function fetchTenantSettings(): Promise<TenantSettings> {
  return authenticatedFetch<TenantSettings>("/api/v1/tenant-settings/");
}

export function updateTenantSettings(payload: TenantSettingsPayload): Promise<TenantSettings> {
  return authenticatedFetch<TenantSettings>("/api/v1/tenant-settings/", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchTenantTheme(): Promise<TenantTheme> {
  return authenticatedFetch<TenantTheme>("/api/v1/tenant-theme/");
}

export function updateTenantTheme(payload: TenantThemePayload): Promise<TenantTheme> {
  return authenticatedFetch<TenantTheme>("/api/v1/tenant-theme/", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchTenantDomains(): Promise<TenantDomain[]> {
  return fetchList<TenantDomain>("/api/v1/tenant-domains/");
}

export function createTenantDomain(payload: TenantDomainCreatePayload): Promise<TenantDomain> {
  return authenticatedFetch<TenantDomain>("/api/v1/tenant-domains/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTenantDomain(domainId: string, payload: TenantDomainUpdatePayload): Promise<TenantDomain> {
  return authenticatedFetch<TenantDomain>(`/api/v1/tenant-domains/${domainId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function verifyTenantDomain(domainId: string, payload: TenantDomainVerifyPayload = {}): Promise<TenantDomainVerifyResult> {
  return authenticatedFetch<TenantDomainVerifyResult>(`/api/v1/tenant-domains/${domainId}/verify/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteTenantDomain(domainId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/tenant-domains/${domainId}/`, { method: "DELETE" });
}

export function fetchPublicNavigation(): Promise<PublicNavigationItem[]> {
  return fetchList<PublicNavigationItem>("/api/v1/public-navigation/");
}

export function createPublicNavigationItem(payload: PublicNavigationPayload): Promise<PublicNavigationItem> {
  return authenticatedFetch<PublicNavigationItem>("/api/v1/public-navigation/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updatePublicNavigationItem(
  itemId: string,
  payload: Partial<PublicNavigationPayload>,
): Promise<PublicNavigationItem> {
  return authenticatedFetch<PublicNavigationItem>(`/api/v1/public-navigation/${itemId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deletePublicNavigationItem(itemId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/public-navigation/${itemId}/`, { method: "DELETE" });
}
