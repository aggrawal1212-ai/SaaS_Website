import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface PaymentGatewayItem {
  code: string;
  name: string;
  is_active: boolean;
  adapter_available: boolean;
}

export interface PaymentSettingsItem {
  id: string;
  gateway_code: string;
  gateway_name: string;
  config: Record<string, unknown>;
  is_enabled: boolean;
}

export interface PaymentOrderItem {
  id: string;
  source_module: string;
  source_object_id: string;
  amount_paise: number;
  amount_rupees: number;
  currency: string;
  status: string;
  gateway_code: string;
  attempts: Array<{ id: string; gateway_order_id: string; gateway_payment_id: string; status: string }>;
  receipt: null | { id: string; receipt_number: string; issued_at: string };
  created_at: string;
}

export interface PaymentSummary {
  counts: Record<string, number>;
  amounts: Record<string, number>;
  status_counts: Record<string, number>;
  readiness_percentage: number;
  missing_steps: string[];
}

async function fetchList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export function fetchPaymentGateways(): Promise<PaymentGatewayItem[]> {
  return fetchList<PaymentGatewayItem>("/api/v1/payments/gateways/");
}

export function fetchPaymentSettings(): Promise<PaymentSettingsItem[]> {
  return authenticatedFetch<PaymentSettingsItem[]>("/api/v1/payments/settings/");
}

export function savePaymentSettings(payload: { gateway_code: string; config: Record<string, unknown>; is_enabled: boolean }): Promise<PaymentSettingsItem> {
  return authenticatedFetch<PaymentSettingsItem>("/api/v1/payments/settings/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchPaymentSummary(): Promise<PaymentSummary> {
  return authenticatedFetch<PaymentSummary>("/api/v1/payments/summary/");
}

export function fetchPaymentOrders(): Promise<PaymentOrderItem[]> {
  return fetchList<PaymentOrderItem>("/api/v1/payments/orders/");
}

export function simulateMockPayment(orderId: string, status: "paid" | "failed"): Promise<PaymentOrderItem> {
  return authenticatedFetch<PaymentOrderItem>(`/api/v1/payments/orders/${orderId}/simulate-mock/`, { method: "POST", body: JSON.stringify({ status }) });
}
