import { ApiError, apiFetch } from "./api-client";
import type { Tenant } from "./tenant";

const ACCESS_TOKEN_KEY = "hei.access_token";
const REFRESH_TOKEN_KEY = "hei.refresh_token";
const CURRENT_USER_CACHE_MS = 120_000;
const SELECTED_TENANT_SLUG_KEY = "hei.selected_tenant_slug";
let currentUserCache: { token: string | null; tenantSlug: string; at: number; value: CurrentUser } | null = null;

export interface CurrentFeatureSurface {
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

export interface CurrentFeatureAccess {
  selected_feature_codes: string[];
  enabled_module_codes: string[];
  expected_backend_module_codes: string[];
  informational_only_features: string[];
  platform_enableable_optional_modules: string[];
  workflow_modules_blocked_in_local_phase: string[];
  surfaces: CurrentFeatureSurface[];
  blockers: string[];
  warnings: string[];
  status: "ready" | "warning" | "blocked" | string;
}

export interface CurrentSubAdminScope {
  is_object_scoped: boolean;
  profile: {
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
  } | null;
  allowed_area_keys?: string[];
  assigned_page_ids?: string[];
  assigned_department_ids?: string[];
}

export interface CurrentUser {
  user: {
    id: string;
    email: string;
    full_name: string;
    phone?: string;
    is_platform_staff: boolean;
  };
  memberships: Array<{
    tenant: Tenant;
    membership: {
      id: string;
      status: string;
      designation: string;
      membership_type: string;
      roles: string[];
    };
  }>;
  current_tenant: Tenant | null;
  permissions: string[];
  feature_access?: CurrentFeatureAccess | null;
  subadmin_scope?: CurrentSubAdminScope | null;
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function getSelectedTenantSlug(): string {
  if (typeof window === "undefined") return "";
  return (window.localStorage.getItem(SELECTED_TENANT_SLUG_KEY) || "").trim().toLowerCase();
}

export function setSelectedTenantSlug(slug: string): void {
  if (typeof window === "undefined") return;
  const normalized = slug.trim().toLowerCase();
  if (normalized) {
    window.localStorage.setItem(SELECTED_TENANT_SLUG_KEY, normalized);
  } else {
    window.localStorage.removeItem(SELECTED_TENANT_SLUG_KEY);
  }
  currentUserCache = null;
}

export function clearAuthTokens(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_KEY);
  window.localStorage.removeItem(SELECTED_TENANT_SLUG_KEY);
  currentUserCache = null;
}

export async function login(email: string, password: string, otpCode?: string, accessCode?: string): Promise<void> {
  const body: { email: string; password: string; otp_code?: string; access_code?: string } = { email, password };
  if (otpCode?.trim()) body.otp_code = otpCode.trim();
  if (accessCode?.trim()) body.access_code = accessCode.trim();
  const tokens = await apiFetch<{ access: string; refresh: string }>(
    "/api/v1/auth/login/",
    { method: "POST", body: JSON.stringify(body) },
  );
  window.localStorage.setItem(ACCESS_TOKEN_KEY, tokens.access);
  window.localStorage.setItem(REFRESH_TOKEN_KEY, tokens.refresh);
  window.localStorage.removeItem(SELECTED_TENANT_SLUG_KEY);
  currentUserCache = null;
}

export async function requestPasswordReset(email: string): Promise<void> {
  await apiFetch<void>("/api/v1/auth/password-reset/request/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(uid: string, token: string, newPassword: string): Promise<void> {
  await apiFetch<void>("/api/v1/auth/password-reset/confirm/", {
    method: "POST",
    body: JSON.stringify({ uid, token, new_password: newPassword }),
  });
}


export async function requestEmailVerification(): Promise<void> {
  await authenticatedFetch<void>("/api/v1/auth/email-verification/request/", {
    method: "POST",
  });
}

export async function confirmEmailVerification(token: string): Promise<void> {
  await apiFetch<void>("/api/v1/auth/email-verification/confirm/", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export async function acceptInvitation(token: string, password: string, fullName?: string, phone?: string): Promise<void> {
  await apiFetch<void>("/api/v1/auth/invitations/accept/", {
    method: "POST",
    body: JSON.stringify({ token, password, full_name: fullName || "", phone: phone || "" }),
  });
}

export async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;

  try {
    const tokens = await apiFetch<{ access: string }>("/api/v1/auth/refresh/", {
      method: "POST",
      body: JSON.stringify({ refresh }),
    });
    window.localStorage.setItem(ACCESS_TOKEN_KEY, tokens.access);
    return tokens.access;
  } catch {
    clearAuthTokens();
    return null;
  }
}

export async function logout(): Promise<void> {
  try {
    await apiFetch("/api/v1/auth/logout/", { method: "POST", token: getAccessToken() });
  } catch (error) {
    console.warn("Server-side logout failed, clearing local tokens:", error);
  } finally {
    clearAuthTokens();
  }
}

function tenantScopedOptions(options: RequestInit & { query?: Record<string, string | number | boolean | null | undefined> } = {}) {
  const tenantSlug = getSelectedTenantSlug();
  if (!tenantSlug) return options;
  const headers = new Headers(options.headers || {});
  if (!headers.has("X-Tenant-Slug")) headers.set("X-Tenant-Slug", tenantSlug);
  return { ...options, headers };
}

export async function authenticatedFetch<T>(
  path: string,
  options: RequestInit & { query?: Record<string, string | number | boolean | null | undefined> } = {},
): Promise<T> {
  const token = getAccessToken();
  const scopedOptions = tenantScopedOptions(options);
  try {
    return await apiFetch<T>(path, { ...scopedOptions, token });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      const refreshedToken = await refreshAccessToken();
      if (refreshedToken) {
        return apiFetch<T>(path, { ...scopedOptions, token: refreshedToken });
      }
      // Both tokens expired — redirect to login
      if (typeof window !== "undefined") {
        clearAuthTokens();
        window.location.href = "/auth/login";
      }
      throw error;
    }
    throw error;
  }
}

export async function fetchCurrentUser(): Promise<CurrentUser> {
  const token = getAccessToken();
  const tenantSlug = getSelectedTenantSlug();
  const now = Date.now();
  if (currentUserCache && currentUserCache.token === token && currentUserCache.tenantSlug === tenantSlug && now - currentUserCache.at < CURRENT_USER_CACHE_MS) {
    return currentUserCache.value;
  }
  const value = await authenticatedFetch<CurrentUser>("/api/v1/auth/me/");
  currentUserCache = { token, tenantSlug, at: now, value };
  return value;
}

export async function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  await authenticatedFetch<void>("/api/v1/auth/password-change/", {
    method: "POST",
    body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
  });
}

