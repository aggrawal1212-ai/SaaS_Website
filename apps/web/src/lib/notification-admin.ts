import { authenticatedFetch } from "./auth";
import type { PaginatedResponse, QueryParams } from "./api-client";

export interface NotificationItem {
  id: string;
  recipient_email: string;
  recipient_name: string;
  category: string;
  severity: string;
  status: string;
  title: string;
  message: string;
  action_url: string;
  source_type: string;
  source_id: string | null;
  metadata: Record<string, unknown>;
  due_at: string | null;
  read_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface NotificationSummary {
  total: number;
  unread: number;
  critical: number;
  warning: number;
  by_category: Record<string, number>;
}

export interface ReminderRunResult {
  scanned_items: number;
  recipient_count: number;
  created_count: number;
  existing_count: number;
}

export interface NotificationFilters extends QueryParams {
  status?: string;
  category?: string;
  severity?: string;
  page?: number;
}

export function fetchNotificationSummary(): Promise<NotificationSummary> {
  return authenticatedFetch<NotificationSummary>("/api/v1/notifications/summary/");
}

export function fetchNotifications(filters: NotificationFilters = {}): Promise<PaginatedResponse<NotificationItem>> {
  return authenticatedFetch<PaginatedResponse<NotificationItem>>("/api/v1/notifications/", { query: filters });
}

export function markNotificationRead(id: string): Promise<NotificationItem> {
  return authenticatedFetch<NotificationItem>(`/api/v1/notifications/${id}/read/`, { method: "POST" });
}

export function archiveNotification(id: string): Promise<NotificationItem> {
  return authenticatedFetch<NotificationItem>(`/api/v1/notifications/${id}/archive/`, { method: "POST" });
}

export function markAllNotificationsRead(): Promise<{ updated: number }> {
  return authenticatedFetch<{ updated: number }>("/api/v1/notifications/mark-all-read/", { method: "POST" });
}

export function generateDisclosureReviewReminders(windowDays = 14): Promise<ReminderRunResult> {
  return authenticatedFetch<ReminderRunResult>("/api/v1/notifications/generate-disclosure-review-reminders/", {
    method: "POST",
    body: JSON.stringify({ window_days: windowDays }),
  });
}
