import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export type ContentStatus = "draft" | "published" | "archived";

export interface AdminPublicPage {
  id: string;
  slug: string;
  title: string;
  content_body: string;
  status: ContentStatus | string;
  seo_title: string;
  seo_description: string;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminNotice {
  id: string;
  title: string;
  body: string;
  notice_type: string;
  status: ContentStatus | string;
  published_at: string | null;
  expires_at: string | null;
  file_asset: string | null;
  file_name?: string;
  file_url?: string | null;
  category?: string | null;
  category_key?: string | null;
  category_name?: string | null;
  created_at: string;
}

export interface AdminContactDirectoryEntry {
  id: string;
  name: string;
  designation: string;
  department_name: string;
  phone: string;
  email: string;
  sequence: number;
}

export interface PublicPagePayload {
  slug: string;
  title: string;
  content_body: string;
  status: ContentStatus;
  seo_title?: string;
  seo_description?: string;
}

export interface NoticePayload {
  title: string;
  body: string;
  notice_type: string;
  status: ContentStatus;
  expires_at?: string | null;
  file_asset?: string | null;
  category?: string | null;
}

export interface ContactDirectoryPayload {
  name: string;
  designation?: string;
  department_name?: string;
  phone?: string;
  email?: string;
  sequence?: number;
}

async function fetchAdminList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export function fetchAdminPublicPages(): Promise<AdminPublicPage[]> {
  return fetchAdminList<AdminPublicPage>("/api/v1/public-pages/");
}

export function createPublicPage(payload: PublicPagePayload): Promise<AdminPublicPage> {
  return authenticatedFetch<AdminPublicPage>("/api/v1/public-pages/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updatePublicPage(pageId: string, payload: Partial<PublicPagePayload>): Promise<AdminPublicPage> {
  return authenticatedFetch<AdminPublicPage>(`/api/v1/public-pages/${pageId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deletePublicPage(pageId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/public-pages/${pageId}/`, { method: "DELETE" });
}

export function fetchAdminNotices(): Promise<AdminNotice[]> {
  return fetchAdminList<AdminNotice>("/api/v1/notices/");
}

export function createNotice(payload: NoticePayload): Promise<AdminNotice> {
  return authenticatedFetch<AdminNotice>("/api/v1/notices/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateNotice(noticeId: string, payload: Partial<NoticePayload>): Promise<AdminNotice> {
  return authenticatedFetch<AdminNotice>(`/api/v1/notices/${noticeId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteNotice(noticeId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/notices/${noticeId}/`, { method: "DELETE" });
}

export function fetchAdminContactDirectory(): Promise<AdminContactDirectoryEntry[]> {
  return fetchAdminList<AdminContactDirectoryEntry>("/api/v1/contact-directory/");
}

export function createContactDirectoryEntry(
  payload: ContactDirectoryPayload,
): Promise<AdminContactDirectoryEntry> {
  return authenticatedFetch<AdminContactDirectoryEntry>("/api/v1/contact-directory/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateContactDirectoryEntry(
  entryId: string,
  payload: Partial<ContactDirectoryPayload>,
): Promise<AdminContactDirectoryEntry> {
  return authenticatedFetch<AdminContactDirectoryEntry>(`/api/v1/contact-directory/${entryId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteContactDirectoryEntry(entryId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/contact-directory/${entryId}/`, { method: "DELETE" });
}
