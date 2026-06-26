import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface PlatformModule {
  id: string;
  code: string;
  name: string;
  description: string;
  category: string;
  is_core: boolean;
  is_active: boolean;
}

export interface TenantModuleItem {
  id: string;
  module: PlatformModule;
  is_enabled: boolean;
  settings: Record<string, unknown>;
  enabled_at: string | null;
  can_disable: boolean;
  safety_note: string;
}

export interface TenantModuleSummary {
  total: number;
  core_total: number;
  optional_total: number;
  enabled_total: number;
  disabled_optional_total: number;
  categories: Record<string, {
    total: number;
    core_total: number;
    optional_total: number;
    enabled_total: number;
  }>;
  enabled_optional_codes: string[];
  disabled_optional_codes: string[];
  core_codes: string[];
}

export interface TenantModuleUpdatePayload {
  is_enabled?: boolean;
  settings?: Record<string, unknown>;
}

export async function fetchTenantModules(): Promise<TenantModuleItem[]> {
  const payload = await authenticatedFetch<TenantModuleItem[] | PaginatedResponse<TenantModuleItem>>("/api/v1/tenant-modules/");
  return listResults(payload);
}

export function fetchTenantModuleSummary(): Promise<TenantModuleSummary> {
  return authenticatedFetch<TenantModuleSummary>("/api/v1/tenant-modules/summary/");
}

export function updateTenantModule(moduleCode: string, payload: TenantModuleUpdatePayload): Promise<TenantModuleItem> {
  return authenticatedFetch<TenantModuleItem>(`/api/v1/tenant-modules/${moduleCode}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
