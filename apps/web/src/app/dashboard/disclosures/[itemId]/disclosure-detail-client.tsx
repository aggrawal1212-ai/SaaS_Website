"use client";

import Link from "next/link";
import type { ChangeEvent, ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";

import { ApiError } from "../../../../lib/api-client";
import { fetchCurrentUser, logout, type CurrentUser } from "../../../../lib/auth";
import { uploadDocument, type FileAsset } from "../../../../lib/documents";
import {
  approveDisclosureItem,
  attachDisclosureDocument,
  fetchDisclosureItem,
  findWorkingVersion,
  markDisclosureNotApplicable,
  publishDisclosureItem,
  reopenDisclosureApplicable,
  requestDisclosureChanges,
  saveDisclosureDraft,
  submitDisclosureItem,
  type DisclosureItemDetail,
} from "../../../../lib/disclosures";
import { hasPermission } from "../../../../lib/permissions";
import { StatusBadge } from "../../../../components/StatusBadge";
import { EditorAlert, EditorValidationSummary, FieldError, confirmEditorAction, normalizeEditorError, type FieldIssue } from "../../../../components/EditorFeedback";

interface DisclosureDetailClientProps {
  itemId: string;
}

const emptyJsonObject = "{}";
const emptyJsonArray = "[]";

export function DisclosureDetailClient({ itemId }: DisclosureDetailClientProps) {
  const [item, setItem] = useState<DisclosureItemDetail | null>(null);
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [actionRunning, setActionRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);

  const [title, setTitle] = useState("");
  const [contentBody, setContentBody] = useState("");
  const [structuredDataJson, setStructuredDataJson] = useState(emptyJsonObject);
  const [externalLinksJson, setExternalLinksJson] = useState(emptyJsonArray);
  const [changeSummary, setChangeSummary] = useState("");
  const [reviewRemarks, setReviewRemarks] = useState("");
  const [notApplicableReason, setNotApplicableReason] = useState("");
  const [documentLabel, setDocumentLabel] = useState("");
  const [documentPrimary, setDocumentPrimary] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadedFile, setUploadedFile] = useState<FileAsset | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [user, detail] = await Promise.all([
        fetchCurrentUser(),
        fetchDisclosureItem(itemId),
      ]);
      setCurrentUser(user);
      setItem(detail);
      hydrateEditor(detail);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load this disclosure item.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [itemId]);

  function hydrateEditor(detail: DisclosureItemDetail) {
    const version = findWorkingVersion(detail);
    setTitle(version?.title || detail.title);
    setContentBody(version?.content_body || "");
    setStructuredDataJson(JSON.stringify(version?.structured_data ?? {}, null, 2));
    setExternalLinksJson(JSON.stringify(version?.external_links ?? [], null, 2));
    setChangeSummary(version?.change_summary || "");
    setReviewRemarks("");
    setNotApplicableReason(detail.not_applicable_reason || "");
    setDocumentLabel("");
    setDocumentPrimary(false);
    setSelectedFile(null);
    setUploadedFile(null);
  }

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  const canEdit = hasPermission(currentUser, "disclosures.edit");
  const canSubmit = hasPermission(currentUser, "disclosures.submit");
  const canReview = hasPermission(currentUser, "disclosures.approve") || hasPermission(currentUser, "disclosures.request_changes");
  const canApprove = hasPermission(currentUser, "disclosures.approve");
  const canPublish = hasPermission(currentUser, "disclosures.publish");
  const canMarkNa = hasPermission(currentUser, "disclosures.mark_not_applicable");
  const canUploadDocuments = hasPermission(currentUser, "documents.upload") && canEdit;

  const versionForDisplay = useMemo(() => item ? findWorkingVersion(item) : null, [item]);

  async function refreshAfterAction(message: string) {
    const detail = await fetchDisclosureItem(itemId);
    setItem(detail);
    hydrateEditor(detail);
    setSuccess(message);
  }

  function parseJsonObject(value: string, label: string): Record<string, unknown> {
    const parsed = JSON.parse(value || emptyJsonObject) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error(`${label} must be a JSON object.`);
    }
    return parsed as Record<string, unknown>;
  }

  function parseJsonArray(value: string, label: string): unknown[] {
    const parsed = JSON.parse(value || emptyJsonArray) as unknown;
    if (!Array.isArray(parsed)) {
      throw new Error(`${label} must be a JSON array.`);
    }
    return parsed;
  }

  function fieldError(field: string): string | undefined {
    return fieldIssues.find((issue) => issue.field === field)?.message;
  }

  function validateDraft(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!title.trim()) issues.push({ field: "title", message: "Public title is required." });
    if (!contentBody.trim() && item?.expected_content_type !== "document") issues.push({ field: "content_body", message: "Add public disclosure content before saving." });
    try { parseJsonObject(structuredDataJson, "Structured data"); } catch (err) { issues.push({ field: "structured_data", message: normalizeEditorError(err, "Structured data JSON is invalid.") }); }
    try { parseJsonArray(externalLinksJson, "External links"); } catch (err) { issues.push({ field: "external_links", message: normalizeEditorError(err, "External links JSON is invalid.") }); }
    return issues;
  }

  function setValidationFailure(issues: FieldIssue[]) {
    setFieldIssues(issues);
    setError("Fix the highlighted fields before continuing.");
    setSuccess(null);
  }

  async function handleSaveDraft() {
    const issues = validateDraft();
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    setSaving(true);
    setError(null);
    setSuccess(null);
    setFieldIssues([]);
    try {
      const structuredData = parseJsonObject(structuredDataJson, "Structured data");
      const externalLinks = parseJsonArray(externalLinksJson, "External links");
      await saveDisclosureDraft(itemId, {
        title,
        content_body: contentBody,
        structured_data: structuredData,
        external_links: externalLinks,
        change_summary: changeSummary,
      });
      await refreshAfterAction("Draft saved successfully.");
    } catch (err) {
      setError(extractClientError(err));
    } finally {
      setSaving(false);
    }
  }

  async function handleUploadAndAttachDocument() {
    if (!selectedFile) {
      setValidationFailure([{ field: "document_file", message: "Select a file before uploading." }]);
      return;
    }
    setActionRunning("upload-document");
    setError(null);
    setSuccess(null);
    if (documentLabel.length > 120) {
      setValidationFailure([{ field: "document_label", message: "Document label should stay within 120 characters." }]);
      return;
    }
    try {
      const asset = await uploadDocument(selectedFile);
      setUploadedFile(asset);
      await attachDisclosureDocument(itemId, {
        file_asset_id: asset.id,
        document_label: documentLabel || asset.original_filename,
        is_primary: documentPrimary,
      });
      await refreshAfterAction("Document uploaded and attached to the working draft.");
    } catch (err) {
      setError(extractClientError(err));
    } finally {
      setActionRunning(null);
    }
  }

  async function runAction(name: string, action: () => Promise<unknown>, successMessage: string) {
    setActionRunning(name);
    setError(null);
    setSuccess(null);
    setFieldIssues([]);
    try {
      await action();
      await refreshAfterAction(successMessage);
    } catch (err) {
      setError(extractClientError(err));
    } finally {
      setActionRunning(null);
    }
  }

  async function handleLogout() {
    await logout();
    window.location.href = "/auth/login";
  }

  if (loading) {
    return <PageFrame><NoticeCard title="Loading disclosure item" body="Reading item detail and version history." /></PageFrame>;
  }

  if (error && !item) {
    return <PageFrame><NoticeCard title="Could not load item" body={error} danger /></PageFrame>;
  }

  if (!item) {
    return <PageFrame><NoticeCard title="Disclosure item unavailable" body="The requested item could not be found for the current institution." danger /></PageFrame>;
  }

  return (
    <PageFrame currentUser={currentUser} onLogout={handleLogout} tenantSlug={tenant?.slug}>
      <div className="mb-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm lg:flex-row lg:items-start lg:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">{item.code} · {item.section}</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{item.title}</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
            Expected content type: {item.expected_content_type.replaceAll("_", " ")}. Current workflow status is shown below.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <StatusBadge value={item.status} />
            <StatusBadge value={item.applicability_status} />
          </div>
        </div>
        <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href="/dashboard/disclosures">
          Back to disclosures
        </Link>
      </div>

      <div className="mb-4 space-y-3">
        <EditorValidationSummary issues={fieldIssues} />
        {success ? <EditorAlert tone="success">{success}</EditorAlert> : null}
        {error ? <EditorAlert tone="error">{error}</EditorAlert> : null}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.25fr_0.75fr]">
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">Draft editor</h2>
              <p className="mt-1 text-sm text-slate-600">Save a working draft before submitting it for review.</p>
            </div>
            {versionForDisplay ? <StatusBadge value={versionForDisplay.status} /> : null}
          </div>

          <div className="mt-6 space-y-5">
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Public title</span>
              <input
                className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                disabled={!canEdit}
              />
              <FieldError message={fieldError("title")} />
            </label>
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Content body</span>
              <textarea
                className="mt-2 min-h-56 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm leading-7 outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                value={contentBody}
                onChange={(event) => setContentBody(event.target.value)}
                disabled={!canEdit}
              />
              <FieldError message={fieldError("content_body")} />
            </label>
            <div className="grid gap-5 lg:grid-cols-2">
              <label className="block">
                <span className="text-sm font-medium text-slate-700">Structured data — Advanced Developer Format</span>
                <textarea
                  className="mt-2 min-h-40 w-full rounded-xl border border-slate-300 px-4 py-3 font-mono text-xs leading-6 outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                  value={structuredDataJson}
                  onChange={(event) => setStructuredDataJson(event.target.value)}
                  disabled={!canEdit}
                  spellCheck={false}
                />
                <FieldError message={fieldError("structured_data")} />
              </label>
              <label className="block">
                <span className="text-sm font-medium text-slate-700">External links — Advanced Developer Format</span>
                <textarea
                  className="mt-2 min-h-40 w-full rounded-xl border border-slate-300 px-4 py-3 font-mono text-xs leading-6 outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                  value={externalLinksJson}
                  onChange={(event) => setExternalLinksJson(event.target.value)}
                  disabled={!canEdit}
                  spellCheck={false}
                />
                <FieldError message={fieldError("external_links")} />
              </label>
            </div>
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Change summary</span>
              <input
                className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                value={changeSummary}
                onChange={(event) => setChangeSummary(event.target.value)}
                disabled={!canEdit}
                placeholder="Example: Updated annual report link and contact details"
              />
            </label>

            <div className="flex flex-wrap gap-3 border-t border-slate-200 pt-5">
              <button
                className="rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!canEdit || saving}
                onClick={handleSaveDraft}
              >
                {saving ? "Saving..." : "Save draft"}
              </button>
              <button
                className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!canSubmit || actionRunning === "submit"}
                onClick={() => { const issues = validateDraft(); if (issues.length) { setValidationFailure(issues); return; } void runAction("submit", () => submitDisclosureItem(itemId), "Draft submitted for review."); }}
              >
                Submit for review
              </button>
            </div>
          </div>
        </section>

        <aside className="space-y-6">
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Review actions</h2>
            <p className="mt-1 text-sm leading-6 text-slate-600">Use after a disclosure officer submits a draft.</p>
            <label className="mt-5 block">
              <span className="text-sm font-medium text-slate-700">Reviewer remarks</span>
              <textarea
                className="mt-2 min-h-24 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
                value={reviewRemarks}
                onChange={(event) => setReviewRemarks(event.target.value)}
                placeholder="Required only when requesting changes"
              />
              <FieldError message={fieldError("review_remarks")} />
            </label>
            <div className="mt-5 flex flex-wrap gap-3">
              <button
                className="rounded-xl border border-amber-300 px-4 py-2.5 text-sm font-semibold text-amber-800 hover:bg-amber-50 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!canReview || !hasPermission(currentUser, "disclosures.request_changes") || actionRunning === "request-changes"}
                onClick={() => { if (!reviewRemarks.trim()) { setValidationFailure([{ field: "review_remarks", message: "Reviewer remarks are required when requesting changes." }]); return; } void runAction("request-changes", () => requestDisclosureChanges(itemId, reviewRemarks), "Changes requested. The item is back with the author."); }}
              >
                Request changes
              </button>
              <button
                className="rounded-xl bg-green-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-green-800 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!canApprove || actionRunning === "approve"}
                onClick={() => { if (!confirmEditorAction("Approve this disclosure item?")) return; void runAction("approve", () => approveDisclosureItem(itemId), "Disclosure approved."); }}
              >
                Approve
              </button>
              <button
                className="rounded-xl bg-slate-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!canPublish || actionRunning === "publish"}
                onClick={() => { if (!confirmEditorAction("Publish this disclosure item to the public site?")) return; void runAction("publish", () => publishDisclosureItem(itemId), "Disclosure published to the public site."); }}
              >
                Publish
              </button>
            </div>
          </section>

          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Attach document</h2>
            <p className="mt-1 text-sm leading-6 text-slate-600">Uploaded files remain institution-private until the disclosure version is published.</p>
            <div className="mt-5 space-y-4">
              <input
                className="block w-full text-sm text-slate-700 file:mr-4 file:rounded-xl file:border-0 file:bg-slate-950 file:px-4 file:py-2.5 file:text-sm file:font-semibold file:text-white"
                type="file"
                disabled={!canUploadDocuments}
                onChange={(event: ChangeEvent<HTMLInputElement>) => setSelectedFile(event.target.files?.[0] ?? null)}
              />
              <FieldError message={fieldError("document_file")} />
              <input
                className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                value={documentLabel}
                onChange={(event) => setDocumentLabel(event.target.value)}
                disabled={!canUploadDocuments}
                placeholder="Document label, e.g. Annual Report 2024-25"
              />
              <FieldError message={fieldError("document_label")} />
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={documentPrimary}
                  disabled={!canUploadDocuments}
                  onChange={(event) => setDocumentPrimary(event.target.checked)}
                />
                Mark as primary document
              </label>
              <button
                className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!canUploadDocuments || !selectedFile || actionRunning === "upload-document"}
                onClick={handleUploadAndAttachDocument}
              >
                {actionRunning === "upload-document" ? "Uploading..." : "Upload and attach"}
              </button>
              {uploadedFile ? <p className="text-xs text-slate-500">Last uploaded: {uploadedFile.original_filename}</p> : null}
            </div>
          </section>

          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Not applicable</h2>
            <p className="mt-1 text-sm leading-6 text-slate-600">Use only where the UGC item genuinely does not apply to this institution.</p>
            <textarea
              className="mt-5 min-h-24 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
              value={notApplicableReason}
              onChange={(event) => setNotApplicableReason(event.target.value)}
              disabled={!item.allow_not_applicable || !canMarkNa}
              placeholder={item.allow_not_applicable ? "Reason is mandatory" : "This item cannot be marked Not Applicable"}
            />
            <FieldError message={fieldError("not_applicable_reason")} />
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!item.allow_not_applicable || !canMarkNa || actionRunning === "mark-na"}
                onClick={() => { if (!notApplicableReason.trim()) { setValidationFailure([{ field: "not_applicable_reason", message: "Reason is required before marking this item Not Applicable." }]); return; } if (!confirmEditorAction("Mark this disclosure item as Not Applicable?")) return; void runAction("mark-na", () => markDisclosureNotApplicable(itemId, notApplicableReason), "Item marked Not Applicable with reason."); }}
              >
                Mark Not Applicable
              </button>
              <button
                className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={item.applicability_status !== "not_applicable" || !canMarkNa || actionRunning === "reopen-applicable"}
                onClick={() => { if (!confirmEditorAction("Reopen this disclosure item as Applicable?")) return; void runAction("reopen-applicable", () => reopenDisclosureApplicable(itemId), "Item reopened as Applicable."); }}
              >
                Reopen as Applicable
              </button>
            </div>
          </section>

          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Version history</h2>
            <div className="mt-4 space-y-3">
              {item.versions.length ? item.versions.map((version) => (
                <div className="rounded-2xl border border-slate-200 p-4" key={version.id}>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium text-slate-900">Version {version.version_number}</p>
                      <p className="mt-1 text-xs text-slate-500">{version.title || item.title}</p>
                    </div>
                    <StatusBadge value={version.status} />
                  </div>
                  {version.published_at ? <p className="mt-2 text-xs text-slate-500">Published: {new Date(version.published_at).toLocaleString()}</p> : null}
                </div>
              )) : <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No versions yet. Save the first draft.</p>}
            </div>
          </section>
        </aside>
      </div>
    </PageFrame>
  );
}

