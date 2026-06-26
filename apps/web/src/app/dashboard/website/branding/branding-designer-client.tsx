"use client";

import Link from "next/link";
import { FormEvent, ReactNode, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import { MediaAssetPicker } from "../../../../components/MediaAssetPicker";
import { EditorAlert, EditorValidationSummary, FieldError, looksLikeEmail, looksLikeHexColor, normalizeEditorError, type FieldIssue } from "../../../../components/EditorFeedback";
import {
  fetchWebsiteBrandingDesigner,
  previewWebsiteBrandingDesigner,
  updateWebsiteBrandingDesigner,
  type WebsiteBrandingDesignerPayload,
  type WebsiteBrandingDesignerResponse,
} from "../../../../lib/website-admin";

interface BrandingForm {
  name: string;
  short_name: string;
  primary_email: string;
  primary_phone: string;
  address: string;
  city: string;
  state: string;
  country: string;
  site_title: string;
  tagline: string;
  homepage_meta_title: string;
  homepage_meta_description: string;
  header_variant: string;
  footer_variant: string;
  enable_accessibility_toolbar: boolean;
  enable_dark_mode_toggle: boolean;
  enable_search: boolean;
  enable_language_switch: boolean;
  logo_file: string;
  favicon_file: string;
  primary_color: string;
  secondary_color: string;
  accent_color: string;
  font_family: string;
  homepage_layout_key: string;
  button_radius: string;
  card_radius: string;
  header_density: string;
  background_tone: string;
  show_emblem_border: boolean;
  show_topbar: boolean;
}

const emptyForm: BrandingForm = {
  name: "",
  short_name: "",
  primary_email: "",
  primary_phone: "",
  address: "",
  city: "",
  state: "",
  country: "India",
  site_title: "",
  tagline: "",
  homepage_meta_title: "",
  homepage_meta_description: "",
  header_variant: "standard",
  footer_variant: "standard",
  enable_accessibility_toolbar: true,
  enable_dark_mode_toggle: false,
  enable_search: true,
  enable_language_switch: true,
  logo_file: "",
  favicon_file: "",
  primary_color: "#1d4ed8",
  secondary_color: "#0f172a",
  accent_color: "#f59e0b",
  font_family: "Inter, system-ui, sans-serif",
  homepage_layout_key: "default",
  button_radius: "rounded",
  card_radius: "soft",
  header_density: "comfortable",
  background_tone: "light",
  show_emblem_border: true,
  show_topbar: true,
};

function formFromResponse(response: WebsiteBrandingDesignerResponse): BrandingForm {
  const tokens = response.branding.theme.design_tokens ?? {};
  return {
    name: response.branding.tenant.name ?? "",
    short_name: response.branding.tenant.short_name ?? "",
    primary_email: response.branding.tenant.primary_email ?? "",
    primary_phone: response.branding.tenant.primary_phone ?? "",
    address: response.branding.tenant.address ?? "",
    city: response.branding.tenant.city ?? "",
    state: response.branding.tenant.state ?? "",
    country: response.branding.tenant.country ?? "India",
    site_title: response.branding.website.site_title ?? "",
    tagline: response.branding.website.tagline ?? "",
    homepage_meta_title: response.branding.website.homepage_meta_title ?? "",
    homepage_meta_description: response.branding.website.homepage_meta_description ?? "",
    header_variant: response.branding.website.header_variant || "standard",
    footer_variant: response.branding.website.footer_variant || "standard",
    enable_accessibility_toolbar: Boolean(response.branding.website.enable_accessibility_toolbar),
    enable_dark_mode_toggle: Boolean(response.branding.website.enable_dark_mode_toggle),
    enable_search: Boolean(response.branding.website.enable_search),
    enable_language_switch: Boolean(response.branding.website.enable_language_switch),
    logo_file: response.branding.theme.logo_file ?? "",
    favicon_file: response.branding.theme.favicon_file ?? "",
    primary_color: response.branding.theme.primary_color || "#1d4ed8",
    secondary_color: response.branding.theme.secondary_color || "#0f172a",
    accent_color: response.branding.theme.accent_color || "#f59e0b",
    font_family: response.branding.theme.font_family || "Inter, system-ui, sans-serif",
    homepage_layout_key: response.branding.theme.homepage_layout_key || "default",
    button_radius: String(tokens.button_radius ?? "rounded"),
    card_radius: String(tokens.card_radius ?? "soft"),
    header_density: String(tokens.header_density ?? "comfortable"),
    background_tone: String(tokens.background_tone ?? "light"),
    show_emblem_border: tokens.show_emblem_border !== false,
    show_topbar: tokens.show_topbar !== false,
  };
}

function payloadFromForm(form: BrandingForm): WebsiteBrandingDesignerPayload {
  return {
    name: form.name.trim(),
    short_name: form.short_name.trim(),
    primary_email: form.primary_email.trim(),
    primary_phone: form.primary_phone.trim(),
    address: form.address.trim(),
    city: form.city.trim(),
    state: form.state.trim(),
    country: form.country.trim() || "India",
    site_title: form.site_title.trim(),
    tagline: form.tagline.trim(),
    homepage_meta_title: form.homepage_meta_title.trim(),
    homepage_meta_description: form.homepage_meta_description.trim(),
    header_variant: form.header_variant,
    footer_variant: form.footer_variant,
    enable_accessibility_toolbar: form.enable_accessibility_toolbar,
    enable_dark_mode_toggle: form.enable_dark_mode_toggle,
    enable_search: form.enable_search,
    enable_language_switch: form.enable_language_switch,
    logo_file: form.logo_file || null,
    favicon_file: form.favicon_file || null,
    primary_color: form.primary_color,
    secondary_color: form.secondary_color,
    accent_color: form.accent_color,
    font_family: form.font_family,
    homepage_layout_key: form.homepage_layout_key,
    design_tokens: {
      button_radius: form.button_radius,
      card_radius: form.card_radius,
      header_density: form.header_density,
      background_tone: form.background_tone,
      show_emblem_border: form.show_emblem_border,
      show_topbar: form.show_topbar,
    },
  };
}

function validateBrandingForm(form: BrandingForm): FieldIssue[] {
  const issues: FieldIssue[] = [];
  if (!form.name.trim()) issues.push({ field: "name", message: "Institution name is required." });
  if (!form.site_title.trim()) issues.push({ field: "site_title", message: "Website title is required." });
  if (form.primary_email.trim() && !looksLikeEmail(form.primary_email)) issues.push({ field: "primary_email", message: "Public email must be a valid email address." });
  if (!looksLikeHexColor(form.primary_color)) issues.push({ field: "primary_color", message: "Primary colour must be a valid 6-digit hex value, for example #1d4ed8." });
  if (!looksLikeHexColor(form.secondary_color)) issues.push({ field: "secondary_color", message: "Secondary colour must be a valid 6-digit hex value, for example #0f172a." });
  if (!looksLikeHexColor(form.accent_color)) issues.push({ field: "accent_color", message: "Accent colour must be a valid 6-digit hex value, for example #f59e0b." });
  if (form.homepage_meta_title.length > 70) issues.push({ field: "homepage_meta_title", message: "Homepage meta title should be 70 characters or fewer." });
  if (form.homepage_meta_description.length > 170) issues.push({ field: "homepage_meta_description", message: "Homepage meta description should be 170 characters or fewer." });
  return issues;
}

function issueFor(issues: FieldIssue[], field: string): string | undefined {
  return issues.find((issue) => issue.field === field)?.message;
}

function previewAssetUrl(url: string): string {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://")) return url;
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
  return `${apiBase}${url.startsWith("/") ? url : `/${url}`}`;
}

export function BrandingDesignerClient() {
  const [data, setData] = useState<WebsiteBrandingDesignerResponse | null>(null);
  const [form, setForm] = useState<BrandingForm>(emptyForm);
  const [loading, setLoading] = useState(true);
  const [previewing, setPreviewing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);
  const [logoPreviewUrl, setLogoPreviewUrl] = useState("");
  const [faviconPreviewUrl, setFaviconPreviewUrl] = useState("");

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchWebsiteBrandingDesigner();
      setData(response);
      setForm(formFromResponse(response));
      setLogoPreviewUrl(response.branding.theme.logo?.url ?? "");
      setFaviconPreviewUrl(response.branding.theme.favicon?.url ?? "");
      setFieldIssues([]);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load branding designer from the local API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const selectedLogo = useMemo(() => data?.media_assets.find((asset) => asset.id === form.logo_file) ?? data?.branding.theme.logo ?? null, [data, form.logo_file]);
  const selectedPalette = useMemo(() => data?.catalog.color_palettes.find((palette) => palette.primary_color === form.primary_color && palette.secondary_color === form.secondary_color && palette.accent_color === form.accent_color) ?? null, [data, form.primary_color, form.secondary_color, form.accent_color]);

  async function handlePreview() {
    const issues = validateBrandingForm(form);
    setFieldIssues(issues);
    if (issues.length) {
      setError("Correct the highlighted branding fields before previewing.");
      setMessage(null);
      return;
    }
    setPreviewing(true);
    setError(null);
    setMessage(null);
    try {
      const response = await previewWebsiteBrandingDesigner(payloadFromForm(form));
      setData(response);
      setMessage("Preview refreshed. Save branding to apply these changes to the public website.");
    } catch (err) {
      setError(normalizeEditorError(err, "Could not generate branding preview."));
    } finally {
      setPreviewing(false);
    }
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const issues = validateBrandingForm(form);
    setFieldIssues(issues);
    if (issues.length) {
      setError("Correct the highlighted branding fields before saving.");
      setMessage(null);
      return;
    }
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const response = await updateWebsiteBrandingDesigner(payloadFromForm(form));
      setData(response);
      setForm(formFromResponse(response));
      setLogoPreviewUrl(response.branding.theme.logo?.url ?? logoPreviewUrl);
      setFaviconPreviewUrl(response.branding.theme.favicon?.url ?? faviconPreviewUrl);
      setFieldIssues([]);
      setMessage("Branding saved. Public homepage will now use the updated identity, colours, font, and layout settings.");
    } catch (err) {
      setError(normalizeEditorError(err, "Could not save branding."));
    } finally {
      setSaving(false);
    }
  }

  function applyPalette(primary: string, secondary: string, accent: string) {
    setForm((current) => ({ ...current, primary_color: primary, secondary_color: secondary, accent_color: accent }));
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading branding designer...</p>
        </div>
      </main>
    );
  }

  if (error && !data) {
    return (
      <main className="mx-auto max-w-4xl px-6 py-10">
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Branding designer could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <Link className="mt-6 inline-block rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" href="/dashboard/website">
            Return to website builder
          </Link>
        </div>
      </main>
    );
  }

  if (!data) return null;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <Link className="text-sm font-medium text-blue-700 hover:underline" href="/dashboard/website">← Website builder</Link>
            <p className="mt-4 text-sm font-semibold uppercase tracking-wide text-blue-700">No-code theme and branding</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Branding designer</h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-600">
              Configure official identity, logo, colours, typography, header/footer layout, and accessibility-safe design tokens without editing CSS or JSON.
            </p>
          </div>
        </div>
      </header>

      <div className="mt-6 space-y-3">
        <EditorValidationSummary issues={fieldIssues} />
        {error ? <EditorAlert tone="error">{error}</EditorAlert> : null}
        {message ? <EditorAlert tone="success">{message}</EditorAlert> : null}
      </div>

      <form className="mt-6 grid gap-6 xl:grid-cols-[1fr_0.9fr]" onSubmit={handleSave}>
        <section className="space-y-6">
          <Panel title="Official identity" helper={data.catalog.help.identity}>
            <div className="grid gap-4 md:grid-cols-2">
              <TextField label="Institution name" value={form.name} onChange={(value) => setForm((current) => ({ ...current, name: value, site_title: current.site_title || value }))} error={issueFor(fieldIssues, "name")} required />
              <TextField label="Short name" value={form.short_name} onChange={(value) => setForm((current) => ({ ...current, short_name: value }))} helper="Example: MCBU, JNU, BHU" />
              <TextField label="Website title" value={form.site_title} onChange={(value) => setForm((current) => ({ ...current, site_title: value }))} error={issueFor(fieldIssues, "site_title")} required />
              <TextField label="Tagline" value={form.tagline} onChange={(value) => setForm((current) => ({ ...current, tagline: value }))} helper="Short public line under the institution name." />
              <TextField label="Public email" type="email" value={form.primary_email} onChange={(value) => setForm((current) => ({ ...current, primary_email: value }))} error={issueFor(fieldIssues, "primary_email")} />
              <TextField label="Public phone" value={form.primary_phone} onChange={(value) => setForm((current) => ({ ...current, primary_phone: value }))} />
              <TextField label="City" value={form.city} onChange={(value) => setForm((current) => ({ ...current, city: value }))} />
              <TextField label="State" value={form.state} onChange={(value) => setForm((current) => ({ ...current, state: value }))} />
            </div>
            <TextArea label="Address" value={form.address} onChange={(value) => setForm((current) => ({ ...current, address: value }))} />
          </Panel>

          <Panel title="Logo and media" helper={data.catalog.help.logo}>
            <div className="grid gap-4 md:grid-cols-2">
              <MediaAssetPicker
                label="Logo image"
                value={form.logo_file}
                valueMode="id"
                allowedAssetTypes={["logo"]}
                uploadAssetType="logo"
                helper="Upload/select the official logo from the Media Library. The saved value remains the asset ID, not a fragile URL."
                onChange={(value, asset) => {
                  setForm((current) => ({ ...current, logo_file: value }));
                  setLogoPreviewUrl(asset?.url || asset?.local_admin_url || "");
                }}
              />
              <MediaAssetPicker
                label="Favicon image"
                value={form.favicon_file}
                valueMode="id"
                allowedAssetTypes={["favicon"]}
                uploadAssetType="favicon"
                helper="Upload/select the browser-tab icon. SVG, PNG and ICO are supported by the backend purpose check."
                onChange={(value, asset) => {
                  setForm((current) => ({ ...current, favicon_file: value }));
                  setFaviconPreviewUrl(asset?.url || asset?.local_admin_url || "");
                }}
              />
            </div>
            {faviconPreviewUrl ? <p className="mt-3 text-xs text-slate-500">Selected favicon preview URL: {faviconPreviewUrl}</p> : null}
            <Link className="mt-4 inline-flex rounded-xl border border-blue-300 bg-blue-50 px-4 py-2 text-sm font-semibold text-blue-700 hover:border-blue-500 hover:text-blue-900" href="/dashboard/media">
              Open full media manager
            </Link>
          </Panel>

          <Panel title="Colour palette" helper={data.catalog.help.colours}>
            <div className="grid gap-3 md:grid-cols-2">
              {data.catalog.color_palettes.map((palette) => (
                <button
                  className={`rounded-2xl border p-4 text-left transition hover:-translate-y-0.5 hover:shadow-sm ${selectedPalette?.key === palette.key ? "border-blue-500 bg-blue-50" : "border-slate-200 bg-white"}`}
                  key={palette.key}
                  type="button"
                  onClick={() => applyPalette(palette.primary_color || "#1d4ed8", palette.secondary_color || "#0f172a", palette.accent_color || "#f59e0b")}
                >
                  <div className="flex gap-2">
                    <span className="h-6 w-10 rounded-full" style={{ backgroundColor: palette.primary_color }} />
                    <span className="h-6 w-10 rounded-full" style={{ backgroundColor: palette.secondary_color }} />
                    <span className="h-6 w-10 rounded-full" style={{ backgroundColor: palette.accent_color }} />
                  </div>
                  <p className="mt-3 font-semibold text-slate-950">{palette.name}</p>
                  <p className="mt-1 text-xs text-slate-500">{palette.description}</p>
                </button>
              ))}
            </div>
            <div className="mt-4 grid gap-4 md:grid-cols-3">
              <ColorField label="Primary" value={form.primary_color} onChange={(value) => setForm((current) => ({ ...current, primary_color: value }))} />
              <ColorField label="Secondary" value={form.secondary_color} onChange={(value) => setForm((current) => ({ ...current, secondary_color: value }))} />
              <ColorField label="Accent" value={form.accent_color} onChange={(value) => setForm((current) => ({ ...current, accent_color: value }))} />
            </div>
          </Panel>

          <Panel title="Layout and typography" helper="Choose professional layout behaviour. These values are controlled options, not custom CSS.">
            <div className="grid gap-4 md:grid-cols-2">
              <SelectField label="Font" value={form.font_family} onChange={(value) => setForm((current) => ({ ...current, font_family: value }))} options={data.catalog.font_options} />
              <SelectField label="Homepage layout" value={form.homepage_layout_key} onChange={(value) => setForm((current) => ({ ...current, homepage_layout_key: value }))} options={data.catalog.homepage_layouts} />
              <SelectField label="Header style" value={form.header_variant} onChange={(value) => setForm((current) => ({ ...current, header_variant: value }))} options={data.catalog.header_variants} />
              <SelectField label="Footer style" value={form.footer_variant} onChange={(value) => setForm((current) => ({ ...current, footer_variant: value }))} options={data.catalog.footer_variants} />
              <SelectField label="Button shape" value={form.button_radius} onChange={(value) => setForm((current) => ({ ...current, button_radius: value }))} options={data.catalog.design_token_options.button_radius ?? []} />
              <SelectField label="Card shape" value={form.card_radius} onChange={(value) => setForm((current) => ({ ...current, card_radius: value }))} options={data.catalog.design_token_options.card_radius ?? []} />
              <SelectField label="Header spacing" value={form.header_density} onChange={(value) => setForm((current) => ({ ...current, header_density: value }))} options={data.catalog.design_token_options.header_density ?? []} />
              <SelectField label="Background tone" value={form.background_tone} onChange={(value) => setForm((current) => ({ ...current, background_tone: value }))} options={data.catalog.design_token_options.background_tone ?? []} />
            </div>
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              <Checkbox label="Show government-style topbar" checked={form.show_topbar} onChange={(checked) => setForm((current) => ({ ...current, show_topbar: checked }))} />
              <Checkbox label="Show logo/emblem border" checked={form.show_emblem_border} onChange={(checked) => setForm((current) => ({ ...current, show_emblem_border: checked }))} />
              <Checkbox label="Enable accessibility toolbar" checked={form.enable_accessibility_toolbar} onChange={(checked) => setForm((current) => ({ ...current, enable_accessibility_toolbar: checked }))} />
              <Checkbox label="Enable search" checked={form.enable_search} onChange={(checked) => setForm((current) => ({ ...current, enable_search: checked }))} />
              <Checkbox label="Enable language switch" checked={form.enable_language_switch} onChange={(checked) => setForm((current) => ({ ...current, enable_language_switch: checked }))} />
              <Checkbox label="Enable dark-mode toggle" checked={form.enable_dark_mode_toggle} onChange={(checked) => setForm((current) => ({ ...current, enable_dark_mode_toggle: checked }))} />
            </div>
          </Panel>

          <Panel title="Search preview metadata" helper="These fields help the homepage look correct in browser tabs and search snippets.">
            <TextField label="Homepage meta title" value={form.homepage_meta_title} onChange={(value) => setForm((current) => ({ ...current, homepage_meta_title: value }))} helper={`${form.homepage_meta_title.length}/70 characters`} error={issueFor(fieldIssues, "homepage_meta_title")} />
            <TextArea label="Homepage meta description" value={form.homepage_meta_description} onChange={(value) => setForm((current) => ({ ...current, homepage_meta_description: value }))} helper={`${form.homepage_meta_description.length}/170 characters`} error={issueFor(fieldIssues, "homepage_meta_description")} />
          </Panel>

          <div className="flex flex-wrap gap-3 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <button className="rounded-xl border border-blue-300 bg-blue-50 px-5 py-2.5 text-sm font-semibold text-blue-700 hover:border-blue-500 disabled:opacity-60" type="button" onClick={handlePreview} disabled={previewing || saving}>
              {previewing ? "Refreshing preview..." : "Refresh preview"}
            </button>
            <button className="rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60" type="submit" disabled={saving || previewing}>
              {saving ? "Saving branding..." : "Save branding"}
            </button>
            <Link className="rounded-xl border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={data.public_preview_url} target="_blank">
              Open public site
            </Link>
          </div>
        </section>

        <aside className="space-y-6">
          <BrandPreview form={form} logoUrl={logoPreviewUrl || selectedLogo?.url || ""} tenantSlug={data.branding.tenant.slug} />
        </aside>
      </form>
    </main>
  );
}

