"use client";

import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../lib/api-client";
import {
  fetchMediaManager,
  uploadMediaAsset,
  type DocumentVisibility,
  type MediaManagerAsset,
  type MediaManagerCatalog,
} from "../lib/document-admin";

export type MediaAssetPickerValueMode = "id" | "url" | "storage_path";

interface MediaAssetPickerProps {
  label: string;
  value: string;
  onChange: (value: string, asset?: MediaManagerAsset) => void;
  valueMode?: MediaAssetPickerValueMode;
  allowedAssetTypes?: string[];
  uploadAssetType?: string;
  visibility?: DocumentVisibility;
  helper?: string;
  compact?: boolean;
}

function assetDisplayUrl(asset: MediaManagerAsset | null | undefined): string {
  if (!asset) return "";
  return asset.url || asset.local_admin_url || (asset.storage_path ? `/media/${asset.storage_path}` : "");
}

function valueForAsset(asset: MediaManagerAsset, mode: MediaAssetPickerValueMode): string {
  if (mode === "id") return asset.id;
  if (mode === "storage_path") return asset.storage_path;
  return asset.url || asset.local_admin_url || (asset.storage_path ? `/media/${asset.storage_path}` : "");
}

function formatAssetName(asset: MediaManagerAsset): string {
  const title = typeof asset.metadata?.title === "string" ? asset.metadata.title : "";
  return title || asset.original_filename;
}

function formatBytes(size: number): string {
  if (!Number.isFinite(size) || size <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(size) / Math.log(1024)), units.length - 1);
  const value = size / 1024 ** index;
  return `${value.toFixed(value >= 10 || index === 0 ? 0 : 1)} ${units[index]}`;
}

function inferPurposeLabel(catalog: MediaManagerCatalog | null, key: string): string {
  return catalog?.asset_purposes.find((purpose) => purpose.key === key)?.label ?? key.replaceAll("_", " ");
}

function acceptedMimesForPurpose(catalog: MediaManagerCatalog | null, key: string): string | undefined {
  const values = catalog?.asset_purposes.find((purpose) => purpose.key === key)?.accept ?? [];
  return values.length ? values.join(",") : undefined;
}

function imageDimensionLabel(asset: MediaManagerAsset | null | undefined): string {
  const image = asset?.media?.image;
  if (!image || !asset?.media?.is_image) return "";
  if (typeof image.width === "number" && typeof image.height === "number") {
    return `${image.width}×${image.height}px${image.orientation ? ` · ${image.orientation}` : ""}`;
  }
  return image.status ? `Dimensions: ${image.status}` : "";
}

function responsiveVariantCount(asset: MediaManagerAsset | null | undefined): number {
  return asset?.media?.responsive?.variants?.length ?? 0;
}

