"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  createWebsiteReusableBlock,
  fetchWebsiteMediaAssets,
  fetchWebsiteReusableBlockPreview,
  fetchWebsiteReusableBlocks,
  updateWebsiteReusableBlock,
  type WebsiteMediaAsset,
  type WebsiteReusableContentBlock,
} from "../../../../lib/website-admin";

interface BlockFormState {
  id: string;
  block_key: string;
  title: string;
  block_type: string;
  summary: string;
  content_json: string;
  style_json: string;
  status: string;
  is_active: boolean;
  linked_assets: string[];
}

const emptyForm: BlockFormState = {
  id: "",
  block_key: "",
  title: "",
  block_type: "custom_card",
  summary: "",
  content_json: "{}",
  style_json: "{}",
  status: "draft",
  is_active: true,
  linked_assets: [],
};

const blockTypes = [
  ["hero", "Hero"],
  ["contact", "Contact"],
  ["authority_message", "Authority message"],
  ["document_list", "Document list"],
  ["gallery", "Gallery"],
  ["statistics", "Statistics"],
  ["call_to_action", "Call to action"],
  ["custom_card", "Custom card"],
];

function parseJsonObject(value: string, label: string): Record<string, unknown> {
  const parsed = JSON.parse(value || "{}");
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error(`${label} must be a JSON object.`);
  return parsed as Record<string, unknown>;
}

function formatJson(value: unknown): string {
  return JSON.stringify(value ?? {}, null, 2);
}

function tone(type: string) {
  if (type === "hero") return "from-blue-600 to-indigo-700";
  if (type === "authority_message") return "from-fuchsia-500 to-rose-600";
  if (type === "statistics") return "from-emerald-500 to-teal-700";
  if (type === "document_list" || type === "gallery") return "from-amber-500 to-orange-600";
  return "from-slate-700 to-slate-950";
}

