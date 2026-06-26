"use client";

import Link from "next/link";
import { type FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import { fetchDocuments, type AdminFileAsset } from "../../../lib/document-admin";
import { hasPermission } from "../../../lib/permissions";
import {
  createContactDirectoryEntry,
  createNotice,
  createPublicPage,
  deleteContactDirectoryEntry,
  deleteNotice,
  deletePublicPage,
  fetchAdminContactDirectory,
  fetchAdminNotices,
  fetchAdminPublicPages,
  updateContactDirectoryEntry,
  updateNotice,
  updatePublicPage,
  type AdminContactDirectoryEntry,
  type AdminNotice,
  type AdminPublicPage,
  type ContactDirectoryPayload,
  type ContentStatus,
  type NoticePayload,
  type PublicPagePayload,
} from "../../../lib/public-content-admin";
import { StatusBadge } from "../../../components/StatusBadge";
import { EditorAlert, EditorValidationSummary, FieldError, confirmEditorAction, looksLikeEmail, looksLikeSlug, normalizeEditorError, type FieldIssue } from "../../../components/EditorFeedback";

type ActiveTab = "pages" | "notices" | "contact";

type Message = { type: "success" | "error"; text: string } | null;

const EMPTY_PAGE_FORM: PublicPagePayload = {
  slug: "",
  title: "",
  content_body: "",
  status: "draft",
  seo_title: "",
  seo_description: "",
};

const EMPTY_NOTICE_FORM: NoticePayload = {
  title: "",
  body: "",
  notice_type: "notice",
  status: "draft",
  expires_at: null,
  file_asset: null,
};

const EMPTY_CONTACT_FORM: ContactDirectoryPayload = {
  name: "",
  designation: "",
  department_name: "",
  phone: "",
  email: "",
  sequence: 0,
};

const NOTICE_TYPES = [
  { value: "notice", label: "Notice" },
  { value: "circular", label: "Circular" },
  { value: "announcement", label: "Announcement" },
  { value: "job_opening", label: "Job Opening" },
  { value: "tender", label: "Tender" },
  { value: "exam", label: "Exam" },
  { value: "admission", label: "Admission" },
  { value: "other", label: "Other" },
];

const STATUS_OPTIONS: Array<{ value: ContentStatus; label: string }> = [
  { value: "draft", label: "Draft" },
  { value: "published", label: "Published" },
  { value: "archived", label: "Archived" },
];

export function PublicContentClient() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("pages");
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [pages, setPages] = useState<AdminPublicPage[]>([]);
  const [notices, setNotices] = useState<AdminNotice[]>([]);
  const [contacts, setContacts] = useState<AdminContactDirectoryEntry[]>([]);
  const [documents, setDocuments] = useState<AdminFileAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);

  const [editingPageId, setEditingPageId] = useState<string | null>(null);
  const [pageForm, setPageForm] = useState<PublicPagePayload>(EMPTY_PAGE_FORM);

  const [editingNoticeId, setEditingNoticeId] = useState<string | null>(null);
  const [noticeForm, setNoticeForm] = useState<NoticePayload>(EMPTY_NOTICE_FORM);

  const [editingContactId, setEditingContactId] = useState<string | null>(null);
  const [contactForm, setContactForm] = useState<ContactDirectoryPayload>(EMPTY_CONTACT_FORM);

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;

  const canCreatePages = hasPermission(currentUser, "public_pages.create");
  const canEditPages = hasPermission(currentUser, "public_pages.edit");
  const canPublishPages = hasPermission(currentUser, "public_pages.publish");
  const canCreateNotices = hasPermission(currentUser, "notices.create");
  const canPublishNotices = hasPermission(currentUser, "notices.publish");
  const canManageContact = hasPermission(currentUser, "contact.manage_directory");

  const visiblePages = useMemo(
    () => [...pages].sort((a, b) => a.slug.localeCompare(b.slug)),
    [pages],
  );
  const visibleNotices = useMemo(
    () => [...notices].sort((a, b) => dateSortValue(b.published_at, b.created_at) - dateSortValue(a.published_at, a.created_at)),
    [notices],
  );
  const visibleContacts = useMemo(
    () => [...contacts].sort((a, b) => a.sequence - b.sequence || a.name.localeCompare(b.name)),
    [contacts],
  );

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setMessage(null);
      try {
        const [user, pageRows, noticeRows, contactRows, documentRows] = await Promise.all([
          fetchCurrentUser(),
          fetchAdminPublicPages(),
          fetchAdminNotices(),
          fetchAdminContactDirectory(),
          fetchDocuments({ limit: 200 }),
        ]);
        if (!mounted) return;
        setCurrentUser(user);
        setPages(pageRows);
        setNotices(noticeRows);
        setContacts(contactRows);
        setDocuments(documentRows);
      } catch (error) {
        if (!mounted) return;
        if (error instanceof ApiError && error.status === 401) {
          window.location.href = "/auth/login";
          return;
        }
        setMessage({ type: "error", text: errorMessage(error) });
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, []);

  function resetPageForm() {
    setEditingPageId(null);
    setPageForm(EMPTY_PAGE_FORM);
  }

  function resetNoticeForm() {
    setEditingNoticeId(null);
    setNoticeForm(EMPTY_NOTICE_FORM);
  }

  function resetContactForm() {
    setEditingContactId(null);
    setContactForm(EMPTY_CONTACT_FORM);
  }

  function editPage(page: AdminPublicPage) {
    setActiveTab("pages");
    setEditingPageId(page.id);
    setPageForm({
      slug: page.slug,
      title: page.title,
      content_body: page.content_body,
      status: normalizeStatus(page.status),
      seo_title: page.seo_title,
      seo_description: page.seo_description,
    });
    setMessage(null);
    setFieldIssues([]);
  }

  function editNotice(notice: AdminNotice) {
    setActiveTab("notices");
    setEditingNoticeId(notice.id);
    setNoticeForm({
      title: notice.title,
      body: notice.body,
      notice_type: notice.notice_type,
      status: normalizeStatus(notice.status),
      expires_at: toDatetimeLocal(notice.expires_at),
      file_asset: notice.file_asset,
      category: notice.category ?? null,
    });
    setMessage(null);
  }

  function editContact(entry: AdminContactDirectoryEntry) {
    setActiveTab("contact");
    setEditingContactId(entry.id);
    setContactForm({
      name: entry.name,
      designation: entry.designation,
      department_name: entry.department_name,
      phone: entry.phone,
      email: entry.email,
      sequence: entry.sequence,
    });
    setMessage(null);
    setFieldIssues([]);
  }

  function setValidationFailure(issues: FieldIssue[]) {
    setFieldIssues(issues);
    setMessage({ type: "error", text: "Fix the highlighted fields before saving." });
  }

  function validatePageForm(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!pageForm.slug.trim()) issues.push({ field: "page.slug", message: "Public page slug is required." });
    else if (!looksLikeSlug(pageForm.slug)) issues.push({ field: "page.slug", message: "Use a lowercase URL slug such as about-us or departments." });
    if (!pageForm.title.trim()) issues.push({ field: "page.title", message: "Public page title is required." });
    if (pageForm.status === "published" && !pageForm.content_body.trim()) issues.push({ field: "page.content_body", message: "Add page content before publishing." });
    if ((pageForm.seo_title ?? "").length > 70) issues.push({ field: "page.seo_title", message: "SEO title should stay within 70 characters." });
    if ((pageForm.seo_description ?? "").length > 170) issues.push({ field: "page.seo_description", message: "SEO description should stay within 170 characters." });
    return issues;
  }

  function validateNoticeForm(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!noticeForm.title.trim()) issues.push({ field: "notice.title", message: "Notice title is required." });
    if (noticeForm.status === "published" && !noticeForm.body.trim() && !noticeForm.file_asset) issues.push({ field: "notice.body", message: "Add notice text or attach a document before publishing." });
    if (noticeForm.expires_at && new Date(noticeForm.expires_at).toString() === "Invalid Date") issues.push({ field: "notice.expires_at", message: "Notice expiry date is invalid." });
    return issues;
  }

  function validateContactForm(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!contactForm.name.trim()) issues.push({ field: "contact.name", message: "Contact name or office name is required." });
    if (contactForm.email && !looksLikeEmail(contactForm.email)) issues.push({ field: "contact.email", message: "Enter a valid contact email address." });
    if (contactForm.sequence !== undefined && Number.isNaN(Number(contactForm.sequence))) issues.push({ field: "contact.sequence", message: "Sequence must be a number." });
    return issues;
  }

  function fieldError(field: string): string | undefined {
    return fieldIssues.find((issue) => issue.field === field)?.message;
  }

  async function handlePageSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canCreatePages && !editingPageId) {
      setMessage({ type: "error", text: "You do not have permission to create public pages." });
      return;
    }
    if (!canEditPages && editingPageId) {
      setMessage({ type: "error", text: "You do not have permission to edit public pages." });
      return;
    }
    if (pageForm.status === "published" && !canPublishPages) {
      setMessage({ type: "error", text: "You do not have permission to publish public pages." });
      return;
    }

    const issues = validatePageForm();
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    if (pageForm.status === "published" && !confirmEditorAction("Publish this public page now?")) return;

    setSaving(true);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload = cleanPagePayload(pageForm);
      const saved = editingPageId
        ? await updatePublicPage(editingPageId, payload)
        : await createPublicPage(payload);
      setPages((current) => upsertById(current, saved));
      resetPageForm();
      setMessage({ type: "success", text: `Public page ${editingPageId ? "updated" : "created"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleNoticeSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canCreateNotices && !editingNoticeId) {
      setMessage({ type: "error", text: "You do not have permission to create notices." });
      return;
    }
    if (noticeForm.status === "published" && !canPublishNotices) {
      setMessage({ type: "error", text: "You do not have permission to publish notices." });
      return;
    }

    const issues = validateNoticeForm();
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    if (noticeForm.status === "published" && !confirmEditorAction("Publish this notice now?")) return;

    setSaving(true);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload = cleanNoticePayload(noticeForm);
      const saved = editingNoticeId
        ? await updateNotice(editingNoticeId, payload)
        : await createNotice(payload);
      setNotices((current) => upsertById(current, saved));
      resetNoticeForm();
      setMessage({ type: "success", text: `Notice ${editingNoticeId ? "updated" : "created"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleContactSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canManageContact) {
      setMessage({ type: "error", text: "You do not have permission to manage the contact directory." });
      return;
    }

    const issues = validateContactForm();
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }

    setSaving(true);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload = cleanContactPayload(contactForm);
      const saved = editingContactId
        ? await updateContactDirectoryEntry(editingContactId, payload)
        : await createContactDirectoryEntry(payload);
      setContacts((current) => upsertById(current, saved));
      resetContactForm();
      setMessage({ type: "success", text: `Contact entry ${editingContactId ? "updated" : "created"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleDeletePage(page: AdminPublicPage) {
    if (!canEditPages) {
      setMessage({ type: "error", text: "You do not have permission to delete public pages." });
      return;
    }
    if (!confirmEditorAction(`Delete public page "${page.title}"?`)) return;
    setSaving(true);
    setMessage(null);
    try {
      await deletePublicPage(page.id);
      setPages((current) => current.filter((item) => item.id !== page.id));
      if (editingPageId === page.id) resetPageForm();
      setMessage({ type: "success", text: "Public page deleted." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteNotice(notice: AdminNotice) {
    if (!canPublishNotices) {
      setMessage({ type: "error", text: "You need notices.publish permission to delete notices." });
      return;
    }
    if (!confirmEditorAction(`Delete notice "${notice.title}"?`)) return;
    setSaving(true);
    setMessage(null);
    try {
      await deleteNotice(notice.id);
      setNotices((current) => current.filter((item) => item.id !== notice.id));
      if (editingNoticeId === notice.id) resetNoticeForm();
      setMessage({ type: "success", text: "Notice deleted." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteContact(entry: AdminContactDirectoryEntry) {
    if (!canManageContact) {
      setMessage({ type: "error", text: "You do not have permission to delete contact entries." });
      return;
    }
    if (!confirmEditorAction(`Delete contact entry "${entry.name}"?`)) return;
    setSaving(true);
    setMessage(null);
    try {
      await deleteContactDirectoryEntry(entry.id);
      setContacts((current) => current.filter((item) => item.id !== entry.id));
      if (editingContactId === entry.id) resetContactForm();
      setMessage({ type: "success", text: "Contact entry deleted." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading public content editor...</p>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Public website administration</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Pages, notices and contact directory</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-600">
            Manage institution-owned public website content for {tenant?.name ?? "the current institution"}. Published records are visible on the public HEI site and are indexed for public search where supported by the backend.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard">
            Dashboard
          </Link>
          {tenant ? (
            <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href={`/${tenant.slug}`}>
              Public site
            </Link>
          ) : null}
        </div>
      </header>

      <div className="mt-6 space-y-3">
        <EditorValidationSummary issues={fieldIssues} />
        {message ? <EditorAlert tone={message.type === "success" ? "success" : "error"}>{message.text}</EditorAlert> : null}
      </div>

      <section className="mt-6 grid gap-4 md:grid-cols-3">
        <MetricCard label="Public pages" value={String(pages.length)} helper={`${pages.filter((item) => item.status === "published").length} published`} />
        <MetricCard label="Notices" value={String(notices.length)} helper={`${notices.filter((item) => item.status === "published").length} published`} />
        <MetricCard label="Contact entries" value={String(contacts.length)} helper="Shown on public contact page" />
      </section>

      <nav className="mt-6 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-sm">
        <TabButton active={activeTab === "pages"} label="Public pages" onClick={() => setActiveTab("pages")} />
        <TabButton active={activeTab === "notices"} label="Notices" onClick={() => setActiveTab("notices")} />
        <TabButton active={activeTab === "contact"} label="Contact directory" onClick={() => setActiveTab("contact")} />
      </nav>

      {activeTab === "pages" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
          <EditorCard title={editingPageId ? "Edit public page" : "Create public page"} helper="Use stable slugs like about, administration, academics or contact. Publishing requires publication access.">
            <form className="space-y-4" onSubmit={handlePageSubmit}>
              <div className="grid gap-4 md:grid-cols-2">
                <TextInput label="Slug" value={pageForm.slug} onChange={(value) => setPageForm((current) => ({ ...current, slug: slugifyInput(value) }))} error={fieldError("page.slug")} required />
                <TextInput label="Title" value={pageForm.title} onChange={(value) => setPageForm((current) => ({ ...current, title: value }))} error={fieldError("page.title")} required />
              </div>
              <TextArea label="Content" value={pageForm.content_body} rows={10} onChange={(value) => setPageForm((current) => ({ ...current, content_body: value }))} error={fieldError("page.content_body")} />
              <div className="grid gap-4 md:grid-cols-2">
                <SelectInput label="Status" value={pageForm.status} options={STATUS_OPTIONS} onChange={(value) => setPageForm((current) => ({ ...current, status: value as ContentStatus }))} />
                <TextInput label="SEO title" value={pageForm.seo_title ?? ""} onChange={(value) => setPageForm((current) => ({ ...current, seo_title: value }))} error={fieldError("page.seo_title")} />
              </div>
              <TextArea label="SEO description" value={pageForm.seo_description ?? ""} rows={3} onChange={(value) => setPageForm((current) => ({ ...current, seo_description: value }))} error={fieldError("page.seo_description")} />
              <FormActions saving={saving} editing={Boolean(editingPageId)} onCancel={resetPageForm} />
            </form>
          </EditorCard>

          <ListCard title="Existing public pages" helper="Published pages are available to public viewers without login.">
            {visiblePages.length ? visiblePages.map((page) => (
              <RecordRow key={page.id} title={page.title} meta={`/${page.slug}`} status={page.status}>
                <button className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" onClick={() => editPage(page)} type="button">
                  Edit
                </button>
                <button className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50" onClick={() => handleDeletePage(page)} type="button">
                  Delete
                </button>
              </RecordRow>
            )) : <EmptyState text="No public pages found." />}
          </ListCard>
        </section>
      ) : null}

      {activeTab === "notices" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
          <EditorCard title={editingNoticeId ? "Edit notice" : "Create notice"} helper="Use notices for circulars, announcements, jobs, admission notices, exam updates and public information corner content.">
            <form className="space-y-4" onSubmit={handleNoticeSubmit}>
              <TextInput label="Title" value={noticeForm.title} onChange={(value) => setNoticeForm((current) => ({ ...current, title: value }))} error={fieldError("notice.title")} required />
              <TextArea label="Body" value={noticeForm.body} rows={9} onChange={(value) => setNoticeForm((current) => ({ ...current, body: value }))} error={fieldError("notice.body")} />
              <div className="grid gap-4 md:grid-cols-3">
                <SelectInput label="Notice type" value={noticeForm.notice_type} options={NOTICE_TYPES} onChange={(value) => setNoticeForm((current) => ({ ...current, notice_type: value }))} />
                <SelectInput label="Status" value={noticeForm.status} options={STATUS_OPTIONS} onChange={(value) => setNoticeForm((current) => ({ ...current, status: value as ContentStatus }))} />
                <TextInput label="Expires at" type="datetime-local" value={noticeForm.expires_at ?? ""} onChange={(value) => setNoticeForm((current) => ({ ...current, expires_at: value || null }))} error={fieldError("notice.expires_at")} />
              </div>
              <label className="block">
                <span className="text-sm font-medium text-slate-700">Attachment from media library</span>
                <select
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                  value={noticeForm.file_asset ?? ""}
                  onChange={(event) => setNoticeForm((current) => ({ ...current, file_asset: event.target.value || null }))}
                >
                  <option value="">No attachment</option>
                  {documents.map((document) => (
                    <option key={document.id} value={document.id}>
                      {document.metadata?.title ? `${String(document.metadata.title)} · ` : ""}{document.original_filename} ({document.visibility})
                    </option>
                  ))}
                </select>
                <span className="mt-1 block text-xs text-slate-500">Upload files first in Media / Documents. Publishing a notice makes its attachment public.</span>
              </label>
              <div className="flex flex-wrap gap-2 text-xs">
                <Link className="rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/media">Open media hub</Link>
                <Link className="rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/documents">Upload document</Link>
              </div>
              <FormActions saving={saving} editing={Boolean(editingNoticeId)} onCancel={resetNoticeForm} />
            </form>
          </EditorCard>

          <ListCard title="Existing notices" helper="Expired published notices are hidden from the public notices endpoint.">
            {visibleNotices.length ? visibleNotices.map((notice) => (
              <RecordRow key={notice.id} title={notice.title} meta={`${labelForNoticeType(notice.notice_type)} · ${formatDate(notice.published_at ?? notice.created_at)}${notice.file_name ? ` · Attachment: ${notice.file_name}` : ""}`} status={notice.status}>
                <button className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" onClick={() => editNotice(notice)} type="button">
                  Edit
                </button>
                <button className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50" onClick={() => handleDeleteNotice(notice)} type="button">
                  Delete
                </button>
              </RecordRow>
            )) : <EmptyState text="No notices found." />}
          </ListCard>
        </section>
      ) : null}

      {activeTab === "contact" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
          <EditorCard title={editingContactId ? "Edit contact entry" : "Create contact entry"} helper="These entries are shown in the public Contact Us / telephone directory area.">
            <form className="space-y-4" onSubmit={handleContactSubmit}>
              <div className="grid gap-4 md:grid-cols-2">
                <TextInput label="Name" value={contactForm.name ?? ""} onChange={(value) => setContactForm((current) => ({ ...current, name: value }))} error={fieldError("contact.name")} required />
                <TextInput label="Designation" value={contactForm.designation ?? ""} onChange={(value) => setContactForm((current) => ({ ...current, designation: value }))} />
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <TextInput label="Department / office" value={contactForm.department_name ?? ""} onChange={(value) => setContactForm((current) => ({ ...current, department_name: value }))} />
                <TextInput label="Sequence" type="number" value={String(contactForm.sequence ?? 0)} onChange={(value) => setContactForm((current) => ({ ...current, sequence: Number(value || 0) }))} error={fieldError("contact.sequence")} />
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <TextInput label="Phone" value={contactForm.phone ?? ""} onChange={(value) => setContactForm((current) => ({ ...current, phone: value }))} />
                <TextInput label="Email" type="email" value={contactForm.email ?? ""} onChange={(value) => setContactForm((current) => ({ ...current, email: value }))} error={fieldError("contact.email")} />
              </div>
              <FormActions saving={saving} editing={Boolean(editingContactId)} onCancel={resetContactForm} />
            </form>
          </EditorCard>

          <ListCard title="Contact directory" helper="Keep sequence numbers stable for predictable public ordering.">
            {visibleContacts.length ? visibleContacts.map((entry) => (
              <RecordRow key={entry.id} title={entry.name} meta={`${entry.designation || "No designation"} · ${entry.department_name || "No office"}`} status={`#${entry.sequence}`}>
                <button className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" onClick={() => editContact(entry)} type="button">
                  Edit
                </button>
                <button className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50" onClick={() => handleDeleteContact(entry)} type="button">
                  Delete
                </button>
              </RecordRow>
            )) : <EmptyState text="No contact entries found." />}
          </ListCard>
        </section>
      ) : null}
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function TabButton({ active, label, onClick }: { active: boolean; label: string; onClick: () => void }) {
  return (
    <button
      className={`rounded-xl px-4 py-2 text-sm font-semibold ${active ? "bg-slate-950 text-white" : "text-slate-600 hover:bg-slate-100 hover:text-slate-950"}`}
      onClick={onClick}
      type="button"
    >
      {label}
    </button>
  );
}

