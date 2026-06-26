import { authenticatedFetch, getAccessToken, refreshAccessToken } from "./auth";
import type { Tenant } from "./tenant";
import type { TenantOnboardingHandoff, TenantOnboardingProfile, TenantOnboardingStep } from "./platform-admin";

export interface TenantWelcomeChecklistItem {
  key: string;
  title: string;
  category: string;
  status: "done" | "warning" | "blocked" | string;
  detail: string;
  action_url: string;
  required: boolean;
  owner_role: string;
}

export interface TenantHelpCard {
  key: string;
  title: string;
  audience: string;
  summary: string;
  action_label: string;
  action_url: string;
}

export interface StarterDataPackageManifest {
  package_key: string;
  tenant_slug: string;
  tenant_name: string;
  filename: string;
  files: Array<{ name: string; type: string; description: string }>;
  generated_at: string;
}

export interface TenantWelcomePackage {
  tenant: Tenant;
  profile: TenantOnboardingProfile;
  status: string;
  progress: number;
  required_progress: number;
  summary: {
    total_items: number;
    done: number;
    warnings: number;
    blockers: number;
    required_total: number;
    required_done: number;
  };
  checklist: TenantWelcomeChecklistItem[];
  help_cards: TenantHelpCard[];
  starter_data_package: StarterDataPackageManifest;
  handoff: TenantOnboardingHandoff;
  generated_at: string;
  snapshot_saved?: boolean;
}

export type { TenantOnboardingHandoff, TenantOnboardingProfile, TenantOnboardingStep };

export async function fetchTenantWelcomePackage(): Promise<TenantWelcomePackage> {
  return authenticatedFetch<TenantWelcomePackage>("/api/v1/onboarding/welcome/");
}

export async function saveTenantWelcomeSnapshot(): Promise<TenantWelcomePackage> {
  return authenticatedFetch<TenantWelcomePackage>("/api/v1/onboarding/welcome/snapshot/", {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function fetchTenantHandoffMarkdown(): Promise<string> {
  return authenticatedFetch<string>("/api/v1/onboarding/handoff-summary/export/");
}

export async function downloadTenantStarterDataPackage(filename = "starter_data_package.zip"): Promise<void> {
  await downloadAuthenticatedFile("/api/v1/onboarding/starter-data-package/", filename);
}

export async function downloadPlatformTenantStarterDataPackage(tenantSlug: string, filename = "starter_data_package.zip"): Promise<void> {
  await downloadAuthenticatedFile(`/api/v1/platform/tenants/${tenantSlug}/starter-data-package/`, filename);
}

export async function downloadPlatformTenantHandoffSummary(tenantSlug: string, filename = "handoff_summary.md"): Promise<void> {
  await downloadAuthenticatedFile(`/api/v1/platform/tenants/${tenantSlug}/onboarding/export/`, filename);
}

export async function downloadAuthenticatedFile(path: string, fallbackFilename: string): Promise<void> {
  const response = await fetchWithAuth(path);
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(body || `Download failed with status ${response.status}`);
  }
  const blob = await response.blob();
  const filename = filenameFromDisposition(response.headers.get("content-disposition")) || fallbackFilename;
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

async function fetchWithAuth(path: string): Promise<Response> {
  const token = getAccessToken();
  let response = await fetch(resolveApiUrl(path), { headers: authHeaders(token), cache: "no-store" });
  if (response.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) response = await fetch(resolveApiUrl(path), { headers: authHeaders(refreshed), cache: "no-store" });
  }
  return response;
}

function authHeaders(token: string | null): Headers {
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

function resolveApiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return path.startsWith("http") ? path : `${base}${path}`;
}

function filenameFromDisposition(disposition: string | null): string | null {
  if (!disposition) return null;
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  return match?.[1] ?? null;
}
