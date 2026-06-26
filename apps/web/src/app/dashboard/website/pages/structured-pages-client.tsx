"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../../components/StatusBadge";
import { MediaAssetPicker } from "../../../../components/MediaAssetPicker";
import { EditorAlert, EditorValidationSummary, FieldError, confirmEditorAction, hasValue, looksLikeSlug, normalizeEditorError, type FieldIssue } from "../../../../components/EditorFeedback";
import { ApiError } from "../../../../lib/api-client";
import { AcademicPageRenderer } from "../../../[tenantSlug]/pages/[slug]/academic-page-renderers";
import type { PublicStructuredPageDetail } from "../../../../lib/public-site";
import {
  createWebsiteStructuredPage,
  fetchWebsitePageTypes,
  fetchWebsiteStructuredPagePreview,
  fetchWebsiteStructuredPagePublishCheck,
  fetchWebsiteStructuredPages,
  publishWebsiteStructuredPage,
  runWebsitePageWorkflowAction,
  updateWebsiteStructuredPage,
  validateWebsiteStructuredPage,
  type WebsitePageType,
  type WebsitePageTypeField,
  type WebsiteStructuredPage,
  type WebsiteStructuredPagePreview,
  type WebsiteStructuredPagePublishCheck,
  type WebsiteStructuredPageReadiness,
} from "../../../../lib/website-admin";

interface PageFormState {
  id: string;
  slug: string;
  title: string;
  summary: string;
  page_type_key: string;
  content_body: string;
  structured_json: string;
  layout_json: string;
  seo_title: string;
  seo_description: string;
  status: string;
}

const emptyForm: PageFormState = {
  id: "",
  slug: "",
  title: "",
  summary: "",
  page_type_key: "generic_page",
  content_body: "",
  structured_json: "{}",
  layout_json: "{}",
  seo_title: "",
  seo_description: "",
  status: "draft",
};

const SAMPLE_VALUES: Record<string, unknown> = {
  overview: "Write a clear institutional overview here.",
  body: "Write page content here.",
  vision: "To become a learner-centred institution with academic excellence and social responsibility.",
  mission: "Provide inclusive, research-oriented, and skill-based higher education.",
  designation: "Vice-Chancellor / Principal / Registrar",
  message: "Write the authority message here.",
  portrait: "/media/sample-authority.jpg",
  department_code: "PHY",
  level: "UG",
  duration: "3 Years",
  eligibility: "Eligibility criteria as approved by the institution.",
  important_dates: [{ title: "Application opens", date: "2026-07-01" }],
  exam_overview: "Examination schedule, ordinance, results, and student instructions.",
  research_areas: [{ title: "Renewable Energy", description: "Research focus area." }],
  disclosure_body: "Upload and link the required statutory disclosure documents.",
  phone: "+91-0000000000",
  email: "office@example.ac.in",
  map_link: "https://maps.google.com/",
  attachment: "/documents/sample.pdf",
  policy_document: "/documents/policy.pdf",
  gallery_items: [{ title: "Campus view", image: "/media/campus.jpg" }],
  links: [{ label: "Apply / View Details", url: "/notices" }],
  documents: [{ title: "Document title", url: "/documents/file.pdf" }],
  members: [{ name: "Member Name", designation: "Convener" }],
  contact_person: "Office / Section In-charge",
  office_hours: "10:30 AM to 5:30 PM on working days",
};

function formatJson(value: unknown): string {
  return JSON.stringify(value ?? {}, null, 2);
}

function parseJsonObject(value: string, label: string): Record<string, unknown> {
  const parsed = JSON.parse(value || "{}");
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(`${label} must be a JSON object.`);
  }
  return parsed as Record<string, unknown>;
}

function tryParseJsonObject(value: string): Record<string, unknown> {
  try {
    return parseJsonObject(value, "Structured content");
  } catch {
    return {};
  }
}

function typeTone(typeKey: string): string {
  if (typeKey.includes("about")) return "from-blue-600 to-indigo-700";
  if (typeKey.includes("department") || typeKey.includes("program")) return "from-emerald-500 to-teal-700";
  if (typeKey.includes("admission") || typeKey.includes("exam")) return "from-amber-500 to-orange-600";
  if (typeKey.includes("contact")) return "from-fuchsia-500 to-rose-600";
  if (typeKey.includes("research") || typeKey.includes("innovation")) return "from-violet-600 to-purple-800";
  if (typeKey.includes("disclosure") || typeKey.includes("accreditation") || typeKey.includes("iqac")) return "from-cyan-600 to-blue-800";
  return "from-slate-700 to-slate-950";
}


function makeSlug(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 128);
}