function EditorCard({ title, helper, children }: { title: string; helper: string; children: ReactNode }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">{title}</h2>
      <p className="mt-1 text-sm text-slate-600">{helper}</p>
      <div className="mt-5">{children}</div>
    </div>
  );
}

function ListCard({ title, helper, children }: { title: string; helper: string; children: ReactNode }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">{title}</h2>
      <p className="mt-1 text-sm text-slate-600">{helper}</p>
      <div className="mt-5 space-y-3">{children}</div>
    </div>
  );
}

function RecordRow({
  title,
  meta,
  status,
  children,
}: {
  title: string;
  meta: string;
  status: string;
  children: ReactNode;
}) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <p className="font-semibold text-slate-950">{title}</p>
          <p className="mt-1 text-sm text-slate-500">{meta}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge value={status} />
          {children}
        </div>
      </div>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return <p className="rounded-2xl border border-dashed border-slate-300 p-5 text-sm text-slate-500">{text}</p>;
}

function TextInput({
  label,
  value,
  onChange,
  type = "text",
  required = false,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  required?: boolean;
  error?: string;
}) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <input
        className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
        required={required}
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <FieldError message={error} />
    </label>
  );
}

function TextArea({
  label,
  value,
  onChange,
  rows,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  rows: number;
  error?: string;
}) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <textarea
        className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
        rows={rows}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <FieldError message={error} />
    </label>
  );
}