function extractClientError(err: unknown): string {
  return normalizeEditorError(err, "The action could not be completed.");
}

function PageFrame({ children, currentUser, onLogout, tenantSlug }: { children: ReactNode; currentUser?: CurrentUser | null; onLogout?: () => void; tenantSlug?: string }) {
  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Disclosure item workflow</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">UGC item detail</h1>
          <p className="mt-2 text-sm text-slate-600">{currentUser ? `Signed in as ${currentUser.user.email}` : "Local dashboard"}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href="/dashboard/disclosures">Disclosures</Link>
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href="/dashboard/workflow">Approval queue</Link>
          {tenantSlug ? <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/${tenantSlug}`}>Public site</Link> : null}
          {onLogout ? <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" onClick={onLogout}>Logout</button> : null}
        </div>
      </header>
      {children}
    </main>
  );
}

function NoticeCard({ title, body, danger = false }: { title: string; body: string; danger?: boolean }) {
  return (
    <div className={`rounded-3xl border p-8 shadow-sm ${danger ? "border-red-200 bg-red-50 text-red-800" : "border-slate-200 bg-white text-slate-800"}`}>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-sm leading-6">{body}</p>
      <Link className="mt-5 inline-block rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white" href="/dashboard/disclosures">
        Back to disclosures
      </Link>
    </div>
  );
}