function Panel({ title, helper, children }: { title: string; helper?: string; children: ReactNode }) {
  return (
    <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">{title}</h2>
      {helper ? <p className="mt-1 text-sm text-slate-600">{helper}</p> : null}
      <div className="mt-5 space-y-4">{children}</div>
    </section>
  );
}

function TextField({ label, value, onChange, helper, error, type = "text", required = false }: { label: string; value: string; onChange: (value: string) => void; helper?: string; error?: string; type?: string; required?: boolean }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <input required={required} type={type} aria-invalid={Boolean(error)} className={`mt-2 w-full rounded-2xl border px-4 py-2.5 text-sm outline-none focus:border-blue-500 ${error ? "border-red-300 bg-red-50" : "border-slate-300"}`} value={value} onChange={(event) => onChange(event.target.value)} />
      <FieldError message={error} />
      {helper ? <span className="mt-1 block text-xs text-slate-500">{helper}</span> : null}
    </label>
  );
}

function TextArea({ label, value, onChange, helper, error }: { label: string; value: string; onChange: (value: string) => void; helper?: string; error?: string }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <textarea aria-invalid={Boolean(error)} className={`mt-2 min-h-24 w-full rounded-2xl border px-4 py-2.5 text-sm outline-none focus:border-blue-500 ${error ? "border-red-300 bg-red-50" : "border-slate-300"}`} value={value} onChange={(event) => onChange(event.target.value)} />
      <FieldError message={error} />
      {helper ? <span className="mt-1 block text-xs text-slate-500">{helper}</span> : null}
    </label>
  );
}