function SelectInput({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: Array<{ value: string; label: string }>;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <select
        className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>{option.label}</option>
        ))}
      </select>
    </label>
  );
}

function FormActions({ saving, editing, onCancel }: { saving: boolean; editing: boolean; onCancel: () => void }) {
  return (
    <div className="flex flex-wrap gap-3 pt-2">
      <button
        className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
        disabled={saving}
        type="submit"
      >
        {saving ? "Saving..." : editing ? "Update" : "Create"}
      </button>
      {editing ? (
        <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={onCancel} type="button">
          Cancel edit
        </button>
      ) : null}
    </div>
  );
}

function cleanPagePayload(payload: PublicPagePayload): PublicPagePayload {
  return {
    slug: slugifyInput(payload.slug),
    title: payload.title.trim(),
    content_body: payload.content_body,
    status: payload.status,
    seo_title: payload.seo_title?.trim() ?? "",
    seo_description: payload.seo_description?.trim() ?? "",
  };
}

function cleanNoticePayload(payload: NoticePayload): NoticePayload {
  return {
    title: payload.title.trim(),
    body: payload.body,
    notice_type: payload.notice_type,
    status: payload.status,
    expires_at: fromDatetimeLocal(payload.expires_at ?? null),
    file_asset: payload.file_asset || null,
    category: payload.category || null,
  };
}

