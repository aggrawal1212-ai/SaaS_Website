"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import { fetchDocuments, type AdminFileAsset } from "../../../lib/document-admin";
import {
  createWebsiteStructuredPage,
  fetchWebsiteStructuredPages,
  publishWebsiteStructuredPage,
  updateWebsiteStructuredPage,
  type WebsiteStructuredPage,
} from "../../../lib/website-admin";
import { StatusBadge } from "../../../components/StatusBadge";
import { EditorAlert, EditorValidationSummary, FieldError, confirmEditorAction, looksLikeEmail, normalizeEditorError, type FieldIssue } from "../../../components/EditorFeedback";

interface AdmissionsFormState {
  session: string;
  overview: string;
  admission_link: string;
  eligibility: string;
  process: string;
  prospectus: string;
  fee_structure: string;
  important_dates_text: string;
  links_text: string;
  contact_person: string;
  contact_email: string;
  contact_phone: string;
  office_hours: string;
}

type Message = { type: "success" | "error"; text: string } | null;

type RowRecord = Record<string, string>;

const EMPTY_FORM: AdmissionsFormState = {
  session: "",
  overview: "",
  admission_link: "",
  eligibility: "",
  process: "",
  prospectus: "",
  fee_structure: "",
  important_dates_text: "",
  links_text: "",
  contact_person: "",
  contact_email: "",
  contact_phone: "",
  office_hours: "",
};

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

function asString(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return "";
}

function asRows(value: unknown): RowRecord[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => {
      const record = asRecord(item);
      return Object.fromEntries(
        Object.entries(record).map(([key, entryValue]) => [key, asString(entryValue)]),
      ) as RowRecord;
    })
    .filter((item) => Object.values(item).some((value) => value.trim()));
}

function rowsToText(rows: RowRecord[], columns: string[]): string {
  return rows
    .map((row) => columns.map((column) => row[column] ?? "").join(" | ").replace(/(\s*\|\s*)+$/g, ""))
    .filter((line) => line.trim())
    .join("\n");
}

function textToRows(value: string, columns: string[]): RowRecord[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const parts = line.split("|").map((part) => part.trim());
      const row: RowRecord = {};
      columns.forEach((column, index) => {
        if (parts[index]) row[column] = parts[index];
      });
      return row;
    });
}

function documentUrl(asset: AdminFileAsset): string {
  return asset.url || asset.local_admin_url || "";
}

function documentTitle(asset: AdminFileAsset): string {
  const title = asString(asset.metadata?.title);
  return title || asset.original_filename;
}

function documentOptionValue(asset: AdminFileAsset): string {
  const url = documentUrl(asset);
  if (!url) return "";
  return JSON.stringify({ title: documentTitle(asset), url });
}

function parseDocumentValue(value: string): Record<string, string> | string {
  if (!value.trim()) return "";
  try {
    const parsed = JSON.parse(value) as unknown;
    const record = asRecord(parsed);
    if (record.url || record.public_url || record.file_url) {
      return {
        title: asString(record.title || record.name || record.original_filename) || "Document",
        url: asString(record.url || record.public_url || record.file_url),
      };
    }
  } catch {
    // Manual URL; fall through.
  }
  return value.trim();
}

function pageToForm(page: WebsiteStructuredPage | null): AdmissionsFormState {
  const content = asRecord(page?.structured_content);
  return {
    session: asString(content.session),
    overview: asString(content.overview || page?.content_body),
    admission_link: asString(content.admission_link || content.apply_url || content.portal_url),
    eligibility: asString(content.eligibility),
    process: asString(content.process),
    prospectus: content.prospectus ? JSON.stringify(content.prospectus, null, 0) : "",
    fee_structure: content.fee_structure ? JSON.stringify(content.fee_structure, null, 0) : "",
    important_dates_text: rowsToText(asRows(content.important_dates || content.dates), ["title", "date", "description"]),
    links_text: rowsToText(asRows(content.links || content.notice_links || content.help_links), ["label", "url", "description"]),
    contact_person: asString(content.contact_person),
    contact_email: asString(content.contact_email),
    contact_phone: asString(content.contact_phone),
    office_hours: asString(content.office_hours),
  };
}