function ColorField({ label, value, onChange, error }: { label: string; value: string; onChange: (value: string) => void; error?: string }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <div className={`mt-2 flex items-center gap-2 rounded-2xl border px-3 py-2 ${error ? "border-red-300 bg-red-50" : "border-slate-300"}`}>
        <input className="h-9 w-12 cursor-pointer rounded border border-slate-200" type="color" value={value} onChange={(event) => onChange(event.target.value)} />
        <input aria-invalid={Boolean(error)} className="w-full border-0 bg-transparent text-sm outline-none" value={value} onChange={(event) => onChange(event.target.value)} />
      </div>
      <FieldError message={error} />
    </label>
  );
}

function SelectField({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: Array<{ key: string; name: string }> }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <select className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-2.5 text-sm outline-none focus:border-blue-500" value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => <option value={option.key} key={option.key}>{option.name}</option>)}
      </select>
    </label>
  );
}

function Checkbox({ label, checked, onChange }: { label: string; checked: boolean; onChange: (checked: boolean) => void }) {
  return (
    <label className="flex items-center gap-3 rounded-2xl border border-slate-200 p-3 text-sm font-medium text-slate-700">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      {label}
    </label>
  );
}

function BrandPreview({ form, logoUrl, tenantSlug }: { form: BrandingForm; logoUrl: string; tenantSlug: string }) {
  const assetUrl = previewAssetUrl(logoUrl);
  return (
    <section className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm" style={{ fontFamily: form.font_family }}>
      {form.show_topbar ? (
        <div className="flex items-center justify-between px-5 py-2 text-xs text-white" style={{ backgroundColor: form.secondary_color }}>
          <span>Government-style topbar</span>
          <span>Search · Accessibility · Language</span>
        </div>
      ) : null}
      <div className="p-5" style={{ background: `linear-gradient(135deg, ${form.secondary_color}, ${form.primary_color})` }}>
        <div className="flex items-center gap-4 text-white">
          <div className={`flex h-16 w-16 items-center justify-center bg-white object-contain text-sm font-bold shadow-sm ${form.show_emblem_border ? "rounded-2xl p-2" : "rounded-md p-1"}`}>
            {assetUrl ? <img className="h-full w-full object-contain" src={assetUrl} alt="Logo preview" /> : <span style={{ color: form.primary_color }}>Logo</span>}
          </div>
          <div>
            <p className="text-xs uppercase tracking-wide opacity-80">{form.short_name || tenantSlug}</p>
            <h2 className="text-xl font-bold leading-tight">{form.site_title || form.name || "Institution website"}</h2>
            <p className="mt-1 text-sm opacity-90">{form.tagline || "Official website"}</p>
          </div>
        </div>
        <div className="mt-5 flex flex-wrap gap-2 text-sm text-white/90">
          {['About', 'Academics', 'Admissions', 'Research', 'Contact'].map((item) => <span className="rounded-full bg-white/10 px-3 py-1" key={item}>{item}</span>)}
        </div>
      </div>
      <div className="p-5">
        <p className="text-sm font-semibold" style={{ color: form.primary_color }}>Homepage hero preview</p>
        <h3 className="mt-2 text-2xl font-bold text-slate-950">Welcome to {form.short_name || form.name || "the institution"}</h3>
        <p className="mt-2 text-sm text-slate-600">This preview shows the selected palette, typography, topbar, logo behaviour, and institutional header style.</p>
        <div className="mt-4 flex flex-wrap gap-3">
          <span className={`px-4 py-2 text-sm font-semibold text-white ${form.button_radius === "pill" ? "rounded-full" : form.button_radius === "square" ? "rounded-md" : "rounded-xl"}`} style={{ backgroundColor: form.primary_color }}>View disclosures</span>
          <span className={`border px-4 py-2 text-sm font-semibold ${form.button_radius === "pill" ? "rounded-full" : form.button_radius === "square" ? "rounded-md" : "rounded-xl"}`} style={{ borderColor: form.accent_color, color: form.secondary_color }}>Admissions</span>
        </div>
      </div>
    </section>
  );
}
