"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../../../components/StatusBadge";
import { MediaAssetPicker } from "../../../../../components/MediaAssetPicker";
import { EditorAlert, EditorValidationSummary, FieldError, confirmEditorAction, looksLikeSlug, normalizeEditorError, type FieldIssue } from "../../../../../components/EditorFeedback";
import { ApiError } from "../../../../../lib/api-client";
import {
  createHomepageSection,
  deleteHomepageSection,
  fetchHomepageSectionEditorCatalog,
  fetchHomepageSections,
  fetchWebsiteHomepagePreview,
  reorderHomepageSections,
  updateHomepageSection,
  type HomepageEditorField,
  type HomepageSectionEditorCatalog,
  type HomepageSectionEditorDefinition,
  type WebsiteHomepageSection,
  type WebsiteHomepageVisualPreview,
} from "../../../../../lib/website-admin";

type ItemRecord = Record<string, string>;

const EMPTY_ITEM: ItemRecord = { title: "", label: "", value: "", summary: "", url: "", image_url: "", button_label: "", icon_key: "", date: "" };

function stringValue(value: unknown, fallback = ""): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

function slugify(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80) || "homepage-section";
}

function itemsFromSection(section: WebsiteHomepageSection, definition?: HomepageSectionEditorDefinition): ItemRecord[] {
  const key = definition?.content_collection_key || (section.section_type === "hero_slider" ? "slides" : section.section_type === "statistics" ? "stats" : "items");
  const raw = section.content?.[key];
  if (Array.isArray(raw)) {
    return raw
      .filter((item): item is Record<string, unknown> => typeof item === "object" && item !== null && !Array.isArray(item))
      .map((item) => Object.fromEntries(Object.entries(item).map(([k, v]) => [k, stringValue(v)])) as ItemRecord);
  }
  if (section.section_type === "custom_html_limited") {
    return [{ html: stringValue(section.content?.html) }];
  }
  return [];
}

function sourceQueryFromSection(section: WebsiteHomepageSection, definition?: HomepageSectionEditorDefinition): ItemRecord {
  const result: ItemRecord = {};
  for (const field of definition?.source_fields ?? []) {
    result[field.key] = stringValue(section.source_query?.[field.key], field.default !== undefined ? String(field.default) : "");
  }
  return result;
}

function buildSectionContent(section: WebsiteHomepageSection, definition: HomepageSectionEditorDefinition, items: ItemRecord[]): Record<string, unknown> {
  if (definition.editor_mode === "html") {
    return { html: items[0]?.html ?? stringValue(section.content?.html) };
  }
  if (definition.editor_mode === "source_limit") {
    return section.content || definition.sample_content || {};
  }
  const collectionKey = definition.content_collection_key || "items";
  const cleanedItems = items
    .map((item) => Object.fromEntries(Object.entries(item).filter(([, value]) => String(value ?? "").trim() !== "")))
    .filter((item) => Object.keys(item).length > 0);
  return { ...(section.content || {}), [collectionKey]: cleanedItems };
}

function buildSourceQuery(definition: HomepageSectionEditorDefinition, sourceQuery: ItemRecord): Record<string, unknown> {
  const result: Record<string, unknown> = { ...(definition.sample_source_query || {}) };
  for (const field of definition.source_fields ?? []) {
    const value = sourceQuery[field.key];
    if (field.field_type === "number") {
      const parsed = Number(value || field.default || 0);
      if (!Number.isNaN(parsed)) result[field.key] = parsed;
    } else if (value !== undefined && value !== null && String(value).trim() !== "") {
      result[field.key] = value;
    }
  }
  return result;
}

function emptyItemForDefinition(definition: HomepageSectionEditorDefinition): ItemRecord {
  const row: ItemRecord = {};
  for (const field of definition.fields ?? []) row[field.key] = "";
  if (!Object.keys(row).length && definition.editor_mode === "html") row.html = "";
  return { ...EMPTY_ITEM, ...row };
}

