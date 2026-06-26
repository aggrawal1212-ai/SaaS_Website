import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export type MembershipStatus = "active" | "invited" | "suspended" | "removed";
export type MembershipType = "admin" | "staff" | "faculty" | "student" | "applicant" | "support" | "other";
export type RoleScope = "platform" | "tenant" | "department" | "own";

export interface TenantUserMembership {
  id: string;
  user: {
    id: string;
    email: string;
    full_name: string;
    phone?: string;
    is_platform_staff: boolean;
  };
  status: MembershipStatus;
  designation: string;
  membership_type: MembershipType;
  roles: string[];
}

export interface PermissionItem {
  id: string;
  code: string;
  name: string;
  module_code: string;
  description: string;
}

export interface RoleItem {
  id: string;
  code: string;
  name: string;
  scope: RoleScope;
  is_system_role: boolean;
  permissions: string[];
}

export interface MembershipPayload {
  email?: string;
  full_name?: string;
  phone?: string;
  password?: string;
  status?: MembershipStatus;
  designation?: string;
  membership_type?: MembershipType;
  role_codes?: string[];
}

export interface RolePayload {
  code: string;
  name: string;
  scope: RoleScope;
  permission_codes: string[];
}

async function fetchList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export async function fetchTenantUsers(): Promise<TenantUserMembership[]> {
  return fetchList<TenantUserMembership>("/api/v1/users/");
}

export async function createTenantUser(payload: MembershipPayload): Promise<TenantUserMembership> {
  return authenticatedFetch<TenantUserMembership>("/api/v1/users/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateTenantUser(id: string, payload: MembershipPayload): Promise<TenantUserMembership> {
  return authenticatedFetch<TenantUserMembership>(`/api/v1/users/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function removeTenantUser(id: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/users/${id}/`, { method: "DELETE" });
}

export async function fetchRoles(): Promise<RoleItem[]> {
  return fetchList<RoleItem>("/api/v1/roles/");
}

export async function createRole(payload: RolePayload): Promise<RoleItem> {
  return authenticatedFetch<RoleItem>("/api/v1/roles/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateRole(id: string, payload: RolePayload): Promise<RoleItem> {
  return authenticatedFetch<RoleItem>(`/api/v1/roles/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteRole(id: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/roles/${id}/`, { method: "DELETE" });
}

export async function fetchPermissions(): Promise<PermissionItem[]> {
  return fetchList<PermissionItem>("/api/v1/permissions/");
}

export interface SubAdminAccessTemplate {
  key: string;
  label: string;
  description: string;
  area_keys: string[];
  page_scope: string;
  can_review: boolean;
  can_publish: boolean;
}

export interface SubAdminAccessArea {
  key: string;
  label: string;
  description: string;
  permission_codes: string[];
  recommended_template_keys: string[];
  required_feature_code?: string | null;
  feature_note?: string;
}

export interface SubAdminDisabledArea {
  key: string;
  label: string;
  required_feature_code?: string | null;
  reason: string;
}

export interface SubAdminAccessCatalog {
  tenant: { id: string; slug: string; name: string; institution_type?: string };
  institution_profile?: {
    category: string;
    category_label: string;
    subtype: string;
    subtype_label: string;
    allowed_optional_features: string[];
  };
  selected_feature_codes: string[];
  templates: SubAdminAccessTemplate[];
  areas: SubAdminAccessArea[];
  disabled_areas: SubAdminDisabledArea[];
  page_scopes: Array<{ value: string; label: string }>;
  scope_note?: string;
  default_template_key: string;
}

export interface SubAdminAssignedPage {
  id: string;
  title: string;
  slug: string;
  status: string;
  page_type_key: string;
}

export interface SubAdminAssignedDepartment {
  id: string;
  name: string;
  slug: string;
  code: string;
}

export interface SubAdminAccessProfile {
  id: string;
  membership: TenantUserMembership;
  access_template_key: string;
  area_keys: string[];
  page_scope: string;
  can_review: boolean;
  can_publish: boolean;
  notes: string;
  assigned_pages: SubAdminAssignedPage[];
  assigned_departments: SubAdminAssignedDepartment[];
  summary: {
    id: string;
    access_template_key: string;
    area_keys: string[];
    page_scope: string;
    can_review: boolean;
    can_publish: boolean;
    notes: string;
    managed_role: string;
    permission_codes: string[];
    assigned_page_count: number;
    assigned_department_count: number;
  };
  created_at: string;
  updated_at: string;
}

export interface SubAdminAccessPayload {
  email?: string;
  full_name?: string;
  phone?: string;
  password?: string;
  status?: MembershipStatus;
  designation?: string;
  membership_type?: MembershipType;
  access_template_key?: string;
  area_keys?: string[];
  page_scope?: string;
  page_ids?: string[];
  department_ids?: string[];
  can_review?: boolean;
  can_publish?: boolean;
  notes?: string;
}

export interface WebsitePageOption {
  id: string;
  title: string;
  slug: string;
  status: string;
  page_type_key: string;
}

export interface DepartmentOption {
  id: string;
  name: string;
  slug: string;
  code: string;
  status: string;
}

export async function fetchSubAdminAccessCatalog(): Promise<SubAdminAccessCatalog> {
  return authenticatedFetch<SubAdminAccessCatalog>("/api/v1/users/sub-admin-access/catalog/");
}

export async function fetchSubAdminAccessProfiles(): Promise<SubAdminAccessProfile[]> {
  return fetchList<SubAdminAccessProfile>("/api/v1/users/sub-admin-access/");
}

export async function createSubAdminAccess(payload: SubAdminAccessPayload): Promise<SubAdminAccessProfile> {
  return authenticatedFetch<SubAdminAccessProfile>("/api/v1/users/sub-admin-access/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateSubAdminAccess(id: string, payload: SubAdminAccessPayload): Promise<SubAdminAccessProfile> {
  return authenticatedFetch<SubAdminAccessProfile>(`/api/v1/users/sub-admin-access/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function removeSubAdminAccess(id: string): Promise<void> {
  await authenticatedFetch<void>(`/api/v1/users/sub-admin-access/${id}/`, { method: "DELETE" });
}

export async function fetchWebsitePageOptions(): Promise<WebsitePageOption[]> {
  return fetchList<WebsitePageOption>("/api/v1/website/pages/");
}

export async function fetchDepartmentOptions(): Promise<DepartmentOption[]> {
  return fetchList<DepartmentOption>("/api/v1/departments/");
}