export function ReusableBlocksClient() {
  const [blocks, setBlocks] = useState<WebsiteReusableContentBlock[]>([]);
  const [media, setMedia] = useState<WebsiteMediaAsset[]>([]);
  const [form, setForm] = useState<BlockFormState>(emptyForm);
  const [preview, setPreview] = useState<WebsiteReusableContentBlock | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const selectedBlock = useMemo(() => blocks.find((block) => block.id === form.id), [blocks, form.id]);
  const publicMedia = media.filter((asset) => asset.is_public_safe);

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [blockRows, mediaRows] = await Promise.all([
        fetchWebsiteReusableBlocks(),
        fetchWebsiteMediaAssets({ visibility: "public" }),
      ]);
      setBlocks(blockRows);
      setMedia(mediaRows);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load reusable blocks.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, []);

  function editBlock(block: WebsiteReusableContentBlock) {
    setForm({
      id: block.id,
      block_key: block.block_key,
      title: block.title,
      block_type: block.block_type,
      summary: block.summary,
      content_json: formatJson(block.content),
      style_json: formatJson(block.style),
      status: block.status,
      is_active: block.is_active,
      linked_assets: block.linked_asset_details.map((asset: WebsiteMediaAsset) => asset.id),
    });
    setPreview(null);
    setMessage("");
    setError("");
  }

  function resetForm() {
    setForm(emptyForm);
    setPreview(null);
    setMessage("");
    setError("");
  }

  async function saveBlock(statusOverride?: string) {
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const payload = {
        block_key: form.block_key,
        title: form.title,
        block_type: form.block_type,
        summary: form.summary,
        content: parseJsonObject(form.content_json, "Content"),
        style: parseJsonObject(form.style_json, "Style"),
        status: statusOverride ?? form.status,
        is_active: form.is_active,
        linked_assets: form.linked_assets,
      };
      const saved = form.id ? await updateWebsiteReusableBlock(form.id, payload) : await createWebsiteReusableBlock(payload);
      editBlock(saved);
      await loadData();
      setMessage(statusOverride === "ready" ? "Block marked ready." : "Reusable block saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  }

  async function loadPreview() {
    if (!form.id) {
      setError("Save the block before opening preview.");
      return;
    }
    setError("");
    try {
      setPreview(await fetchWebsiteReusableBlockPreview(form.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Preview failed.");
    }
  }

  function toggleAsset(assetId: string) {
    setForm((current) => ({
      ...current,
      linked_assets: current.linked_assets.includes(assetId)
        ? current.linked_assets.filter((id) => id !== assetId)
        : [...current.linked_assets, assetId],
    }));
  }

  if (loading) {
    return <main className="mx-auto max-w-7xl px-6 py-8"><div className="rounded-3xl border bg-white p-8 shadow-sm">Loading reusable blocks...</div></main>;
  }

  return (
    <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-indigo-950 to-blue-900 p-8 text-white shadow-2xl">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.3em] text-blue-200">Website Builder</p>
            <h1 className="mt-3 text-3xl font-bold md:text-4xl">Media and reusable content blocks</h1>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-blue-100">Create reusable hero, authority-message, contact, document, gallery, and statistics blocks. Link only public-safe media before publishing website pages.</p>
          </div>
          <Link href="/dashboard/website" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white transition hover:bg-white/10">Back to website builder</Link>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          <Metric label="Reusable blocks" value={blocks.length} />
          <Metric label="Public media" value={publicMedia.length} />
          <Metric label="Ready blocks" value={blocks.filter((block) => block.status === "ready").length} />
        </div>
      </section>

      {error ? <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}

      <section className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-xl font-bold text-slate-950">Blocks library</h2>
            <button onClick={resetForm} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800">New block</button>
          </div>
          {blocks.map((block) => (
            <button key={block.id} onClick={() => editBlock(block)} className={`w-full overflow-hidden rounded-2xl border text-left transition hover:-translate-y-0.5 hover:shadow-md ${selectedBlock?.id === block.id ? "border-blue-400 bg-blue-50" : "border-slate-200 bg-white"}`}>
              <div className={`h-1.5 bg-gradient-to-r ${tone(block.block_type)}`} />
              <div className="p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-slate-950">{block.title}</p>
                    <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{block.block_type.replaceAll("_", " ")} · {block.status}</p>
                  </div>
                  <span className={`rounded-full px-2 py-1 text-xs font-semibold ${block.validation.errors.length ? "bg-red-100 text-red-700" : "bg-emerald-100 text-emerald-700"}`}>{block.validation.errors.length ? "Needs fix" : "Valid"}</span>
                </div>
                {block.summary ? <p className="mt-3 line-clamp-2 text-sm text-slate-600">{block.summary}</p> : null}
              </div>
            </button>
          ))}
          {!blocks.length ? <p className="rounded-2xl bg-slate-50 p-4 text-sm text-slate-500">No reusable blocks yet.</p> : null}
        </div>

        <div className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-bold text-slate-950">{form.id ? "Edit reusable block" : "Create reusable block"}</h2>
          <div className="grid gap-4 md:grid-cols-2">
            <Input label="Block key" value={form.block_key} onChange={(value) => setForm({ ...form, block_key: value })} placeholder="principal-message" />
            <Input label="Title" value={form.title} onChange={(value) => setForm({ ...form, title: value })} placeholder="Principal Message" />
            <label className="text-sm font-medium text-slate-700">Block type<select value={form.block_type} onChange={(event) => setForm({ ...form, block_type: event.target.value })} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm">{blockTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            <label className="text-sm font-medium text-slate-700">Status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"><option value="draft">Draft</option><option value="ready">Ready</option><option value="archived">Archived</option></select></label>
          </div>
          <label className="block text-sm font-medium text-slate-700">Summary<textarea value={form.summary} onChange={(event) => setForm({ ...form, summary: event.target.value })} rows={2} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" /></label>
          <div className="grid gap-4 md:grid-cols-2">
            <JsonBox label="Content — Advanced Developer Format" value={form.content_json} onChange={(value) => setForm({ ...form, content_json: value })} />
            <JsonBox label="Style — Advanced Developer Format" value={form.style_json} onChange={(value) => setForm({ ...form, style_json: value })} />
          </div>
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <p className="text-sm font-semibold text-slate-900">Public media picker</p>
            <p className="mt-1 text-xs text-slate-500">Attach existing public FileAsset records. Private files are intentionally hidden here.</p>
            <div className="mt-3 grid max-h-56 gap-2 overflow-auto md:grid-cols-2">
              {publicMedia.map((asset) => (
                <label key={asset.id} className="flex cursor-pointer items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 text-sm">
                  <input type="checkbox" checked={form.linked_assets.includes(asset.id)} onChange={() => toggleAsset(asset.id)} />
                  <span className="min-w-0 flex-1 truncate">{asset.original_filename}</span>
                  <span className="rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600">{asset.is_image ? "image" : "file"}</span>
                </label>
              ))}
              {!publicMedia.length ? <p className="text-sm text-slate-500">No public media/files yet. Upload files in Media Library and mark them public.</p> : null}
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            <button disabled={saving} onClick={() => saveBlock()} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50">Save block</button>
            <button disabled={saving} onClick={() => saveBlock("ready")} className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50">Mark ready</button>
            <button disabled={!form.id} onClick={loadPreview} className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">Preview</button>
          </div>
          {preview ? <pre className="max-h-72 overflow-auto rounded-2xl bg-slate-950 p-4 text-xs leading-6 text-slate-100">{JSON.stringify(preview, null, 2)}</pre> : null}
        </div>
      </section>
    </main>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/15"><p className="text-3xl font-bold">{value}</p><p className="mt-1 text-sm text-blue-100">{label}</p></div>;
}

function Input({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (value: string) => void; placeholder?: string }) {
  return <label className="text-sm font-medium text-slate-700">{label}<input value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" /></label>;
}

function JsonBox({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <label className="block text-sm font-medium text-slate-700">{label}<textarea value={value} onChange={(event) => onChange(event.target.value)} rows={10} spellCheck={false} className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-950 px-3 py-2 font-mono text-xs leading-5 text-slate-100" /></label>;
}