function sampleItemsForDefinition(definition: HomepageSectionEditorDefinition): ItemRecord[] {
  if (definition.editor_mode === "html") return [{ html: stringValue(definition.sample_content?.html, "<p>Write a short public note here.</p>") }];
  const key = definition.content_collection_key || "items";
  const raw = definition.sample_content?.[key];
  if (Array.isArray(raw)) {
    return raw
      .filter((item): item is Record<string, unknown> => typeof item === "object" && item !== null && !Array.isArray(item))
      .map((item) => ({ ...emptyItemForDefinition(definition), ...Object.fromEntries(Object.entries(item).map(([k, v]) => [k, stringValue(v)])) }));
  }
  return [emptyItemForDefinition(definition)];
}

function fieldInputType(field: HomepageEditorField): string {
  if (field.field_type === "number") return "number";
  if (field.field_type === "date") return "date";
  return "text";
}


function isAssetField(field: HomepageEditorField): boolean {
  const key = field.key.toLowerCase();
  return key.includes("image") || key.includes("banner") || key.includes("photo") || key.includes("document") || key.includes("attachment") || key.includes("file");
}

function assetTypesForField(field: HomepageEditorField, sectionType: string): string[] {
  const key = field.key.toLowerCase();
  if (key.includes("photo")) return ["faculty_photo", "gallery_image"];
  if (key.includes("document") || key.includes("attachment") || key.includes("file")) return ["prospectus", "syllabus", "academic_calendar", "exam_document", "disclosure_document", "policy_document", "notice_attachment"];
  if (sectionType === "hero_slider" || key.includes("banner")) return ["hero_banner", "gallery_image"];
  if (sectionType === "gallery_strip") return ["gallery_image", "hero_banner"];
  return ["gallery_image", "hero_banner", "faculty_photo"];
}

function defaultUploadTypeForField(field: HomepageEditorField, sectionType: string): string {
  return assetTypesForField(field, sectionType)[0] || "gallery_image";
}

function sourceTypeLabel(catalog: HomepageSectionEditorCatalog | null, key: string): string {
  return catalog?.source_types.find((source) => source.key === key)?.label ?? key.replaceAll("_", " ");
}

function SectionPreviewCard({ section, definition, items }: { section: WebsiteHomepageSection; definition?: HomepageSectionEditorDefinition; items: ItemRecord[] }) {
  const displayItems = definition?.editor_mode === "source_limit" ? [] : items.filter((item) => Object.values(item).some((value) => String(value).trim()));
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">Live mini preview</p>
          <h3 className="mt-1 text-lg font-semibold text-slate-950">{section.title || definition?.label || "Homepage section"}</h3>
          {section.subtitle ? <p className="mt-1 text-sm leading-6 text-slate-600">{section.subtitle}</p> : null}
        </div>
        <StatusBadge value={section.is_active ? "active" : "inactive"} />
      </div>
      {definition?.editor_mode === "html" ? (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700" dangerouslySetInnerHTML={{ __html: items[0]?.html || "<p>No HTML added yet.</p>" }} />
      ) : definition?.editor_mode === "source_limit" ? (
        <p className="mt-4 rounded-2xl border border-blue-100 bg-blue-50 p-4 text-sm leading-6 text-blue-900">This section is source-driven. It will pull public content automatically from {section.source_type.replaceAll("_", " ")}.</p>
      ) : displayItems.length ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {displayItems.slice(0, 4).map((item, index) => (
            <div key={`${item.title || item.label || item.value || "item"}-${index}`} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              {item.value ? <p className="text-2xl font-bold text-slate-950">{item.value}</p> : null}
              <p className="font-semibold text-slate-900">{item.title || item.label || `Item ${index + 1}`}</p>
              {item.image_url ? <img src={item.image_url} alt={item.title || item.label || "Section asset"} className="mt-3 h-24 w-full rounded-xl object-cover" /> : null}
              {item.summary ? <p className="mt-2 text-sm leading-6 text-slate-600">{item.summary}</p> : null}
              {item.url ? <p className="mt-2 truncate text-xs font-medium text-blue-700">{item.url}</p> : null}
            </div>
          ))}
        </div>
      ) : (
        <p className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-500">No preview items yet. Insert sample content or add your own entries.</p>
      )}
    </div>
  );
}