export function MediaAssetPicker({
  label,
  value,
  onChange,
  valueMode = "url",
  allowedAssetTypes,
  uploadAssetType,
  visibility = "public",
  helper,
  compact = false,
}: MediaAssetPickerProps) {
  const [assets, setAssets] = useState<MediaManagerAsset[]>([]);
  const [catalog, setCatalog] = useState<MediaManagerCatalog | null>(null);
  const [query, setQuery] = useState("");
  const [selectedType, setSelectedType] = useState(uploadAssetType || allowedAssetTypes?.[0] || "");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  const normalizedAllowed = useMemo(() => new Set(allowedAssetTypes ?? []), [allowedAssetTypes]);
  const selectedAsset = useMemo(() => {
    if (!value) return null;
    return assets.find((asset) => asset.id === value || asset.url === value || asset.local_admin_url === value || asset.storage_path === value || `/media/${asset.storage_path}` === value) ?? null;
  }, [assets, value]);

  const visibleAssets = useMemo(() => {
    return assets.filter((asset) => {
      const assetType = asset.media?.asset_type || String(asset.metadata?.asset_type || "");
      if (normalizedAllowed.size && !normalizedAllowed.has(assetType)) return false;
      if (selectedType && normalizedAllowed.size > 1 && assetType !== selectedType) return false;
      if (!query.trim()) return true;
      const haystack = `${asset.original_filename} ${formatAssetName(asset)} ${asset.category_name || ""} ${asset.media?.asset_type_label || ""}`.toLowerCase();
      return haystack.includes(query.trim().toLowerCase());
    });
  }, [assets, normalizedAllowed, query, selectedType]);

  async function loadAssets() {
    setLoading(true);
    setError(null);
    try {
      const payload = await fetchMediaManager({ visibility, limit: 300 });
      setAssets(payload.assets);
      setCatalog(payload.catalog);
      if (!selectedType && allowedAssetTypes?.length) setSelectedType(allowedAssetTypes[0]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load media assets.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (open || value) void loadAssets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  async function handleUpload(file: File | undefined) {
    if (!file) return;
    const assetType = uploadAssetType || selectedType || allowedAssetTypes?.[0] || "gallery_image";
    setUploading(true);
    setError(null);
    try {
      const asset = await uploadMediaAsset(file, {
        asset_type: assetType,
        visibility,
        title: file.name.replace(/\.[^.]+$/, ""),
        alt_text: file.name.replace(/\.[^.]+$/, ""),
        usage_context: `Selected from ${label}`,
      });
      setAssets((current) => [asset, ...current.filter((item) => item.id !== asset.id)]);
      onChange(valueForAsset(asset, valueMode), asset);
      setOpen(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  const previewUrl = selectedAsset ? assetDisplayUrl(selectedAsset) : value;
  const isImage = selectedAsset?.media?.is_image || /\.(png|jpe?g|webp|svg|gif)$/i.test(previewUrl);
  const selectedUploadPurpose = uploadAssetType || selectedType || allowedAssetTypes?.[0] || "gallery_image";
  const accept = acceptedMimesForPurpose(catalog, selectedUploadPurpose);

  return (
    <div className={`rounded-2xl border border-slate-200 bg-white ${compact ? "p-3" : "p-4"}`}>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-semibold text-slate-800">{label}</p>
          {helper ? <p className="mt-1 text-xs leading-5 text-slate-500">{helper}</p> : null}
        </div>
        <button type="button" className="rounded-xl border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:border-blue-500" onClick={() => { setOpen((current) => !current); if (!open) void loadAssets(); }}>
          {open ? "Hide picker" : "Choose media/file"}
        </button>
      </div>

      {previewUrl ? (
        <div className="mt-3 flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
          {isImage ? <img src={previewUrl} alt="Selected media preview" className="h-14 w-14 rounded-xl object-cover" /> : <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-white text-xs font-semibold text-slate-500 ring-1 ring-slate-200">FILE</div>}
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">{selectedAsset ? formatAssetName(selectedAsset) : value}</p>
            <p className="truncate text-xs text-slate-500">{selectedAsset ? `${selectedAsset.media?.asset_type_label || "Media"} · ${formatBytes(selectedAsset.size_bytes)}` : "Manual value"}</p>
            {selectedAsset && imageDimensionLabel(selectedAsset) ? <p className="truncate text-xs text-slate-500">{imageDimensionLabel(selectedAsset)} · {responsiveVariantCount(selectedAsset)} responsive variants planned</p> : null}
          </div>
          <button type="button" className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold text-slate-600" onClick={() => onChange("")}>Clear</button>
        </div>
      ) : null}

      {open ? (
        <div className="mt-4 space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-3">
          <div className="grid gap-3 md:grid-cols-[1fr_0.8fr]">
            <input className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm" placeholder="Search title, filename or category" value={query} onChange={(event) => setQuery(event.target.value)} />
            {allowedAssetTypes?.length ? (
              <select className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm" value={selectedType} onChange={(event) => setSelectedType(event.target.value)}>
                {allowedAssetTypes.length > 1 ? <option value="">All allowed types</option> : null}
                {allowedAssetTypes.map((type) => <option key={type} value={type}>{inferPurposeLabel(catalog, type)}</option>)}
              </select>
            ) : null}
          </div>

          <label className="block rounded-xl border border-dashed border-blue-300 bg-blue-50 p-3 text-sm text-blue-900">
            <span className="font-semibold">Upload and select</span>
            <span className="ml-2 text-xs">{uploading ? "Uploading..." : `Purpose: ${inferPurposeLabel(catalog, selectedUploadPurpose)}`}</span>
            <input className="mt-2 block w-full text-xs" type="file" accept={accept} disabled={uploading} onChange={(event) => void handleUpload(event.target.files?.[0])} />
            {accept ? <span className="mt-1 block text-[11px] text-blue-800">Accepted: {accept}</span> : null}
          </label>

          {error ? <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">{error}</p> : null}
          {loading ? <p className="rounded-xl bg-white p-3 text-xs text-slate-500">Loading media/files...</p> : null}

          <div className="max-h-72 overflow-auto rounded-xl border border-slate-200 bg-white">
            {visibleAssets.map((asset) => {
              const url = assetDisplayUrl(asset);
              const selected = valueForAsset(asset, valueMode) === value || asset.id === value;
              return (
                <button key={asset.id} type="button" className={`flex w-full items-center gap-3 border-b border-slate-100 p-3 text-left hover:bg-blue-50 ${selected ? "bg-blue-50" : "bg-white"}`} onClick={() => onChange(valueForAsset(asset, valueMode), asset)}>
                  {asset.media?.is_image && url ? <img src={url} alt={String(asset.metadata?.alt_text || asset.original_filename)} className="h-12 w-12 rounded-xl object-cover" /> : <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-xs font-semibold text-slate-500">FILE</div>}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold text-slate-900">{formatAssetName(asset)}</span>
                    <span className="block truncate text-xs text-slate-500">{asset.media?.asset_type_label || "Media"} · {asset.visibility} · {formatBytes(asset.size_bytes)}</span>
                    {imageDimensionLabel(asset) ? <span className="block truncate text-xs text-slate-500">{imageDimensionLabel(asset)} · {responsiveVariantCount(asset)} variants planned</span> : null}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2 py-1 text-[11px] font-semibold text-slate-500">Select</span>
                </button>
              );
            })}
            {!loading && !visibleAssets.length ? <p className="p-4 text-sm text-slate-500">No matching media/files. Upload one above or open Media Library.</p> : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
