import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface DisclosureVersion {
  id: string;
  version_number: number;
  title: string;
  content_body: string;
  structured_data: Record<string, unknown>;
  external_links: unknown[];
  status: string;
  submitted_at: string | null;
  approved_at: string | null;
  published_at: string | null;
  change_summary: string;
}

export interface DisclosureItem {
  id: string;
  code: string;
  title: string;
  section: string;
  status: string;
  applicability_status: string;
  not_applicable_reason: string;
  allow_not_applicable: boolean;
  expected_content_type: string;
  current_version: DisclosureVersion | null;
  has_draft?: boolean;
  has_submitted?: boolean;
  has_approved?: boolean;
  has_public_version?: boolean;
  last_reviewed_at: string | null;
  next_review_due_at: string | null;
}

export interface DisclosureItemDetail extends DisclosureItem {
  versions: DisclosureVersion[];
}

export interface DisclosureDraftPayload {
  title?: string;
  content_body?: string;
  structured_data?: Record<string, unknown>;
  external_links?: unknown[];
  change_summary?: string;
}

export interface DisclosureDocumentAttachPayload {
  file_asset_id: string;
  document_label?: string;
  is_primary?: boolean;
}

export async function fetchDisclosureItems(): Promise<DisclosureItem[]> {
  const payload = await authenticatedFetch<DisclosureItem[] | PaginatedResponse<DisclosureItem>>(
    "/api/v1/disclosures/items/",
  );
  return listResults(payload);
}

export function fetchDisclosureItem(itemId: string): Promise<DisclosureItemDetail> {
  return authenticatedFetch<DisclosureItemDetail>(`/api/v1/disclosures/items/${itemId}/`);
}

export function saveDisclosureDraft(
  itemId: string,
  payload: DisclosureDraftPayload,
): Promise<DisclosureVersion> {
  return authenticatedFetch<DisclosureVersion>(`/api/v1/disclosures/items/${itemId}/draft/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function attachDisclosureDocument(
  itemId: string,
  payload: DisclosureDocumentAttachPayload,
): Promise<{ id: string; document_label: string; is_primary: boolean; file_asset_id: string; version_id: string }> {
  return authenticatedFetch(`/api/v1/disclosures/items/${itemId}/draft/documents/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitDisclosureItem(itemId: string): Promise<DisclosureItem> {
  return authenticatedFetch<DisclosureItem>(`/api/v1/disclosures/items/${itemId}/submit/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function requestDisclosureChanges(itemId: string, remarks: string): Promise<DisclosureItem> {
  return authenticatedFetch<DisclosureItem>(`/api/v1/disclosures/items/${itemId}/request-changes/`, {
    method: "POST",
    body: JSON.stringify({ remarks }),
  });
}

export function approveDisclosureItem(itemId: string): Promise<DisclosureItem> {
  return authenticatedFetch<DisclosureItem>(`/api/v1/disclosures/items/${itemId}/approve/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function publishDisclosureItem(itemId: string): Promise<DisclosureItem> {
  return authenticatedFetch<DisclosureItem>(`/api/v1/disclosures/items/${itemId}/publish/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function markDisclosureNotApplicable(itemId: string, reason: string): Promise<DisclosureItem> {
  return authenticatedFetch<DisclosureItem>(`/api/v1/disclosures/items/${itemId}/mark-not-applicable/`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export function reopenDisclosureApplicable(itemId: string): Promise<DisclosureItem> {
  return authenticatedFetch<DisclosureItem>(`/api/v1/disclosures/items/${itemId}/reopen-applicable/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function findWorkingVersion(item: DisclosureItemDetail): DisclosureVersion | null {
  const draft = item.versions.find((version) => version.status === "draft");
  if (draft) return draft;
  const submitted = item.versions.find((version) => version.status === "submitted");
  if (submitted) return submitted;
  const approved = item.versions.find((version) => version.status === "approved");
  if (approved) return approved;
  return item.current_version ?? item.versions[0] ?? null;
}