function SectionEditorCard({
  section,
  definition,
  catalog,
  onSaved,
  onDeleted,
}: {
  section: WebsiteHomepageSection;
  definition?: HomepageSectionEditorDefinition;
  catalog: HomepageSectionEditorCatalog | null;
  onSaved: (section: WebsiteHomepageSection) => void;
  onDeleted: (sectionId: string) => void;
}) {
  const [form, setForm] = useState(section);
  const [items, setItems] = useState<ItemRecord[]>(() => itemsFromSection(section, definition));
  const [sourceQuery, setSourceQuery] = useState<ItemRecord>(() => sourceQueryFromSection(section, definition));
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);

  useEffect(() => {
    setForm(section);
    setItems(itemsFromSection(section, definition));
    setSourceQuery(sourceQueryFromSection(section, definition));
  }, [section, definition]);

  const validation = form.validation || { errors: [], warnings: [] };
  const effectiveDefinition = definition;

  function fieldError(field: string): string | undefined {
    return fieldIssues.find((issue) => issue.field === field)?.message;
  }

  function validateSectionForm(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!form.title.trim()) issues.push({ field: "title", message: "Section title is required." });
    if (!form.section_key.trim()) issues.push({ field: "section_key", message: "Unique key is required." });
    else if (!looksLikeSlug(form.section_key)) issues.push({ field: "section_key", message: "Use a lowercase key such as campus-highlights." });
    if (Number.isNaN(Number(form.sequence))) issues.push({ field: "sequence", message: "Order must be a number." });
    if (effectiveDefinition?.editor_mode === "html" && !String(items[0]?.html ?? "").trim()) {
      issues.push({ field: "item.0.html", message: "Safe HTML content is required for this section." });
    }
    if (effectiveDefinition?.editor_mode !== "source_limit") {
      items.forEach((item, index) => {
        for (const field of itemFields) {
          if (field.required && !String(item[field.key] ?? "").trim()) {
            issues.push({ field: `item.${index}.${field.key}`, message: `${field.label} is required for item ${index + 1}.` });
          }
        }
      });
    }
    for (const field of effectiveDefinition?.source_fields ?? []) {
      if (field.required && !String(sourceQuery[field.key] ?? "").trim()) {
        issues.push({ field: `source.${field.key}`, message: `${field.label} is required.` });
      }
    }
    return issues;
  }

  function patchForm(payload: Partial<WebsiteHomepageSection>) {
    setForm((current) => ({ ...current, ...payload }));
  }

  function patchItem(index: number, key: string, value: string) {
    setItems((current) => current.map((item, itemIndex) => itemIndex === index ? { ...item, [key]: value } : item));
  }

  function insertSample() {
    if (!effectiveDefinition) return;
    setItems(sampleItemsForDefinition(effectiveDefinition));
    setSourceQuery(Object.fromEntries(Object.entries(effectiveDefinition.sample_source_query || {}).map(([key, value]) => [key, stringValue(value)])) as ItemRecord);
    patchForm({
      source_type: effectiveDefinition.default_source_type,
      layout: effectiveDefinition.sample_layout || {},
      style: effectiveDefinition.sample_style || {},
    });
  }

  async function saveSection() {
    if (!effectiveDefinition) return;
    const issues = validateSectionForm();
    if (issues.length) {
      setFieldIssues(issues);
      setError("Fix the highlighted fields before saving this homepage section.");
      setMessage(null);
      return;
    }
    setSaving(true);
    setError(null);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload: Partial<WebsiteHomepageSection> = {
        title: form.title,
        subtitle: form.subtitle,
        section_key: form.section_key,
        section_type: form.section_type,
        source_type: form.source_type || effectiveDefinition.default_source_type,
        source_query: buildSourceQuery(effectiveDefinition, sourceQuery),
        content: buildSectionContent(form, effectiveDefinition, items),
        layout: form.layout || {},
        style: form.style || {},
        sequence: Number(form.sequence || 0),
        is_active: Boolean(form.is_active),
      };
      const saved = await updateHomepageSection(form.id, payload);
      setForm(saved);
      setItems(itemsFromSection(saved, effectiveDefinition));
      onSaved(saved);
      setMessage("Section saved.");
    } catch (err) {
      setError(normalizeEditorError(err, "Could not save this homepage section."));
    } finally {
      setSaving(false);
    }
  }

  async function removeSection() {
    const confirmed = confirmEditorAction(`Delete homepage section "${form.title || form.section_key}"?`);
    if (!confirmed) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await deleteHomepageSection(form.id);
      onDeleted(form.id);
    } catch (err) {
      setError(normalizeEditorError(err, "Could not delete this homepage section."));
    } finally {
      setSaving(false);
    }
  }

  if (!effectiveDefinition) {
    return (
      <div className="rounded-3xl border border-amber-200 bg-amber-50 p-6 text-amber-900">
        <h2 className="font-semibold">Unknown section type</h2>
        <p className="mt-1 text-sm">This section uses {section.section_type}. Use the JSON editor until a form definition is added.</p>
      </div>
    );
  }

  const itemFields = effectiveDefinition.editor_mode === "html"
    ? [{ key: "html", label: "Safe HTML", field_type: "long_text", required: true }]
    : effectiveDefinition.fields;

  return (
    <article className="rounded-[2rem] border border-slate-200 bg-slate-50 p-5 shadow-sm">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-400">{effectiveDefinition.label}</p>
          <h2 className="mt-1 text-2xl font-bold text-slate-950">{form.title || form.section_key}</h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">{effectiveDefinition.description}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={insertSample} className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100">Insert sample</button>
          <button type="button" onClick={saveSection} disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{saving ? "Saving..." : "Save"}</button>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        <EditorValidationSummary issues={fieldIssues} />
        {message ? <EditorAlert tone="success">{message}</EditorAlert> : null}
        {error ? <EditorAlert tone="error">{error}</EditorAlert> : null}
        {validation.errors?.length ? <EditorAlert tone="error" title="Current backend validation errors"><ul className="mt-2 list-disc space-y-1 pl-5">{validation.errors.map((item) => <li key={item}>{item}</li>)}</ul></EditorAlert> : null}
        {validation.warnings?.length ? <EditorAlert tone="warning" title="Warnings"><ul className="mt-2 list-disc space-y-1 pl-5">{validation.warnings.map((item) => <li key={item}>{item}</li>)}</ul></EditorAlert> : null}
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-[1.05fr_0.95fr]">
        <div className="space-y-5">
          <section className="rounded-3xl border border-slate-200 bg-white p-5">
            <h3 className="text-lg font-semibold text-slate-950">Basic section details</h3>
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <label className="text-sm font-medium text-slate-700">Section title<input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={form.title || ""} onChange={(event) => patchForm({ title: event.target.value })} /><FieldError message={fieldError("title")} /></label>
              <label className="text-sm font-medium text-slate-700">Unique key<input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={form.section_key || ""} onChange={(event) => patchForm({ section_key: slugify(event.target.value) })} /><FieldError message={fieldError("section_key")} /></label>
              <label className="md:col-span-2 text-sm font-medium text-slate-700">Subtitle<textarea className="mt-1 min-h-20 w-full rounded-xl border border-slate-300 px-3 py-2" value={form.subtitle || ""} onChange={(event) => patchForm({ subtitle: event.target.value })} /></label>
              <label className="text-sm font-medium text-slate-700">Order<input type="number" className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={form.sequence ?? 0} onChange={(event) => patchForm({ sequence: Number(event.target.value) })} /><FieldError message={fieldError("sequence")} /></label>
              <label className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-medium text-slate-700"><input type="checkbox" checked={Boolean(form.is_active)} onChange={(event) => patchForm({ is_active: event.target.checked })} /> Show on public homepage</label>
            </div>
          </section>

          {effectiveDefinition.editor_mode === "source_limit" ? (
            <section className="rounded-3xl border border-slate-200 bg-white p-5">
              <h3 className="text-lg font-semibold text-slate-950">Automatic source settings</h3>
              <p className="mt-1 text-sm text-slate-600">This section fetches public records automatically. No JSON editing is required.</p>
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <label className="text-sm font-medium text-slate-700">Source type<select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={form.source_type} onChange={(event) => patchForm({ source_type: event.target.value })}>{catalog?.source_types.map((source) => <option key={source.key} value={source.key}>{source.label}</option>)}</select></label>
                {effectiveDefinition.source_fields.map((field) => (
                  <label key={field.key} className="text-sm font-medium text-slate-700">{field.label}<input type={fieldInputType(field)} min={field.minimum} max={field.maximum} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={sourceQuery[field.key] ?? ""} onChange={(event) => setSourceQuery((current) => ({ ...current, [field.key]: event.target.value }))} /><FieldError message={fieldError(`source.${field.key}`)} /></label>
                ))}
              </div>
              <p className="mt-4 rounded-2xl bg-blue-50 p-4 text-sm text-blue-900">Current source: {sourceTypeLabel(catalog, form.source_type)}. The actual public items appear when notices, documents, or gallery entries are published.</p>
            </section>
          ) : (
            <section className="rounded-3xl border border-slate-200 bg-white p-5">
              <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-slate-950">Content entries</h3>
                  <p className="mt-1 text-sm text-slate-600">Fill the fields below. The system will convert them into the correct structured format.</p>
                </div>
                {effectiveDefinition.editor_mode !== "html" ? <button type="button" className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700" onClick={() => setItems((current) => [...current, emptyItemForDefinition(effectiveDefinition)].slice(0, effectiveDefinition.max_items || 12))}>Add {effectiveDefinition.item_label.toLowerCase()}</button> : null}
              </div>
              <div className="mt-4 space-y-4">
                {(items.length ? items : [emptyItemForDefinition(effectiveDefinition)]).map((item, index) => (
                  <div key={index} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                    <div className="mb-3 flex items-center justify-between gap-3">
                      <p className="font-semibold text-slate-900">{effectiveDefinition.item_label} {effectiveDefinition.editor_mode === "html" ? "" : index + 1}</p>
                      {effectiveDefinition.editor_mode !== "html" ? <button type="button" className="text-sm font-semibold text-red-700" onClick={() => setItems((current) => current.filter((_, itemIndex) => itemIndex !== index))}>Remove</button> : null}
                    </div>
                    <div className="grid gap-3 md:grid-cols-2">
                      {itemFields.map((field) => (
                        <label key={field.key} className={`${field.field_type === "long_text" ? "md:col-span-2" : ""} text-sm font-medium text-slate-700`}>
                          {field.label}{field.required ? <span className="text-red-600"> *</span> : null}
                          {isAssetField(field) ? (
                            <div className="mt-2">
                              <MediaAssetPicker
                                label={`Select ${field.label.toLowerCase()}`}
                                value={item[field.key] ?? ""}
                                valueMode="url"
                                compact
                                allowedAssetTypes={assetTypesForField(field, form.section_type)}
                                uploadAssetType={defaultUploadTypeForField(field, form.section_type)}
                                helper="Pick from the central Media Library or upload a new public website asset."
                                onChange={(value) => patchItem(index, field.key, value)}
                              />
                            </div>
                          ) : field.field_type === "long_text" ? (
                            <textarea className="mt-1 min-h-24 w-full rounded-xl border border-slate-300 bg-white px-3 py-2" value={item[field.key] ?? ""} onChange={(event) => patchItem(index, field.key, event.target.value)} />
                          ) : (
                            <input type={fieldInputType(field)} className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2" value={item[field.key] ?? ""} onChange={(event) => patchItem(index, field.key, event.target.value)} />
                          )}
                          <FieldError message={fieldError(`item.${index}.${field.key}`)} />
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          <section className="rounded-3xl border border-slate-200 bg-white p-5">
            <button type="button" className="text-sm font-semibold text-slate-800" onClick={() => setShowAdvanced((value) => !value)}>{showAdvanced ? "Hide" : "Show"} advanced JSON and layout controls</button>
            {showAdvanced ? (
              <div className="mt-4 grid gap-4">
                <label className="text-sm font-medium text-slate-700">Content JSON<textarea className="mt-1 min-h-32 w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs" value={JSON.stringify(form.content || {}, null, 2)} onChange={(event) => { try { patchForm({ content: JSON.parse(event.target.value) }); } catch { /* keep text controlled by existing form only */ } }} /></label>
                <label className="text-sm font-medium text-slate-700">Layout JSON<textarea className="mt-1 min-h-24 w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs" value={JSON.stringify(form.layout || {}, null, 2)} onChange={(event) => { try { patchForm({ layout: JSON.parse(event.target.value) }); } catch { /* invalid until corrected */ } }} /></label>
                <label className="text-sm font-medium text-slate-700">Style JSON<textarea className="mt-1 min-h-24 w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs" value={JSON.stringify(form.style || {}, null, 2)} onChange={(event) => { try { patchForm({ style: JSON.parse(event.target.value) }); } catch { /* invalid until corrected */ } }} /></label>
              </div>
            ) : null}
          </section>

          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={saveSection} disabled={saving} className="rounded-xl bg-blue-700 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{saving ? "Saving..." : "Save section"}</button>
            <button type="button" onClick={removeSection} disabled={saving} className="rounded-xl border border-red-200 bg-white px-5 py-3 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:opacity-60">Delete section</button>
          </div>
        </div>

        <div className="space-y-5">
          <SectionPreviewCard section={form} definition={effectiveDefinition} items={items} />
          <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-lg font-semibold text-slate-950">Sample format</h3>
            <p className="mt-1 text-sm text-slate-600">Shown for clarity only. Normal users can fill the form; technical users may inspect the generated structure.</p>
            <pre className="mt-4 max-h-80 overflow-auto rounded-2xl bg-slate-950 p-4 text-xs text-slate-100">{JSON.stringify({ content: effectiveDefinition.sample_content, source_query: effectiveDefinition.sample_source_query, layout: effectiveDefinition.sample_layout }, null, 2)}</pre>
          </div>
        </div>
      </div>
    </article>
  );
}

function NewSectionPanel({ catalog, nextSequence, onCreated }: { catalog: HomepageSectionEditorCatalog; nextSequence: number; onCreated: (section: WebsiteHomepageSection) => void }) {
  const [typeKey, setTypeKey] = useState(catalog.sections[0]?.key ?? "hero_slider");
  const [title, setTitle] = useState(catalog.sections[0]?.label ?? "Homepage section");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);
  const definition = catalog.sections.find((item) => item.key === typeKey) ?? catalog.sections[0];

  useEffect(() => {
    const selected = catalog.sections.find((item) => item.key === typeKey);
    if (selected) setTitle(selected.label);
  }, [catalog.sections, typeKey]);

  async function createSection() {
    if (!definition) return;
    const issues: FieldIssue[] = [];
    if (!title.trim()) issues.push({ field: "new.title", message: "Section title is required." });
    if (issues.length) {
      setFieldIssues(issues);
      setError("Fix the highlighted fields before creating this section.");
      return;
    }
    setCreating(true);
    setError(null);
    setFieldIssues([]);
    try {
      const sectionKey = slugify(`${typeKey}-${title}-${Date.now().toString().slice(-5)}`);
      const created = await createHomepageSection({
        section_key: sectionKey,
        title,
        subtitle: definition.description,
        section_type: definition.key,
        source_type: definition.default_source_type,
        source_query: definition.sample_source_query || {},
        content: definition.sample_content || {},
        layout: definition.sample_layout || {},
        style: definition.sample_style || {},
        sequence: nextSequence,
        is_active: false,
      });
      onCreated(created);
    } catch (err) {
      setError(normalizeEditorError(err, "Could not create homepage section."));
    } finally {
      setCreating(false);
    }
  }

  return (
    <section className="rounded-[2rem] border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-blue-700">Add section</p>
          <h2 className="mt-1 text-2xl font-bold text-slate-950">Create a homepage block without JSON editing</h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">Choose a professional academic section type. A sample will be inserted automatically and can be edited through forms.</p>
        </div>
        <button type="button" disabled={creating || !definition} onClick={createSection} className="rounded-xl bg-blue-700 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{creating ? "Creating..." : "Create section"}</button>
      </div>
      <div className="mt-4 space-y-3"><EditorValidationSummary issues={fieldIssues} />{error ? <EditorAlert tone="error">{error}</EditorAlert> : null}</div>
      <div className="mt-5 grid gap-4 md:grid-cols-2">
        <label className="text-sm font-medium text-slate-700">Section type<select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={typeKey} onChange={(event) => setTypeKey(event.target.value)}>{catalog.sections.map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}</select></label>
        <label className="text-sm font-medium text-slate-700">Section title<input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={title} onChange={(event) => setTitle(event.target.value)} /><FieldError message={fieldIssues.find((issue) => issue.field === "new.title")?.message} /></label>
      </div>
      {definition ? <p className="mt-4 rounded-2xl bg-slate-50 p-4 text-sm leading-6 text-slate-700">{definition.description}</p> : null}
    </section>
  );
}

export function HomepageSectionEditorClient() {
  const [sections, setSections] = useState<WebsiteHomepageSection[]>([]);
  const [catalog, setCatalog] = useState<HomepageSectionEditorCatalog | null>(null);
  const [preview, setPreview] = useState<WebsiteHomepageVisualPreview | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingOrder, setSavingOrder] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [catalogPayload, sectionsPayload, previewPayload] = await Promise.all([
        fetchHomepageSectionEditorCatalog(),
        fetchHomepageSections(),
        fetchWebsiteHomepagePreview(true),
      ]);
      const sorted = [...sectionsPayload].sort((a, b) => a.sequence - b.sequence);
      setCatalog(catalogPayload);
      setSections(sorted);
      setPreview(previewPayload);
      setSelectedId((current) => current || sorted[0]?.id || null);
    } catch (err) {
      setError(normalizeEditorError(err, "Could not load homepage section editor."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, []);

  const definitions = useMemo(() => new Map((catalog?.sections ?? []).map((definition) => [definition.key, definition])), [catalog]);
  const selected = sections.find((section) => section.id === selectedId) ?? sections[0];
  const nextSequence = sections.length ? Math.max(...sections.map((section) => section.sequence || 0)) + 10 : 10;

  async function saveOrder(nextSections: WebsiteHomepageSection[]) {
    setSavingOrder(true);
    setError(null);
    try {
      const normalized = nextSections.map((section, index) => ({ ...section, sequence: (index + 1) * 10 }));
      await reorderHomepageSections(normalized.map((section) => ({ id: section.id, sequence: section.sequence, is_active: section.is_active })));
      setSections(normalized);
    } catch (err) {
      setError(normalizeEditorError(err, "Could not update section order."));
    } finally {
      setSavingOrder(false);
    }
  }

  function moveSection(sectionId: string, direction: -1 | 1) {
    const index = sections.findIndex((section) => section.id === sectionId);
    const nextIndex = index + direction;
    if (index < 0 || nextIndex < 0 || nextIndex >= sections.length) return;
    const copy = [...sections];
    const [item] = copy.splice(index, 1);
    copy.splice(nextIndex, 0, item);
    void saveOrder(copy);
  }

  function updateLocalSection(section: WebsiteHomepageSection) {
    setSections((current) => current.map((item) => item.id === section.id ? section : item).sort((a, b) => a.sequence - b.sequence));
  }

  if (loading && !catalog) {
    return <main className="mx-auto max-w-6xl px-6 py-8"><div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm"><p className="text-sm text-slate-600">Loading no-code homepage editor...</p></div></main>;
  }

  if (error && !catalog) {
    return <main className="mx-auto max-w-6xl px-6 py-8"><div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm"><h1 className="text-xl font-semibold">Homepage editor could not load</h1><p className="mt-2 text-sm">{error}</p><button className="mt-5 rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={() => void loadData()}>Retry</button></div></main>;
  }

  if (!catalog) return null;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-sm">
        <div className="bg-gradient-to-r from-slate-950 via-blue-800 to-indigo-700 px-6 py-7 text-white">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-blue-100">No-code homepage section editor</p>
              <h1 className="mt-1 text-3xl font-bold tracking-tight">Homepage section editor</h1>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-blue-50">Edit hero banners, messages, quick links, notices, documents, galleries and academic highlights.</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/dashboard/website/homepage" className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50">Homepage preview</Link>
              <Link href="/dashboard/website/setup" className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Setup wizard</Link>
              {preview?.public_preview_url ? <Link href={preview.public_preview_url} className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Open public site</Link> : null}
              <button className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={() => void loadData()}>Refresh</button>
            </div>
          </div>
        </div>
      </header>

      {error ? <p className="mt-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">{error}</p> : null}

      <section className="mt-6 grid gap-6 xl:grid-cols-[0.72fr_1.28fr]">
        <aside className="space-y-5">
          <NewSectionPanel catalog={catalog} nextSequence={nextSequence} onCreated={(section) => { setSections((current) => [...current, section].sort((a, b) => a.sequence - b.sequence)); setSelectedId(section.id); }} />
          <div className="rounded-[2rem] border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-xl font-semibold text-slate-950">Homepage order</h2>
                <p className="mt-1 text-sm text-slate-600">Select a section to edit. Move blocks up/down for public order.</p>
              </div>
              {savingOrder ? <span className="text-xs font-semibold text-blue-700">Saving order...</span> : null}
            </div>
            <div className="mt-4 space-y-3">
              {sections.map((section, index) => {
                const definition = definitions.get(section.section_type);
                return (
                  <button key={section.id} type="button" onClick={() => setSelectedId(section.id)} className={`w-full rounded-2xl border p-4 text-left transition ${selected?.id === section.id ? "border-blue-300 bg-blue-50" : "border-slate-200 bg-slate-50 hover:bg-white"}`}>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-semibold text-slate-950">{section.title || definition?.label || section.section_key}</p>
                        <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{definition?.label || section.section_type}</p>
                      </div>
                      <StatusBadge value={section.is_active ? "active" : "inactive"} />
                    </div>
                    <div className="mt-3 flex gap-2">
                      <span onClick={(event) => { event.stopPropagation(); moveSection(section.id, -1); }} className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700">Up</span>
                      <span onClick={(event) => { event.stopPropagation(); moveSection(section.id, 1); }} className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700">Down</span>
                    </div>
                    <p className="mt-2 text-xs text-slate-500">Position {index + 1}</p>
                  </button>
                );
              })}
              {!sections.length ? <p className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-500">No homepage sections yet. Create the first block above.</p> : null}
            </div>
          </div>
        </aside>

        <div>
          {selected ? (
            <SectionEditorCard
              section={selected}
              definition={definitions.get(selected.section_type)}
              catalog={catalog}
              onSaved={updateLocalSection}
              onDeleted={(sectionId) => { setSections((current) => current.filter((section) => section.id !== sectionId)); setSelectedId(sections.find((section) => section.id !== sectionId)?.id || null); }}
            />
          ) : (
            <div className="rounded-[2rem] border border-slate-200 bg-white p-8 text-slate-600 shadow-sm">Create or select a homepage section to start editing.</div>
          )}
        </div>
      </section>
    </main>
  );
}
