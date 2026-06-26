import { authenticatedFetch } from "./auth";

export interface SupportTenantIdentity {
  id: string;
  slug: string;
  name: string;
  status: string;
  institution_type: string;
  primary_email: string;
  primary_phone: string;
  city: string;
  state: string;
}

export interface SupportUserSummary {
  id: string;
  email: string;
  full_name: string;
}

export interface SupportNote {
  id: string;
  tenant: SupportTenantIdentity | null;
  author: SupportUserSummary | null;
  note_type: string;
  priority: string;
  status: string;
  title: string;
  body: string;
  is_pinned: boolean;
  follow_up_at: string | null;
  closed_at: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface SupportAccessGrant {
  id: string;
  tenant: SupportTenantIdentity | null;
  requested_by: SupportUserSummary | null;
  approved_by: SupportUserSummary | null;
  revoked_by: SupportUserSummary | null;
  status: string;
  scope: string;
  reason: string;
  starts_at: string | null;
  expires_at: string | null;
  approved_at: string | null;
  revoked_at: string | null;
  last_used_at: string | null;
  is_currently_active: boolean;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface SupportTenantSummary {
  tenant: SupportTenantIdentity;
  health_status: "ready" | "warning" | "blocked" | string;
  health_score: number;
  blocker_count: number;
  warning_count: number;
  primary_domain: {
    domain: string;
    domain_type: string;
    is_primary: boolean;
    verification_status: string;
    ssl_status: string;
  } | null;
  admins: {
    active_memberships: number;
    active_admins: number;
    last_admin_login: string | null;
    recent_admins: Array<{ email: string; full_name: string; membership_type: string; last_login: string | null }>;
  };
  storage: {
    total_bytes: number;
    quota_bytes: number;
    usage_percent: number;
    file_count: number;
  };
  recent_errors: {
    open_events: number;
    open_critical: number;
    open_error: number;
  };
  support_notes: {
    total: number;
    open: number;
    critical_open: number;
    pinned: number;
  };
  support_access: {
    total: number;
    requested: number;
    approved: number;
    active_now: number;
  };
  last_checked_at: string;
}

export interface PlatformSupportOverview {
  summary: {
    tenant_count: number;
    ready: number;
    warning: number;
    blocked: number;
    open_support_notes: number;
    open_critical_notes: number;
  };
  tenants: SupportTenantSummary[];
  generated_at: string;
}

export interface PlatformSupportTenantDetail {
  tenant: SupportTenantIdentity;
  summary: SupportTenantSummary;
  health: Record<string, unknown>;
  recent_support_notes: SupportNote[];
  support_access_grants: SupportAccessGrant[];
  generated_at: string;
}

export interface SupportList<T> {
  count: number;
  results: T[];
}

export interface CreateSupportNotePayload {
  title: string;
  body?: string;
  note_type?: string;
  priority?: string;
  status?: string;
  is_pinned?: boolean;
  follow_up_at?: string | null;
  metadata?: Record<string, unknown>;
}

export interface CreateSupportAccessGrantPayload {
  reason: string;
  scope?: string;
  status?: string;
  duration_hours?: number;
  metadata?: Record<string, unknown>;
}

export async function fetchPlatformSupportOverview(limit = 50): Promise<PlatformSupportOverview> {
  return authenticatedFetch<PlatformSupportOverview>("/api/v1/platform/support/tenants/", {
    query: { limit },
  });
}

export async function fetchPlatformSupportTenantDetail(tenantSlug: string): Promise<PlatformSupportTenantDetail> {
  return authenticatedFetch<PlatformSupportTenantDetail>(`/api/v1/platform/support/tenants/${tenantSlug}/`);
}

export async function createSupportNote(tenantSlug: string, payload: CreateSupportNotePayload): Promise<SupportNote> {
  return authenticatedFetch<SupportNote>(`/api/v1/platform/support/tenants/${tenantSlug}/notes/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateSupportNote(noteId: string, payload: Partial<CreateSupportNotePayload>): Promise<SupportNote> {
  return authenticatedFetch<SupportNote>(`/api/v1/platform/support/notes/${noteId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function createSupportAccessGrant(tenantSlug: string, payload: CreateSupportAccessGrantPayload): Promise<SupportAccessGrant> {
  return authenticatedFetch<SupportAccessGrant>(`/api/v1/platform/support/tenants/${tenantSlug}/access-grants/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateSupportAccessGrant(grantId: string, payload: Partial<CreateSupportAccessGrantPayload>): Promise<SupportAccessGrant> {
  return authenticatedFetch<SupportAccessGrant>(`/api/v1/platform/support/access-grants/${grantId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