function validatePageForm(form: PageFormState, selectedType: WebsitePageType | undefined, structuredContent: Record<string, unknown>): FieldIssue[] {
  const issues: FieldIssue[] = [];
  if (!form.title.trim()) issues.push({ field: "title", message: "Page title is required." });
  if (!form.slug.trim()) issues.push({ field: "slug", message: "Page URL slug is required." });
  else if (!looksLikeSlug(form.slug)) issues.push({ field: "slug", message: "Slug can use lowercase letters, numbers and hyphens only." });
  try {
    parseJsonObject(form.structured_json, "Structured content");
  } catch (error) {
    issues.push({ field: "structured_json", message: normalizeEditorError(error, "Structured content JSON is invalid.") });
  }
  try {
    parseJsonObject(form.layout_json, "Layout");
  } catch (error) {
    issues.push({ field: "layout_json", message: normalizeEditorError(error, "Layout JSON is invalid.") });
  }
  for (const field of selectedType?.fields ?? []) {
    if (field.required && !hasValue(structuredContent[field.field_key])) {
      issues.push({ field: field.field_key, message: `${field.label} is required for ${selectedType?.name ?? "this page type"}.` });
    }
  }
  if (form.seo_title.length > 70) issues.push({ field: "seo_title", message: "SEO title should be 70 characters or fewer." });
  if (form.seo_description.length > 170) issues.push({ field: "seo_description", message: "SEO description should be 170 characters or fewer." });
  return issues;
}

function issueFor(issues: FieldIssue[], field: string): string | undefined {
  return issues.find((issue) => issue.field === field)?.message;
}

function pageMatchesSearch(page: WebsiteStructuredPage, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return [page.title, page.slug, page.summary, page.page_type_key, page.content_body]
    .filter(Boolean)
    .some((value) => String(value).toLowerCase().includes(q));
}