function cleanContactPayload(payload: ContactDirectoryPayload): ContactDirectoryPayload {
  return {
    name: payload.name.trim(),
    designation: payload.designation?.trim() ?? "",
    department_name: payload.department_name?.trim() ?? "",
    phone: payload.phone?.trim() ?? "",
    email: payload.email?.trim() ?? "",
    sequence: Number(payload.sequence ?? 0),
  };
}

function upsertById<T extends { id: string }>(items: T[], saved: T): T[] {
  const exists = items.some((item) => item.id === saved.id);
  if (exists) {
    return items.map((item) => item.id === saved.id ? saved : item);
  }
  return [saved, ...items];
}

function normalizeStatus(status: string): ContentStatus {
  if (status === "published" || status === "archived") return status;
  return "draft";
}

function slugifyInput(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9-]+/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^-|-$/g, "");
}

function dateSortValue(primary: string | null, fallback: string | null): number {
  const raw = primary ?? fallback;
  return raw ? new Date(raw).getTime() : 0;
}

function toDatetimeLocal(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  const offsetMs = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16);
}

function fromDatetimeLocal(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

function labelForNoticeType(value: string): string {
  return NOTICE_TYPES.find((item) => item.value === value)?.label ?? value;
}

function formatDate(value: string | null): string {
  if (!value) return "Not published";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return normalizeEditorError(error, "Something went wrong while talking to the local API.");
}