function buildStructuredContent(form: AdmissionsFormState): Record<string, unknown> {
  return {
    session: form.session.trim(),
    overview: form.overview.trim(),
    admission_link: form.admission_link.trim(),
    eligibility: form.eligibility.trim(),
    process: form.process.trim(),
    prospectus: parseDocumentValue(form.prospectus),
    fee_structure: parseDocumentValue(form.fee_structure),
    important_dates: textToRows(form.important_dates_text, ["title", "date", "description"]),
    links: textToRows(form.links_text, ["label", "url", "description"]),
    contact_person: form.contact_person.trim(),
    contact_email: form.contact_email.trim(),
    contact_phone: form.contact_phone.trim(),
    office_hours: form.office_hours.trim(),
    scope_note: "Informational admissions page only; no applicant workflow, merit list, verification, payment or admission ERP is enabled.",
  };
}

function errorMessage(error: unknown): string {
  return normalizeEditorError(error, "Something went wrong.");
}

function looksLikeUrlOrPath(value: string): boolean {
  const trimmed = value.trim();
  if (!trimmed) return true;
  if (trimmed.startsWith("/")) return true;
  try {
    const url = new URL(trimmed);
    return url.protocol === "http:" || url.protocol === "https:" || url.protocol === "mailto:";
  } catch {
    return false;
  }
}

function validateDelimitedRows(value: string, columns: string[], field: string, label: string): FieldIssue[] {
  return value
    .split("\n")
    .map((line, index) => ({ line: line.trim(), index }))
    .filter((row) => row.line)
    .flatMap((row) => {
      const parts = row.line.split("|").map((part) => part.trim());
      if (parts.length > columns.length) {
        return [{ field, message: `${label} line ${row.index + 1} has too many columns.` }];
      }
      return [];
    });
}

function DateHelp() {
  return (
    <p className="mt-1 text-xs leading-5 text-slate-500">
      One item per line: <code>Application opens | 2026-07-01 | Online link active</code>
    </p>
  );
}

function LinkHelp() {
  return (
    <p className="mt-1 text-xs leading-5 text-slate-500">
      One item per line: <code>Admission notice | /demo/notices?notice_type=admission | Latest notices</code>
    </p>
  );
}