function labelForStatus(status: string): string {
  return status.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function humanize(value: string): string {
  return value.replaceAll("_", " ").replaceAll("-", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function fieldValueToInputValue(value: unknown): string {
  if (value === undefined || value === null) return "";
  if (typeof value === "string" || typeof value === "number") return String(value);
  return JSON.stringify(value, null, 2);
}

function publishTone(check: WebsiteStructuredPagePublishCheck | null | undefined): string {
  if (!check) return "border-slate-200 bg-slate-50 text-slate-600";
  if (check.publish_ready) return "border-emerald-200 bg-emerald-50 text-emerald-800";
  return "border-red-200 bg-red-50 text-red-800";
}

function previewToPublicDetail(preview: WebsiteStructuredPagePreview): PublicStructuredPageDetail {
  return {
    tenant: preview.tenant,
    page: {
      id: preview.page.id,
      slug: preview.page.slug,
      title: preview.page.title,
      summary: preview.page.summary,
      content_body: preview.page.content_body,
      page_type_key: preview.page.page_type_key,
      structured_content: preview.page.structured_content ?? {},
      layout: preview.page.layout ?? {},
      status: preview.page.status,
      public_url: preview.page.public_url,
      seo_title: preview.page.seo_title,
      seo_description: preview.page.seo_description,
    },
    schema: {
      key: preview.schema.key,
      name: preview.schema.name,
      description: preview.schema.description,
      fields: preview.schema.fields.map((field) => ({
        field_key: field.field_key,
        label: field.label,
        field_type: field.field_type,
        required: field.required,
      })),
    },
    validation: preview.validation,
    rendered_blocks: preview.rendered_blocks,
  };
}

function sampleForField(field: WebsitePageTypeField): unknown {
  if (Object.prototype.hasOwnProperty.call(SAMPLE_VALUES, field.field_key)) return SAMPLE_VALUES[field.field_key];
  if (field.validation?.choices && Array.isArray(field.validation.choices) && field.validation.choices.length > 0) return field.validation.choices[0];
  if (field.field_type === "boolean") return true;
  if (field.field_type === "number") return 1;
  if (field.field_type === "date") return "2026-07-01";
  if (field.field_type === "datetime") return "2026-07-01T10:30";
  if (field.field_type === "repeater") return [{ title: field.label, description: "Add item details here." }];
  if (field.field_type === "json_limited") return { title: field.label, items: [] };
  if (field.field_type === "url") return "https://example.ac.in";
  if (field.field_type === "email") return "office@example.ac.in";
  if (field.field_type === "phone") return "+91-0000000000";
  return `Enter ${field.label.toLowerCase()}`;
}

function buildSampleStructuredContent(pageType: WebsitePageType | undefined): Record<string, unknown> {
  const sample: Record<string, unknown> = {};
  for (const field of pageType?.fields ?? []) {
    sample[field.field_key] = sampleForField(field);
  }
  return sample;
}


function isPageAssetField(field: WebsitePageTypeField): boolean {
  const key = field.field_key.toLowerCase();
  return key.includes("portrait") || key.includes("photo") || key.includes("image") || key.includes("attachment") || key.includes("document") || key.includes("gallery") || key.includes("policy") || key.includes("prospectus") || key.includes("syllabus");
}

function pageAssetTypesForField(field: WebsitePageTypeField): string[] {
  const key = field.field_key.toLowerCase();
  if (key.includes("portrait") || key.includes("photo")) return ["faculty_photo", "gallery_image"];
  if (key.includes("gallery") || key.includes("image")) return ["gallery_image", "hero_banner", "faculty_photo"];
  if (key.includes("prospectus")) return ["prospectus"];
  if (key.includes("syllabus")) return ["syllabus"];
  if (key.includes("policy")) return ["policy_document", "disclosure_document"];
  if (key.includes("attachment") || key.includes("document")) return ["disclosure_document", "policy_document", "prospectus", "syllabus", "academic_calendar", "exam_document", "notice_attachment"];
  return ["disclosure_document", "policy_document", "gallery_image"];
}

function defaultPageUploadType(field: WebsitePageTypeField): string {
  return pageAssetTypesForField(field)[0] || "disclosure_document";
}

function FieldEditor({
  field,
  value,
  error,
  onChange,
}: {
  field: WebsitePageTypeField;
  value: unknown;
  error?: string;
  onChange: (nextValue: unknown) => void;
}) {
  const choices = Array.isArray(field.validation?.choices) ? field.validation.choices.map(String) : [];
  const commonClass = `mt-1 w-full rounded-xl border px-3 py-2 text-sm focus:border-blue-400 focus:outline-none ${error ? "border-red-300 bg-red-50" : "border-slate-200"}`;

  let control = null;
  if (field.field_type === "boolean") {
    control = (
      <label className="mt-2 flex items-center gap-2 text-sm text-slate-700">
        <input type="checkbox" checked={Boolean(value)} onChange={(event) => onChange(event.target.checked)} />
        Enabled / Yes
      </label>
    );
  } else if (choices.length) {
    control = (
      <select value={fieldValueToInputValue(value)} onChange={(event) => onChange(event.target.value)} className={commonClass}>
        <option value="">Select</option>
        {choices.map((choice) => <option key={choice} value={choice}>{choice}</option>)}
      </select>
    );
  } else if (["long_text", "rich_text_limited"].includes(field.field_type)) {
    control = <textarea value={fieldValueToInputValue(value)} onChange={(event) => onChange(event.target.value)} rows={4} className={commonClass} />;
  } else if (isPageAssetField(field) && !["repeater", "json_limited"].includes(field.field_type)) {
    control = (
      <div className="mt-2 space-y-2">
        <input type="text" value={fieldValueToInputValue(value)} onChange={(event) => onChange(event.target.value)} className={commonClass} placeholder="Paste URL/path or choose from Media Library" />
        <MediaAssetPicker
          label={`Select ${field.label.toLowerCase()}`}
          value={fieldValueToInputValue(value)}
          valueMode="url"
          compact
          allowedAssetTypes={pageAssetTypesForField(field)}
          uploadAssetType={defaultPageUploadType(field)}
          helper="Pick a public media/file from Media Library. This keeps academic page media reusable and traceable."
          onChange={(nextValue) => onChange(nextValue)}
        />
      </div>
    );
  } else if (["repeater", "json_limited"].includes(field.field_type)) {
    control = (
      <textarea
        value={fieldValueToInputValue(value)}
        onChange={(event) => {
          try {
            onChange(JSON.parse(event.target.value || (field.field_type === "repeater" ? "[]" : "{}")));
          } catch {
            onChange(event.target.value);
          }
        }}
        rows={5}
        className={`${commonClass} font-mono text-xs`}
        placeholder={field.field_type === "repeater" ? '[{"title":"Item title","description":"Details"}]' : '{"key":"value"}'}
      />
    );
  } else {
    const inputType = field.field_type === "number" ? "number" : field.field_type === "date" ? "date" : field.field_type === "datetime" ? "datetime-local" : field.field_type === "email" ? "email" : field.field_type === "url" ? "url" : "text";
    control = <input type={inputType} value={fieldValueToInputValue(value)} onChange={(event) => onChange(field.field_type === "number" ? Number(event.target.value) : event.target.value)} className={commonClass} />;
  }

  return (
    <label className="block rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-medium text-slate-800">
      <span className="flex items-center justify-between gap-3">
        <span>{field.label}{field.required ? <span className="text-red-600"> *</span> : null}</span>
        <span className="rounded-full bg-white px-2 py-1 text-[11px] font-semibold text-slate-500 ring-1 ring-slate-200">{humanize(field.field_type)}</span>
      </span>
      {field.help_text ? <span className="mt-1 block text-xs font-normal leading-5 text-slate-500">{field.help_text}</span> : null}
      {control}
      <FieldError message={error} />
    </label>
  );
}

export function StructuredPagesClient() {
  const [pages, setPages] = useState<WebsiteStructuredPage[]>([]);
  const [pageTypes, setPageTypes] = useState<WebsitePageType[]>([]);
  const [form, setForm] = useState<PageFormState>(emptyForm);
  const [preview, setPreview] = useState<WebsiteStructuredPagePreview | null>(null);
  const [publishCheck, setPublishCheck] = useState<WebsiteStructuredPagePublishCheck | null>(null);
  const [validation, setValidation] = useState<WebsiteStructuredPageReadiness | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);
  const [pageSearch, setPageSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [typeFilter, setTypeFilter] = useState("all");
  const structuredContent = useMemo(() => tryParseJsonObject(form.structured_json), [form.structured_json]);

  const selectedType = useMemo(
    () => pageTypes.find((item) => item.key === form.page_type_key) ?? pageTypes[0],
    [form.page_type_key, pageTypes],
  );


  const filteredPages = useMemo(
    () => pages.filter((page) => {
      if (statusFilter !== "all" && page.status !== statusFilter) return false;
      if (typeFilter !== "all" && page.page_type_key !== typeFilter) return false;
      return pageMatchesSearch(page, pageSearch);
    }),
    [pages, pageSearch, statusFilter, typeFilter],
  );

  const pageCounts = useMemo(() => ({
    draft: pages.filter((page) => page.status === "draft").length,
    published: pages.filter((page) => page.status === "published").length,
    archived: pages.filter((page) => page.status === "archived").length,
  }), [pages]);

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [types, pageRows] = await Promise.all([fetchWebsitePageTypes(), fetchWebsiteStructuredPages()]);
      setPageTypes(types);
      setPages(pageRows);
      if (!form.id && types.length > 0) {
        setForm((current) => ({ ...current, page_type_key: current.page_type_key || types[0].key }));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load structured page builder data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function resetForm() {
    setForm({ ...emptyForm, page_type_key: pageTypes[0]?.key ?? "generic_page" });
    setPreview(null);
    setPublishCheck(null);
    setValidation(null);
    setMessage("");
    setError("");
    setFieldIssues([]);
  }

  function updateTitle(nextTitle: string) {
    setForm((current) => {
      const currentAutoSlug = makeSlug(current.title);
      const shouldRefreshSlug = !current.id && (!current.slug || current.slug === currentAutoSlug);
      return { ...current, title: nextTitle, slug: shouldRefreshSlug ? makeSlug(nextTitle) : current.slug };
    });
  }

  function editPage(page: WebsiteStructuredPage) {
    setForm({
      id: page.id,
      slug: page.slug,
      title: page.title,
      summary: page.summary,
      page_type_key: page.page_type_key,
      content_body: page.content_body,
      structured_json: formatJson(page.structured_content),
      layout_json: formatJson(page.layout),
      seo_title: page.seo_title,
      seo_description: page.seo_description,
      status: page.status,
    });
    setValidation(page.page_readiness);
    setPublishCheck(null);
    setPreview(null);
    setMessage("");
    setError("");
    setFieldIssues([]);
  }

  function updateStructuredField(fieldKey: string, value: unknown) {
    const next = { ...structuredContent, [fieldKey]: value };
    setForm({ ...form, structured_json: formatJson(next) });
  }

  function insertSampleContent() {
    const sample = buildSampleStructuredContent(selectedType);
    setForm({ ...form, structured_json: formatJson({ ...structuredContent, ...sample }) });
    setPreview(null);
    setPublishCheck(null);
    setValidation(null);
    setMessage("Sample fields inserted. Edit the visible fields and save the page.");
  }

  async function handleValidate() {
    const localIssues = validatePageForm(form, selectedType, structuredContent);
    setFieldIssues(localIssues);
    if (localIssues.length) {
      setError("Correct the highlighted page fields before validation.");
      setMessage("");
      return;
    }
    setError("");
    setMessage("");
    try {
      const structured_content = parseJsonObject(form.structured_json, "Structured content");
      const result = await validateWebsiteStructuredPage({
        page_type_key: form.page_type_key,
        structured_content,
        content_body: form.content_body,
      });
      setValidation(result);
      setMessage(result.publish_ready ? "Page is publish-ready." : "Page still needs required-field fixes.");
    } catch (err) {
      setError(normalizeEditorError(err, "Validation failed."));
    }
  }

  async function handleSave(statusOverride?: string) {
    const localIssues = validatePageForm(form, selectedType, structuredContent);
    setFieldIssues(localIssues);
    if (localIssues.length) {
      setError("Correct the highlighted page fields before saving.");
      setMessage("");
      return;
    }
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const payload = {
        slug: form.slug,
        title: form.title,
        summary: form.summary,
        page_type_key: form.page_type_key,
        content_body: form.content_body,
        structured_content: parseJsonObject(form.structured_json, "Structured content"),
        layout: parseJsonObject(form.layout_json, "Layout"),
        seo_title: form.seo_title,
        seo_description: form.seo_description,
        status: statusOverride ?? form.status,
      };
      const saved = form.id
        ? await updateWebsiteStructuredPage(form.id, payload)
        : await createWebsiteStructuredPage(payload);
      editPage(saved);
      await loadData();
      setFieldIssues([]);
      setMessage(statusOverride === "published" ? "Page published." : "Page saved.");
    } catch (err) {
      setError(normalizeEditorError(err, "Save failed."));
    } finally {
      setSaving(false);
    }
  }

  async function handleWorkflowSubmit() {
    if (!form.id) {
      setError("Save the page before submitting it for review.");
      return;
    }
    setSaving(true);
    setError("");
    setMessage("");
    try {
      await runWebsitePageWorkflowAction(form.id, "submit_for_review", "Submitted from structured page builder.");
      await loadData();
      setMessage("Page submitted for website review.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Workflow submission failed.");
    } finally {
      setSaving(false);
    }
  }

  async function handlePreview() {
    if (!form.id) {
      setError("Save the page before opening the rendered preview.");
      return;
    }
    setError("");
    try {
      const payload = await fetchWebsiteStructuredPagePreview(form.id);
      setPreview(payload);
      setPublishCheck(payload.publish_check ?? null);
      if (payload.publish_check?.readiness) setValidation(payload.publish_check.readiness);
    } catch (err) {
      setError(normalizeEditorError(err, "Preview failed."));
    }
  }

  async function handlePublishCheck() {
    if (!form.id) {
      setError("Save the page before validation.");
      return;
    }
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const check = await fetchWebsiteStructuredPagePublishCheck(form.id);
      setPublishCheck(check);
      setValidation(check.readiness);
      setMessage(check.publish_ready ? "This page can be published." : "This page is blocked. Fix the listed items before publishing.");
    } catch (err) {
      setError(normalizeEditorError(err, "Publish check failed."));
    } finally {
      setSaving(false);
    }
  }

  async function handleSafePublish() {
    if (!form.id) {
      setError("Save the page before publishing.");
      return;
    }
    if (!confirmEditorAction(`Publish page "${form.title || form.slug}" to the public website?`)) return;
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const result = await publishWebsiteStructuredPage(form.id, "Published from page builder after validation.");
      setPreview(result.preview);
      setPublishCheck(result.publish_check);
      await loadData();
      setForm((current) => ({ ...current, status: "published" }));
      setMessage("Page published.");
    } catch (err) {
      setError(normalizeEditorError(err, "Safe publish failed."));
      try {
        const check = await fetchWebsiteStructuredPagePublishCheck(form.id);
        setPublishCheck(check);
        setValidation(check.readiness);
      } catch {
        // The original API error is clearer for the user.
      }
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <div className="rounded-3xl bg-white p-8 text-sm text-slate-600 shadow-sm ring-1 ring-slate-200">Loading structured page builder…</div>;
  }

  return (
    <div className="space-y-8">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-indigo-950 to-blue-900 p-8 text-white shadow-2xl">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.3em] text-blue-200">Website Builder</p>
            <h1 className="mt-3 text-3xl font-bold md:text-4xl">Professional page builder</h1>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-blue-100">
              Choose a page type, fill the fields, preview, and publish.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/dashboard/website/features" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white transition hover:bg-white/10">
              Academic feature library
            </Link>
            <Link href="/dashboard/website" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white transition hover:bg-white/10">
              Back to website builder
            </Link>
          </div>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20 backdrop-blur">
            <p className="text-sm text-blue-100">Total pages</p>
            <p className="mt-2 text-3xl font-bold">{pages.length}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20 backdrop-blur">
            <p className="text-sm text-blue-100">Page types</p>
            <p className="mt-2 text-3xl font-bold">{pageTypes.length}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20 backdrop-blur">
            <p className="text-sm text-blue-100">Published</p>
            <p className="mt-2 text-3xl font-bold">{pages.filter((page) => page.status === "published").length}</p>
          </div>
        </div>
      </section>

      <EditorValidationSummary issues={fieldIssues} />
      {error ? <EditorAlert tone="error">{error}</EditorAlert> : null}
      {message ? <EditorAlert tone="success">{message}</EditorAlert> : null}

      <div className="grid gap-6 xl:grid-cols-[1.35fr_0.95fr]">
        <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Page editor</h2>
              <p className="mt-1 text-sm text-slate-500">Use coded academic templates. Master admins should not need to understand JSON for normal content creation.</p>
            </div>
            <button onClick={resetForm} className="rounded-full bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200">
              New page
            </button>
          </div>

          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">Title
              <input value={form.title} aria-invalid={Boolean(issueFor(fieldIssues, "title"))} onChange={(event) => updateTitle(event.target.value)} className={`mt-1 w-full rounded-xl border px-3 py-2 ${issueFor(fieldIssues, "title") ? "border-red-300 bg-red-50" : "border-slate-200"}`} placeholder="Example: About the Institution" />
              <FieldError message={issueFor(fieldIssues, "title")} />
            </label>
            <label className="text-sm font-medium text-slate-700">Slug
              <input value={form.slug} aria-invalid={Boolean(issueFor(fieldIssues, "slug"))} onChange={(event) => setForm({ ...form, slug: makeSlug(event.target.value) })} className={`mt-1 w-full rounded-xl border px-3 py-2 ${issueFor(fieldIssues, "slug") ? "border-red-300 bg-red-50" : "border-slate-200"}`} placeholder="about-the-institution" />
              <FieldError message={issueFor(fieldIssues, "slug")} />
            </label>
            <label className="text-sm font-medium text-slate-700">Page type
              <select
                value={form.page_type_key}
                onChange={(event) => {
                  setForm({ ...form, page_type_key: event.target.value, structured_json: "{}" });
                  setValidation(null);
                  setPublishCheck(null);
                  setPreview(null);
                }}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2"
              >
                {pageTypes.map((type) => <option key={type.key} value={type.key}>{type.name}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-slate-700">Status
              <select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2">
                <option value="draft">Draft</option>
                <option value="archived">Archived</option>
                {form.status === "published" ? <option value="published">Published</option> : null}
              </select>
            </label>
          </div>

          <label className="mt-4 block text-sm font-medium text-slate-700">Summary
            <textarea value={form.summary} onChange={(event) => setForm({ ...form, summary: event.target.value })} rows={2} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2" />
          </label>
          <label className="mt-4 block text-sm font-medium text-slate-700">Main body
            <textarea value={form.content_body} onChange={(event) => setForm({ ...form, content_body: event.target.value })} rows={5} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2" />
          </label>

          <div className="mt-6 rounded-3xl border border-blue-100 bg-blue-50/70 p-5">
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div>
                <h3 className="text-lg font-bold text-slate-950">Template fields</h3>
                <p className="mt-1 text-sm text-slate-600">These fields come from the selected page type.</p>
              </div>
              <button onClick={insertSampleContent} className="rounded-full bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Insert sample</button>
            </div>
            {selectedType?.fields?.length ? (
              <div className="mt-5 grid gap-4 lg:grid-cols-2">
                {selectedType.fields.map((field) => (
                  <FieldEditor key={field.field_key} field={field} value={structuredContent[field.field_key]} error={issueFor(fieldIssues, field.field_key)} onChange={(value) => updateStructuredField(field.field_key, value)} />
                ))}
              </div>
            ) : (
              <p className="mt-4 rounded-2xl border border-dashed border-blue-200 bg-white p-4 text-sm text-slate-500">This page type has no special fields. Use the main body, SEO fields, and optional advanced JSON.</p>
            )}
          </div>

          <details className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <summary className="cursor-pointer text-sm font-semibold text-slate-800">Advanced layout controls</summary>
            <p className="mt-2 text-xs leading-5 text-slate-500">Use only when advanced layout editing is needed.</p>
            <div className="mt-4 grid gap-4 lg:grid-cols-2">
              <label className="text-sm font-medium text-slate-700">Structured content JSON
                <textarea value={form.structured_json} aria-invalid={Boolean(issueFor(fieldIssues, "structured_json"))} onChange={(event) => setForm({ ...form, structured_json: event.target.value })} rows={10} className={`mt-1 w-full rounded-xl border px-3 py-2 font-mono text-xs ${issueFor(fieldIssues, "structured_json") ? "border-red-300 bg-red-50" : "border-slate-200"}`} />
                <FieldError message={issueFor(fieldIssues, "structured_json")} />
              </label>
              <label className="text-sm font-medium text-slate-700">Layout JSON
                <textarea value={form.layout_json} aria-invalid={Boolean(issueFor(fieldIssues, "layout_json"))} onChange={(event) => setForm({ ...form, layout_json: event.target.value })} rows={10} className={`mt-1 w-full rounded-xl border px-3 py-2 font-mono text-xs ${issueFor(fieldIssues, "layout_json") ? "border-red-300 bg-red-50" : "border-slate-200"}`} />
                <FieldError message={issueFor(fieldIssues, "layout_json")} />
              </label>
            </div>
          </details>

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">SEO title
              <input value={form.seo_title} aria-invalid={Boolean(issueFor(fieldIssues, "seo_title"))} onChange={(event) => setForm({ ...form, seo_title: event.target.value })} className={`mt-1 w-full rounded-xl border px-3 py-2 ${issueFor(fieldIssues, "seo_title") ? "border-red-300 bg-red-50" : "border-slate-200"}`} />
              <FieldError message={issueFor(fieldIssues, "seo_title")} />
              <span className="mt-1 block text-xs text-slate-500">{form.seo_title.length}/70 characters</span>
            </label>
            <label className="text-sm font-medium text-slate-700">SEO description
              <input value={form.seo_description} aria-invalid={Boolean(issueFor(fieldIssues, "seo_description"))} onChange={(event) => setForm({ ...form, seo_description: event.target.value })} className={`mt-1 w-full rounded-xl border px-3 py-2 ${issueFor(fieldIssues, "seo_description") ? "border-red-300 bg-red-50" : "border-slate-200"}`} />
              <FieldError message={issueFor(fieldIssues, "seo_description")} />
              <span className="mt-1 block text-xs text-slate-500">{form.seo_description.length}/170 characters</span>
            </label>
          </div>

          <div className="mt-6 flex flex-wrap gap-3">
            <button onClick={handleValidate} className="rounded-full border border-blue-200 px-5 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50">Validate</button>
            <button disabled={saving} onClick={() => void handleSave()} className="rounded-full bg-slate-950 px-5 py-2 text-sm font-semibold text-white disabled:opacity-60">Save page</button>
            <button disabled={saving || !form.id} onClick={() => void handleWorkflowSubmit()} className="rounded-full bg-blue-700 px-5 py-2 text-sm font-semibold text-white disabled:opacity-60">Submit for review</button>
            <button disabled={saving || !form.id} onClick={() => void handlePublishCheck()} className="rounded-full border border-emerald-200 px-5 py-2 text-sm font-semibold text-emerald-700 hover:bg-emerald-50 disabled:opacity-60">Validate for publish</button>
            <button disabled={saving || !form.id || publishCheck?.publish_ready === false} onClick={() => void handleSafePublish()} className="rounded-full bg-emerald-600 px-5 py-2 text-sm font-semibold text-white disabled:opacity-60">Publish</button>
            <button onClick={handlePreview} className="rounded-full bg-indigo-600 px-5 py-2 text-sm font-semibold text-white">Public-style preview</button>
          </div>
        </section>

        <aside className="space-y-6">
          <section className={`rounded-3xl bg-gradient-to-br ${typeTone(selectedType?.key ?? "generic")} p-6 text-white shadow-sm`}>
            <h2 className="text-xl font-bold">{selectedType?.name ?? "Page type"}</h2>
            <p className="mt-2 text-sm text-white/80">{selectedType?.description}</p>
            <div className="mt-5 space-y-3">
              {(selectedType?.fields ?? []).map((field) => (
                <div key={field.field_key} className="rounded-2xl bg-white/10 p-3 ring-1 ring-white/20">
                  <div className="flex items-center justify-between gap-3">
                    <p className="font-semibold">{field.label}</p>
                    <span className="rounded-full bg-white/15 px-2 py-1 text-xs">{humanize(field.field_type)}</span>
                  </div>
                  {field.required ? <p className="mt-1 text-xs text-amber-100">Required</p> : null}
                </div>
              ))}
            </div>
          </section>

          {publishCheck ? (
            <section className={`rounded-3xl border p-6 shadow-sm ${publishTone(publishCheck)}`}>
              <h2 className="text-lg font-bold">Publishing validation</h2>
              <p className="mt-1 text-sm">{publishCheck.publish_ready ? "This page is ready to publish." : "This page needs correction before publishing."}</p>
              {publishCheck.blocking_issues.length ? (
                <div className="mt-4 space-y-2">
                  {publishCheck.blocking_issues.map((issue) => (
                    <div key={issue.key} className="rounded-2xl bg-white/70 p-3 text-sm ring-1 ring-inset ring-current/10">
                      <p className="font-semibold">{issue.title}</p>
                      <p className="mt-1 opacity-80">{issue.detail}</p>
                    </div>
                  ))}
                </div>
              ) : null}
              {publishCheck.warnings.length ? <p className="mt-4 text-sm opacity-90">Warnings: {publishCheck.warnings.join(" ")}</p> : null}
            </section>
          ) : null}

          {validation ? (
            <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
              <h2 className="text-lg font-bold text-slate-950">Template validation</h2>
              <div className="mt-3"><StatusBadge value={validation.publish_ready ? "ready" : "needs fixes"} /></div>
              {validation.missing_required_fields.length ? <p className="mt-3 text-sm text-red-600">Missing: {validation.missing_required_fields.map((item) => item.label).join(", ")}</p> : null}
              {Object.keys(validation.field_errors).length ? <pre className="mt-3 overflow-auto rounded-xl bg-red-50 p-3 text-xs text-red-700">{formatJson(validation.field_errors)}</pre> : null}
              {validation.warnings.length ? <p className="mt-3 text-sm text-amber-700">{validation.warnings.join(" ")}</p> : null}
            </section>
          ) : null}

          {preview ? (
            <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
              <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                <div>
                  <h2 className="text-lg font-bold text-slate-950">Public-style preview</h2>
                  <p className="mt-1 text-sm text-slate-500">{preview.page.public_url}</p>
                  {preview.preview_mode?.note ? <p className="mt-1 text-xs text-amber-700">{preview.preview_mode.note}</p> : null}
                </div>
                <StatusBadge value={preview.publish_check?.publish_ready ? "publish ready" : "draft preview"} />
              </div>
              <div className="mt-5 rounded-3xl border border-slate-200 bg-slate-50 p-4">
                <div className="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                  <p className="text-xs font-semibold uppercase tracking-[0.25em] text-blue-700">{preview.schema.name}</p>
                  <h1 className="mt-2 text-3xl font-bold text-slate-950">{preview.page.title}</h1>
                  {preview.page.summary ? <p className="mt-3 text-base leading-7 text-slate-600">{preview.page.summary}</p> : null}
                </div>
                <div className="mt-5">
                  <AcademicPageRenderer detail={previewToPublicDetail(preview)} />
                </div>
              </div>
            </section>
          ) : null}
        </aside>
      </div>

      <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-950">Tenant pages</h2>
            <p className="mt-1 text-sm text-slate-500">Filter, edit, preview, and publish public information pages. Published pages are visible on the public website.</p>
          </div>
          <div className="grid gap-3 md:grid-cols-3">
            <input value={pageSearch} onChange={(event) => setPageSearch(event.target.value)} placeholder="Search pages" className="rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-xl border border-slate-200 px-3 py-2 text-sm">
              <option value="all">All statuses</option>
              <option value="draft">Draft ({pageCounts.draft})</option>
              <option value="published">Published ({pageCounts.published})</option>
              <option value="archived">Archived ({pageCounts.archived})</option>
            </select>
            <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)} className="rounded-xl border border-slate-200 px-3 py-2 text-sm">
              <option value="all">All page types</option>
              {pageTypes.map((type) => <option key={type.key} value={type.key}>{type.name}</option>)}
            </select>
          </div>
        </div>
        <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filteredPages.map((page) => (
            <button key={page.id} onClick={() => editPage(page)} className="rounded-2xl border border-slate-200 p-4 text-left transition hover:-translate-y-1 hover:border-blue-200 hover:shadow-lg">
              <div className="flex items-start justify-between gap-3">
                <h3 className="font-semibold text-slate-950">{page.title}</h3>
                <StatusBadge value={labelForStatus(page.status)} />
              </div>
              <p className="mt-2 text-sm text-slate-500">/{page.slug}</p>
              <p className="mt-3 line-clamp-2 text-sm text-slate-600">{page.summary || page.content_body || "No summary yet."}</p>
              <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">{page.page_type_key} · workflow: {page.workflow_state?.latest_status ?? "not submitted"}</p>
              {page.status === "published" ? <p className="mt-2 text-xs font-semibold text-blue-700">Public URL: {page.public_url}</p> : null}
            </button>
          ))}
        </div>
        {!filteredPages.length ? (
          <div className="mt-5 rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-600">
            No pages match the current filters. Create a new page or clear filters.
          </div>
        ) : null}
      </section>
    </div>
  );
}
