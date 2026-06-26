import { authenticatedFetch } from "./auth";

export interface BillingTenantIdentity {
  id: string;
  slug: string;
  name: string;
  status: string;
  institution_type: string;
}

export interface SubscriptionPlanItem {
  id: string;
  code: string;
  name: string;
  description: string;
  status: string;
  tier_order: number;
  currency: string;
  monthly_price_paise: number;
  annual_price_paise: number;
  support_level: string;
  is_public: boolean;
  features: Record<string, unknown>;
  limits: Record<string, number | null>;
}

export interface TenantSubscriptionItem {
  id: string;
  plan: SubscriptionPlanItem;
  status: string;
  billing_cycle: string;
  starts_at: string | null;
  current_period_start: string | null;
  current_period_end: string | null;
  trial_ends_at: string | null;
  grace_ends_at: string | null;
  cancelled_at: string | null;
  suspension_reason: string;
  manual_billing_notes: string;
  created_at: string;
  updated_at: string;
}

export interface BillingLimitRow {
  key: string;
  label: string;
  unit: string;
  description: string;
  enforcement: string;
  used: number;
  limit: number | null;
  unlimited: boolean;
  usage_percent: number | null;
  status: "ok" | "near_limit" | "over_limit" | string;
}

export interface SubscriptionInvoiceItem {
  id: string;
  invoice_number: string;
  status: string;
  amount_paise: number;
  currency: string;
  issued_on: string | null;
  due_on: string | null;
  paid_at: string | null;
  notes: string;
  created_at: string;
}

export interface TenantBillingOverview {
  tenant: BillingTenantIdentity;
  status: string;
  subscription: TenantSubscriptionItem | null;
  latest_subscription: TenantSubscriptionItem | null;
  plan: SubscriptionPlanItem | null;
  limits: {
    usage: Record<string, number>;
    limits: BillingLimitRow[];
    blocked: string[];
    warnings: string[];
  };
  invoices: SubscriptionInvoiceItem[];
  invoice_summary: Record<string, number>;
  blockers: string[];
  warnings: string[];
  generated_at: string;
}

export interface PlatformBillingOverview {
  summary: Record<string, number>;
  tenants: TenantBillingOverview[];
  generated_at: string;
}

export async function fetchTenantBillingSummary(): Promise<TenantBillingOverview> {
  return authenticatedFetch<TenantBillingOverview>("/api/v1/billing/summary/");
}

export async function fetchSubscriptionPlans(includeArchived = false): Promise<SubscriptionPlanItem[]> {
  const payload = await authenticatedFetch<{ results: SubscriptionPlanItem[] }>("/api/v1/platform/billing/plans/", {
    query: { include_archived: includeArchived },
  });
  return payload.results;
}

export async function seedDefaultSubscriptionPlans(): Promise<{ created_or_updated: number; results: SubscriptionPlanItem[] }> {
  return authenticatedFetch<{ created_or_updated: number; results: SubscriptionPlanItem[] }>("/api/v1/platform/billing/plans/seed-defaults/", {
    method: "POST",
  });
}

export async function fetchPlatformBillingOverview(limit = 100): Promise<PlatformBillingOverview> {
  return authenticatedFetch<PlatformBillingOverview>("/api/v1/platform/billing/tenants/", { query: { limit } });
}

export async function fetchPlatformTenantBilling(tenantSlug: string): Promise<TenantBillingOverview> {
  return authenticatedFetch<TenantBillingOverview>(`/api/v1/platform/billing/tenants/${tenantSlug}/`);
}

export async function assignTenantSubscription(tenantSlug: string, payload: { plan_code: string; status?: string; billing_cycle?: string; manual_billing_notes?: string }): Promise<TenantBillingOverview> {
  return authenticatedFetch<TenantBillingOverview>(`/api/v1/platform/billing/tenants/${tenantSlug}/subscriptions/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function createSubscriptionInvoice(tenantSlug: string, payload: { invoice_number?: string; status?: string; amount_paise: number; due_on?: string; notes?: string }): Promise<SubscriptionInvoiceItem> {
  return authenticatedFetch<SubscriptionInvoiceItem>(`/api/v1/platform/billing/tenants/${tenantSlug}/invoices/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function upsertPlanLimitOverride(tenantSlug: string, payload: { limit_key: string; value: number | null; reason?: string }): Promise<TenantBillingOverview> {
  return authenticatedFetch<TenantBillingOverview>(`/api/v1/platform/billing/tenants/${tenantSlug}/limit-overrides/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function formatPaise(amountPaise: number, currency = "INR"): string {
  const value = (amountPaise || 0) / 100;
  if (currency === "INR") return `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
  return `${currency} ${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}