export function AdmissionsInformationClient() {
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [page, setPage] = useState<WebsiteStructuredPage | null>(null);
  const [documents, setDocuments] = useState<AdminFileAsset[]>([]);
  const [form, setForm] = useState<AdmissionsFormState>(EMPTY_FORM);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  const tenantSlug = tenant?.slug ?? "";
  const publicUrl = tenantSlug ? `/${tenantSlug}/pages/admissions` : "";
  const publicNoticeUrl = tenantSlug ? `/${tenantSlug}/notices?notice_type=admission` : "";
  const publicDocumentUrl = tenantSlug ? `/${tenantSlug}/documents` : "";

  const publicDocuments = useMemo(
    () => documents.filter((asset) => asset.visibility === "public" && documentUrl(asset)),
    [documents],
  );

  async function load() {
    setLoading(true);
    setMessage(null);
    try {
      const [user, pages, documentRows] = await Promise.all([
        fetchCurrentUser(),
        fetchWebsiteStructuredPages(),
        fetchDocuments({ limit: 200, visibility: "public" }),
      ]);
      const admissionsPage =
        pages.find((item) => item.slug === "admissions") ??
        pages.find((item) => item.page_type_key === "admission_page") ??
        null;
      setCurrentUser(user);
      setPage(admissionsPage);
      setDocuments(documentRows);
      setForm(pageToForm(admissionsPage));
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        window.location.href = "/auth/login";
        return;
      }
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  function update<K extends keyof AdmissionsFormState>(key: K, value: AdmissionsFormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function fieldError(field: string): string | undefined {
    return fieldIssues.find((issue) => issue.field === field)?.message;
  }

  function validateAdmissionsForm(status: string): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!form.session.trim()) issues.push({ field: "session", message: "Admission session is required." });
    if (!form.overview.trim()) issues.push({ field: "overview", message: "Admission overview is required." });
    if (form.admission_link && !looksLikeUrlOrPath(form.admission_link)) issues.push({ field: "admission_link", message: "Admission link must be a valid URL or public path." });
    if (form.contact_email && !looksLikeEmail(form.contact_email)) issues.push({ field: "contact_email", message: "Enter a valid admissions contact email address." });
    issues.push(...validateDelimitedRows(form.important_dates_text, ["title", "date", "description"], "important_dates_text", "Important dates"));
    issues.push(...validateDelimitedRows(form.links_text, ["label", "url", "description"], "links_text", "Notice/help links"));
    const badLinkLine = form.links_text
      .split("\n")
      .map((line, index) => ({ parts: line.split("|").map((part) => part.trim()), index }))
      .find((row) => row.parts[1] && !looksLikeUrlOrPath(row.parts[1]));
    if (badLinkLine) issues.push({ field: "links_text", message: `Notice/help links line ${badLinkLine.index + 1} has an invalid URL or path.` });
    if (status === "published" && !form.admission_link.trim() && !form.prospectus.trim() && !form.links_text.trim()) {
      issues.push({ field: "admission_link", message: "Add at least an admission link, brochure or notice/help link before publishing." });
    }
    return issues;
  }

  function setValidationFailure(issues: FieldIssue[]) {
    setFieldIssues(issues);
    setMessage({ type: "error", text: "Fix the highlighted fields before saving." });
  }

  function pagePayload(status = page?.status ?? "draft") {
    const structuredContent = buildStructuredContent(form);
    return {
      slug: "admissions",
      title: "Admissions",
      summary: form.overview.trim() || "Admission links, notices, brochures, dates and contact information.",
      page_type_key: "admission_page",
      content_body: form.overview.trim(),
      structured_content: structuredContent,
      layout: { template: "admission_page", scope: "information_only" },
      seo_title: "Admissions",
      seo_description: "Admission link, important dates, notices, brochure and contact information.",
      status,
    };
  }

  async function saveDraft(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    const issues = validateAdmissionsForm("draft");
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    setSaving(true);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload = pagePayload("draft");
      const saved = page
        ? await updateWebsiteStructuredPage(page.id, payload)
        : await createWebsiteStructuredPage(payload);
      setPage(saved);
      setForm(pageToForm(saved));
      setMessage({ type: "success", text: "Admissions information saved as draft." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function publish() {
    const issues = validateAdmissionsForm("published");
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    if (!confirmEditorAction("Save and publish the admissions information page now?")) return;
    setSaving(true);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload = pagePayload(page?.status ?? "draft");
      const saved = page
        ? await updateWebsiteStructuredPage(page.id, payload)
        : await createWebsiteStructuredPage(payload);
      const result = await publishWebsiteStructuredPage(saved.id, "Published admissions information page.");
      await load();
      setMessage({ type: "success", text: `Admissions information published at ${String(result.page.public_url ?? publicUrl)}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-8 text-slate-600 shadow-sm">
        Loading admissions information workspace...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-3xl bg-slate-950 p-6 text-white shadow-sm md:p-8">
        <p className="text-sm font-semibold uppercase tracking-[0.25em] text-amber-300">Website builder</p>
        <div className="mt-3 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Admissions information</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-300">
              Publish only public admission information: admission link, dates, notices, brochure/document links and contact details. This screen intentionally does not create application forms, merit lists, verification, payment collection or admission ERP workflows.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {publicUrl ? (
              <Link className="rounded-xl bg-white px-4 py-2 text-sm font-bold text-slate-950 hover:bg-slate-100" href={publicUrl} target="_blank">
                Public page
              </Link>
            ) : null}
            <Link className="rounded-xl border border-white/25 px-4 py-2 text-sm font-bold text-white hover:bg-white/10" href="/dashboard/public-content">
              Notices & contact
            </Link>
            <Link className="rounded-xl border border-white/25 px-4 py-2 text-sm font-bold text-white hover:bg-white/10" href="/dashboard/documents">
              Documents
            </Link>
          </div>
        </div>
      </section>

      <div className="space-y-3">
        <EditorValidationSummary issues={fieldIssues} />
        {message ? <EditorAlert tone={message.type === "success" ? "success" : "error"}>{message.text}</EditorAlert> : null}
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <form onSubmit={saveDraft} className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Public admissions page</h2>
              <p className="mt-1 text-sm text-slate-600">Slug is fixed as <code>admissions</code> for a predictable public URL.</p>
            </div>
            {page ? <StatusBadge status={page.status} /> : <StatusBadge status="not created" />}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Admission session</span>
              <input value={form.session} onChange={(event) => update("session", event.target.value)} placeholder="2026-27" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600" />
              <FieldError message={fieldError("session")} />
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Admission link / external portal</span>
              <input value={form.admission_link} onChange={(event) => update("admission_link", event.target.value)} placeholder="https://admission.example.ac.in or /admissions" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600" />
              <FieldError message={fieldError("admission_link")} />
            </label>
          </div>

          <label className="block">
            <span className="text-sm font-semibold text-slate-700">Admission notice / overview</span>
            <textarea value={form.overview} onChange={(event) => update("overview", event.target.value)} rows={4} placeholder="Write a short public message about admissions, application link, brochure and contact helpdesk." className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm leading-6 outline-none focus:border-blue-600" />
            <FieldError message={fieldError("overview")} />
          </label>

          <div className="grid gap-4 md:grid-cols-2">
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Prospectus / brochure document</span>
              <select value={form.prospectus} onChange={(event) => update("prospectus", event.target.value)} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600">
                <option value="">No document selected</option>
                {publicDocuments.map((asset) => {
                  const value = documentOptionValue(asset);
                  return value ? <option key={asset.id} value={value}>{documentTitle(asset)}</option> : null;
                })}
              </select>
              <p className="mt-1 text-xs text-slate-500">Upload brochure/prospectus from Documents first and mark it public.</p>
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Fee structure document</span>
              <select value={form.fee_structure} onChange={(event) => update("fee_structure", event.target.value)} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600">
                <option value="">No document selected</option>
                {publicDocuments.map((asset) => {
                  const value = documentOptionValue(asset);
                  return value ? <option key={asset.id} value={value}>{documentTitle(asset)}</option> : null;
                })}
              </select>
            </label>
          </div>

          <label className="block">
            <span className="text-sm font-semibold text-slate-700">Important dates</span>
            <textarea value={form.important_dates_text} onChange={(event) => update("important_dates_text", event.target.value)} rows={4} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm leading-6 outline-none focus:border-blue-600" />
            <FieldError message={fieldError("important_dates_text")} />
            <DateHelp />
          </label>

          <label className="block">
            <span className="text-sm font-semibold text-slate-700">Notice / help links</span>
            <textarea value={form.links_text} onChange={(event) => update("links_text", event.target.value)} rows={4} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm leading-6 outline-none focus:border-blue-600" />
            <FieldError message={fieldError("links_text")} />
            <LinkHelp />
          </label>

          <div className="grid gap-4 md:grid-cols-2">
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Eligibility / instructions</span>
              <textarea value={form.eligibility} onChange={(event) => update("eligibility", event.target.value)} rows={4} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm leading-6 outline-none focus:border-blue-600" />
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">How to apply / guidance</span>
              <textarea value={form.process} onChange={(event) => update("process", event.target.value)} rows={4} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm leading-6 outline-none focus:border-blue-600" />
            </label>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Contact person / office</span>
              <input value={form.contact_person} onChange={(event) => update("contact_person", event.target.value)} placeholder="Admission Cell / Helpdesk" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600" />
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Office hours</span>
              <input value={form.office_hours} onChange={(event) => update("office_hours", event.target.value)} placeholder="10:30 AM to 5:30 PM on working days" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600" />
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Contact email</span>
              <input value={form.contact_email} onChange={(event) => update("contact_email", event.target.value)} placeholder="admission@example.ac.in" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600" />
              <FieldError message={fieldError("contact_email")} />
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Contact phone</span>
              <input value={form.contact_phone} onChange={(event) => update("contact_phone", event.target.value)} placeholder="+91-0000000000" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600" />
            </label>
          </div>

          <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-5">
            <button type="submit" disabled={saving} className="rounded-xl bg-slate-950 px-5 py-3 text-sm font-bold text-white hover:bg-slate-800 disabled:opacity-60">
              {saving ? "Saving..." : "Save draft"}
            </button>
            <button type="button" disabled={saving} onClick={publish} className="rounded-xl bg-blue-700 px-5 py-3 text-sm font-bold text-white hover:bg-blue-800 disabled:opacity-60">
              Save and publish
            </button>
          </div>
        </form>

        <aside className="space-y-5">
          <div className="rounded-3xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900 shadow-sm">
            <h2 className="font-bold">Scope guard</h2>
            <p className="mt-2 leading-6">This page is deliberately limited to public information. Keep applicant registration, form submission, merit list, verification and payment outside this phase.</p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-bold text-slate-950">Useful links</h2>
            <div className="mt-4 grid gap-2 text-sm font-semibold">
              {publicNoticeUrl ? <Link className="rounded-xl border border-slate-200 px-4 py-2 text-slate-700 hover:bg-slate-50" href={publicNoticeUrl} target="_blank">Admission notices</Link> : null}
              {publicDocumentUrl ? <Link className="rounded-xl border border-slate-200 px-4 py-2 text-slate-700 hover:bg-slate-50" href={publicDocumentUrl} target="_blank">Public documents</Link> : null}
              <Link className="rounded-xl border border-slate-200 px-4 py-2 text-slate-700 hover:bg-slate-50" href="/dashboard/media">Media hub</Link>
              <Link className="rounded-xl border border-slate-200 px-4 py-2 text-slate-700 hover:bg-slate-50" href="/dashboard/website/pages">All public pages</Link>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
