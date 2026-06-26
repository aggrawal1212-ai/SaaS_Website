"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  applyWebsitePreset,
  createWebsiteNavigationItem,
  fetchWebsiteConfig,
  fetchWebsiteHealth,
  fetchWebsiteOverview,
  fetchWebsitePresetPreview,
  fetchWebsitePresets,
  fetchWebsiteRenderPreview,
  reorderHomepageSections,
  updateHomepageSection,
  updateWebsiteConfig,
  type WebsiteConfigPayload,
  type WebsiteHealth,
  type WebsiteHomepageSection,
  type WebsiteOverview,
  type WebsiteRenderPreview,
  type WebsiteTemplatePreset,
  type WebsiteTemplatePresetPreview,
} from "../../../lib/website-admin";
import { StatusBadge } from "../../../components/StatusBadge";

interface WebsiteBuilderState {
  overview: WebsiteOverview;
  config: WebsiteConfigPayload;
  presets: WebsiteTemplatePreset[];
  health: WebsiteHealth;
  renderPreview: WebsiteRenderPreview;
  presetPreview: WebsiteTemplatePresetPreview | null;
}

interface SectionEditState {
  id: string;
  title: string;
  subtitle: string;
  contentJson: string;
  sourceQueryJson: string;
  layoutJson: string;
  styleJson: string;
}

function parseLanguages(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function sumValues(values: Record<string, number> | undefined): number {
  if (!values) return 0;
  return Object.values(values).reduce((total, value) => total + value, 0);
}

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

function sectionTypeLabel(sectionType: string): string {
  return sectionType.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}


function sampleJsonForLabel(label: string): Record<string, unknown> {
  if (label.toLowerCase().includes("content")) {
    return {
      items: [
        { title: "Admissions open", summary: "Short public message", url: "/notices" },
        { title: "Academic calendar", summary: "Important dates", url: "/documents" },
      ],
    };
  }
  if (label.toLowerCase().includes("source")) {
    return { limit: 6, status: "published", order: "latest" };
  }
  if (label.toLowerCase().includes("layout")) {
    return { columns: 3, card_style: "simple", show_heading: true };
  }
  return { background: "light", emphasis: "normal" };
}

function jsonStatus(value: string): { ok: boolean; message: string; preview: string } {
  try {
    const parsed = JSON.parse(value || "{}");
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { ok: false, message: "Use the required format.", preview: "" };
    }
    return { ok: true, message: "Valid format", preview: JSON.stringify(parsed, null, 2) };
  } catch (error) {
    return { ok: false, message: error instanceof Error ? error.message : "Invalid advanced format", preview: "" };
  }
}

function sectionTone(sectionType: string): string {
  if (sectionType.includes("hero")) return "from-blue-600 to-indigo-700";
  if (sectionType.includes("notice")) return "from-amber-500 to-orange-600";
  if (sectionType.includes("gallery")) return "from-fuchsia-500 to-rose-600";
  if (sectionType.includes("document") || sectionType.includes("disclosure")) return "from-emerald-500 to-teal-700";
  return "from-slate-700 to-slate-950";
}

export function WebsiteBuilderClient() {
  const [state, setState] = useState<WebsiteBuilderState | null>(null);
  const [selectedPreset, setSelectedPreset] = useState("university_classic");
  const [siteTitle, setSiteTitle] = useState("");
  const [tagline, setTagline] = useState("");
  const [defaultLanguage, setDefaultLanguage] = useState("en");
  const [enabledLanguages, setEnabledLanguages] = useState("en, hi");
  const [navLabel, setNavLabel] = useState("");
  const [navUrl, setNavUrl] = useState("");
  const [navArea, setNavArea] = useState("main");
  const [editingSection, setEditingSection] = useState<SectionEditState | null>(null);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [showMoreWebsiteTools, setShowMoreWebsiteTools] = useState(false);

  async function loadData(presetKey?: string) {
    setLoading(true);
    setError(null);
    try {
      const [overview, config, presets, health, renderPreview] = await Promise.all([
        fetchWebsiteOverview(),
        fetchWebsiteConfig(),
        fetchWebsitePresets(),
        fetchWebsiteHealth(),
        fetchWebsiteRenderPreview(),
      ]);
      const effectivePreset = presetKey || config.default_template_key || presets[0]?.key || "university_classic";
      const presetPreview = effectivePreset ? await fetchWebsitePresetPreview(effectivePreset) : null;
      setState({ overview, config, presets, health, renderPreview, presetPreview });
      setSelectedPreset(effectivePreset);
      setSiteTitle(config.site_title);
      setTagline(config.tagline);
      setDefaultLanguage(config.default_language);
      setEnabledLanguages((config.enabled_languages ?? []).join(", "));
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load website builder.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const counts = state?.overview.counts ?? {};
  async function handlePresetChange(value: string) {
    setSelectedPreset(value);
    if (!state) return;
    try {
      const preview = await fetchWebsitePresetPreview(value);
      setState({ ...state, presetPreview: preview });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load preset preview.");
    }
  }

  async function handleSaveConfig() {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await updateWebsiteConfig({
        site_title: siteTitle,
        tagline,
        default_language: defaultLanguage,
        enabled_languages: parseLanguages(enabledLanguages),
      });
      await loadData(selectedPreset);
      setMessage("Website identity saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save website configuration.");
    } finally {
      setSaving(false);
    }
  }

  async function handleApplyPreset(forceUpdateExisting = false) {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await applyWebsitePreset(selectedPreset, forceUpdateExisting);
      await loadData(selectedPreset);
      setMessage(`Preset applied.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not apply website preset.");
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateNavigationItem() {
    if (!navLabel.trim() || !navUrl.trim()) {
      setError("Navigation label and URL are required.");
      return;
    }
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await createWebsiteNavigationItem({
        label: navLabel.trim(),
        url: navUrl.trim(),
        menu_area: navArea,
        link_type: navUrl.startsWith("http") ? "external_url" : navUrl.startsWith("#") ? "anchor" : "internal",
        sequence: (state?.renderPreview.navigation[navArea]?.length ?? 0) + 1,
        is_active: true,
        opens_new_tab: navUrl.startsWith("http"),
      });
      setNavLabel("");
      setNavUrl("");
      await loadData(selectedPreset);
      setMessage("Navigation item created.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create navigation item.");
    } finally {
      setSaving(false);
    }
  }


  function startEditSection(section: WebsiteHomepageSection) {
    setEditingSection({
      id: section.id,
      title: section.title,
      subtitle: section.subtitle,
      contentJson: formatJson(section.content),
      sourceQueryJson: formatJson(section.source_query),
      layoutJson: formatJson(section.layout),
      styleJson: formatJson(section.style),
    });
  }

  async function handleSaveSection() {
    if (!editingSection) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await updateHomepageSection(editingSection.id, {
        title: editingSection.title,
        subtitle: editingSection.subtitle,
        content: parseJsonObject(editingSection.contentJson, "Content"),
        source_query: parseJsonObject(editingSection.sourceQueryJson, "Source query"),
        layout: parseJsonObject(editingSection.layoutJson, "Layout"),
        style: parseJsonObject(editingSection.styleJson, "Style"),
      });
      setEditingSection(null);
      await loadData(selectedPreset);
      setMessage("Homepage section saved and validated.");
    } catch (err) {
      setError(err instanceof ApiError || err instanceof Error ? err.message : "Could not save homepage section.");
    } finally {
      setSaving(false);
    }
  }

  async function handleSectionMove(section: WebsiteHomepageSection, direction: -1 | 1) {
    if (!state) return;
    const sections = [...state.renderPreview.homepage_sections].sort((a, b) => a.sequence - b.sequence);
    const index = sections.findIndex((item) => item.id === section.id);
    const targetIndex = index + direction;
    if (index < 0 || targetIndex < 0 || targetIndex >= sections.length) return;
    const swapped = [...sections];
    [swapped[index], swapped[targetIndex]] = [swapped[targetIndex], swapped[index]];
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await reorderHomepageSections(swapped.map((item, order) => ({ id: item.id, sequence: (order + 1) * 10 })));
      await loadData(selectedPreset);
      setMessage("Homepage section order updated.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reorder homepage sections.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleSection(section: WebsiteHomepageSection) {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await reorderHomepageSections([{ id: section.id, sequence: section.sequence, is_active: !section.is_active }]);
      await loadData(selectedPreset);
      setMessage(`${section.title || section.section_key} ${section.is_active ? "disabled" : "enabled"}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update section visibility.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
          <div className="h-2 bg-gradient-to-r from-blue-600 via-fuchsia-500 to-amber-400" />
          <div className="p-8">
            <p className="text-sm font-medium text-slate-600">Loading website builder...</p>
          </div>
        </div>
      </main>
    );
  }

  if (!state) {
    return (
      <main className="mx-auto max-w-5xl px-6 py-8">
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Website builder could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <button className="mt-5 rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={() => loadData()}>
            Retry
          </button>
        </div>
      </main>
    );
  }

  const mainNavigation = state.renderPreview.navigation.main ?? [];
  const topbarNavigation = state.renderPreview.navigation.topbar ?? [];
  const footerLinks = state.renderPreview.footer.flatMap((column) => column.links.map((link) => ({ ...link, column: column.title })));
  const quickLinks = state.renderPreview.quick_link_groups.flatMap((group) => group.links.map((link) => ({ ...link, group: group.name })));
  const homepageSections = [...state.renderPreview.homepage_sections].sort((a, b) => a.sequence - b.sequence);
  const activeSections = homepageSections.filter((section) => section.is_active).length;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        <div className="bg-gradient-to-r from-blue-700 via-indigo-700 to-fuchsia-600 px-6 py-7 text-white">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-blue-100">Website builder</p>
              <h1 className="mt-1 text-3xl font-bold tracking-tight">Public website workspace</h1>
              <p className="mt-2 max-w-3xl text-sm text-blue-50">
                Edit the institution website, homepage, pages, media and menus.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50" href="/dashboard/website/setup">
                Start Website
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/pages">
                Pages
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/homepage/sections">
                Homepage
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/media">
                Documents & gallery
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/navigation">
                Menus
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/launch">
                Launch
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href={`/${state.config.tenant_slug}`}>
                Public site
              </Link>
              <button className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={() => setShowMoreWebsiteTools((current) => !current)} type="button">
                {showMoreWebsiteTools ? "Hide tools" : "More tools"}
              </button>
            </div>
          </div>
          {showMoreWebsiteTools ? (
            <div className="mt-5 flex flex-wrap gap-3 border-t border-white/20 pt-4">
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/branding">Branding</Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/features">Feature library</Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/blocks">Reusable blocks</Link>
              <button className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={() => loadData(selectedPreset)} type="button">Refresh</button>
            </div>
          ) : null}
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <WebsiteActionTile title="Start structure" body="Choose a sample website or blank structure." href="/dashboard/website/setup" action="Start" primary />
        <WebsiteActionTile title="Edit pages" body="Manage institutional pages and public content." href="/dashboard/website/pages" action="Open pages" />
        <WebsiteActionTile title="Homepage" body="Arrange sections visible on the front page." href="/dashboard/website/homepage/sections" action="Edit homepage" />
        <WebsiteActionTile title="Media" body="Maintain documents, images and gallery items." href="/dashboard/media" action="Open media" />
      </section>

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <MetricCard label="Content records" value={sumValues(counts)} helper="managed items" />
        <MetricCard label="Homepage" value={`${activeSections}/${homepageSections.length}`} helper="active sections" />
        <MetricCard label="Main menu" value={mainNavigation.length} helper="links" />
        <MetricCard label="Footer" value={footerLinks.length} helper="links" />
      </section>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">Website identity</h2>
              <p className="mt-1 text-sm text-slate-600">Institution public identity and language defaults.</p>
            </div>
            <StatusBadge value={state.health.status} />
          </div>
          <div className="mt-5 space-y-4">
            <Field label="Site title" value={siteTitle} onChange={setSiteTitle} />
            <Field label="Tagline" value={tagline} onChange={setTagline} />
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Default language" value={defaultLanguage} onChange={setDefaultLanguage} />
              <Field label="Enabled languages" value={enabledLanguages} onChange={setEnabledLanguages} />
            </div>
            <button disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400" onClick={handleSaveConfig}>
              {saving ? "Saving..." : "Save website config"}
            </button>
          </div>
        </div>

        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
          <h2 className="text-xl font-semibold text-slate-950">Template and preview</h2>
          <p className="mt-1 text-sm text-slate-600">
            Apply a saved visual preset when required.
          </p>
          <div className="mt-5 grid gap-4 md:grid-cols-[1fr_auto_auto]">
            <select className="rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={selectedPreset} onChange={(event) => handlePresetChange(event.target.value)}>
              {state.presets.map((preset) => (
                <option key={preset.key} value={preset.key}>{preset.name} ({preset.key})</option>
              ))}
            </select>
            <button disabled={saving} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400" onClick={() => handleApplyPreset(false)}>
              Apply safely
            </button>
            <button disabled={saving} className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-800 hover:bg-amber-50 disabled:cursor-not-allowed disabled:text-slate-400" onClick={() => handleApplyPreset(true)}>
              Re-apply defaults
            </button>
          </div>
          {state.presetPreview ? (
            <div className="mt-5 grid gap-3 md:grid-cols-5">
              <MetricCard label="Navigation" value={state.presetPreview.record_counts.navigation ?? 0} helper="items" compact />
              <MetricCard label="Homepage" value={state.presetPreview.record_counts.homepage_sections ?? 0} helper="sections" compact />
              <MetricCard label="Footer" value={state.presetPreview.record_counts.footer_links ?? 0} helper="links" compact />
              <MetricCard label="Page types" value={state.presetPreview.record_counts.page_types ?? 0} helper="sheet formats" compact />
              <MetricCard label="Institution" value={state.presetPreview.institution_type} helper="preset target" compact />
            </div>
          ) : null}
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Homepage section builder</h2>
            <p className="mt-1 text-sm text-slate-600">Enable, disable, reorder and edit homepage sections.</p>
          </div>
          <StatusBadge value={`${activeSections}/${homepageSections.length} active`} />
        </div>
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          <div className="space-y-4">
            {homepageSections.length ? homepageSections.map((section, index) => (
              <SectionCard
                key={section.id}
                section={section}
                index={index}
                total={homepageSections.length}
                saving={saving}
                onEdit={() => startEditSection(section)}
                onToggle={() => handleToggleSection(section)}
                onMoveUp={() => handleSectionMove(section, -1)}
                onMoveDown={() => handleSectionMove(section, 1)}
              />
            )) : (
              <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No homepage sections configured. Apply a preset to create starter sections.</p>
            )}
          </div>
          <div className="rounded-3xl border border-slate-200 bg-slate-50 p-5">
            <h3 className="text-lg font-semibold text-slate-950">Section editor</h3>
            {editingSection ? (
              <div className="mt-4 space-y-4">
                <Field label="Title" value={editingSection.title} onChange={(value) => setEditingSection({ ...editingSection, title: value })} />
                <Field label="Subtitle" value={editingSection.subtitle} onChange={(value) => setEditingSection({ ...editingSection, subtitle: value })} />
                <JsonField label="Content — Advanced Developer Format" value={editingSection.contentJson} onChange={(value) => setEditingSection({ ...editingSection, contentJson: value })} />
                <JsonField label="Source query — Advanced Developer Format" value={editingSection.sourceQueryJson} onChange={(value) => setEditingSection({ ...editingSection, sourceQueryJson: value })} />
                <JsonField label="Layout — Advanced Developer Format" value={editingSection.layoutJson} onChange={(value) => setEditingSection({ ...editingSection, layoutJson: value })} />
                <JsonField label="Style — Advanced Developer Format" value={editingSection.styleJson} onChange={(value) => setEditingSection({ ...editingSection, styleJson: value })} />
                <div className="flex flex-wrap gap-3">
                  <button disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400" onClick={handleSaveSection}>
                    Save section
                  </button>
                  <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-white" onClick={() => setEditingSection(null)}>
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <div className="mt-4 rounded-2xl border border-dashed border-slate-300 bg-white p-5 text-sm text-slate-600">
                Select a section to edit its content and display settings.
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.85fr_1.15fr]">
        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
          <h2 className="text-xl font-semibold text-slate-950">Navigation builder</h2>
          <p className="mt-1 text-sm text-slate-600">Create topbar or main-menu links. Advanced settings still support nested items, menu areas, audience flags, time windows, website-area dependency, pages and documents.</p>
          <div className="mt-5 space-y-4">
            <Field label="Label" value={navLabel} onChange={setNavLabel} />
            <Field label="URL" value={navUrl} onChange={setNavUrl} placeholder={`/${state.config.tenant_slug}/notices`} />
            <label className="block text-sm font-medium text-slate-700">
              Menu area
              <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={navArea} onChange={(event) => setNavArea(event.target.value)}>
                <option value="main">Main menu</option>
                <option value="topbar">Topbar</option>
                <option value="footer">Footer</option>
                <option value="sidebar">Sidebar</option>
                <option value="mobile_quick">Mobile quick</option>
              </select>
            </label>
            <button disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400" onClick={handleCreateNavigationItem}>
              Add navigation item
            </button>
          </div>
        </div>

        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
          <h2 className="text-xl font-semibold text-slate-950">Current navigation tree</h2>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <TreePanel title="Main menu" items={mainNavigation} />
            <TreePanel title="Topbar" items={topbarNavigation} />
          </div>
        </div>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-3">
        <SummaryCard title="Footer renderer" empty="No footer links configured." items={footerLinks.map((item) => ({
          key: item.id,
          title: item.label,
          meta: `${item.column} · ${item.link_type}`,
          status: item.is_active,
        }))} />
        <SummaryCard title="Homepage quick links" empty="No quick links configured." items={quickLinks.map((item) => ({
          key: item.id,
          title: item.label,
          meta: item.group,
          status: item.is_active,
        }))} />
        <SummaryCard title="Section data health" empty="No validation messages." items={homepageSections.flatMap((section) => [
          ...((section.rendered_content?.validation.errors ?? []).map((text, index) => ({ key: `${section.id}-e-${index}`, title: section.title || section.section_key, meta: text, status: false }))),
          ...((section.rendered_content?.validation.warnings ?? []).map((text, index) => ({ key: `${section.id}-w-${index}`, title: section.title || section.section_key, meta: text, status: true }))),
        ])} />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Public preview and link status</h2>
            <p className="mt-1 text-sm text-slate-600">Review public menus, homepage sections, quick links, footer and link status.</p>
          </div>
          <StatusBadge value={state.renderPreview.broken_links.status} />
        </div>
        <div className="mt-5 grid gap-4 md:grid-cols-3">
          <MetricCard label="Critical links" value={state.renderPreview.broken_links.critical_count} helper="must fix" />
          <MetricCard label="Warnings" value={state.renderPreview.broken_links.warning_count} helper="review" />
          <MetricCard label="Rendered items" value={homepageSections.reduce((total, section) => total + (section.rendered_content?.item_count ?? 0), 0)} helper="previewed" />
        </div>
        <div className="mt-5 space-y-3">
          {state.renderPreview.broken_links.issues.slice(0, 6).map((issue) => (
            <div key={`${issue.source}-${issue.id}-${issue.message}`} className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <span className="font-semibold">{issue.label}</span> · {issue.source} · {issue.message}
            </div>
          ))}
          {!state.renderPreview.broken_links.issues.length ? (
            <p className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">No broken public links detected.</p>
          ) : null}
        </div>
      </section>
    </main>
  );
}

function Field({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (value: string) => void; placeholder?: string }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={value} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

function JsonField({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  const sample = JSON.stringify(sampleJsonForLabel(label), null, 2);
  const status = jsonStatus(value);
  return (
    <div className="block text-sm font-medium text-slate-700">
      <div className="flex items-center justify-between gap-3">
        <span>{label}</span>
        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${status.ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>{status.message}</span>
      </div>
      <textarea className="mt-2 min-h-28 w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs text-slate-900" value={value} onChange={(event) => onChange(event.target.value)} />
      <details className="mt-2 rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-600">
        <summary className="cursor-pointer font-semibold text-slate-800">Show advanced format help</summary>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <div>
            <p className="font-semibold text-slate-700">Sample format</p>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-50 p-3 font-mono text-[11px] leading-5 text-slate-800">{sample}</pre>
          </div>
          <div>
            <p className="font-semibold text-slate-700">Current preview</p>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-50 p-3 font-mono text-[11px] leading-5 text-slate-800">{status.ok ? status.preview : "Fix the format to see preview."}</pre>
          </div>
        </div>
      </details>
    </div>
  );
}

function MetricCard({ label, value, helper, compact = false }: { label: string; value: string | number; helper: string; compact?: boolean }) {
  return (
    <div className={`rounded-[1.5rem] border border-white/80 bg-white/90 shadow-sm backdrop-blur ${compact ? "p-4" : "p-5"}`}>
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 truncate text-2xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function WebsiteActionTile({ title, body, href, action, primary = false }: { title: string; body: string; href: string; action: string; primary?: boolean }) {
  return (
    <Link className={`group rounded-[1.75rem] border p-5 shadow-sm backdrop-blur hover:-translate-y-0.5 hover:shadow-md ${primary ? "border-blue-200 bg-blue-50/90" : "border-white/80 bg-white/90"}`} href={href}>
      <h2 className="font-semibold text-slate-950 group-hover:text-blue-800">{title}</h2>
      <p className="mt-2 text-sm leading-6 text-slate-600">{body}</p>
      <p className="mt-4 text-sm font-semibold text-blue-700">{action} →</p>
    </Link>
  );
}

function SummaryCard({ title, empty, items }: { title: string; empty: string; items: Array<{ key: string; title: string; meta: string; status: boolean }> }) {
  return (
    <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
      <h2 className="text-lg font-semibold text-slate-950">{title}</h2>
      <div className="mt-4 space-y-3">
        {items.length ? items.slice(0, 8).map((item) => (
          <div className="rounded-2xl border border-slate-200 p-4" key={item.key}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-medium text-slate-900">{item.title}</p>
                <p className="mt-1 text-sm text-slate-500">{item.meta}</p>
              </div>
              <StatusBadge value={item.status} />
            </div>
          </div>
        )) : <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">{empty}</p>}
      </div>
    </div>
  );
}

function SectionCard({
  section,
  index,
  total,
  saving,
  onEdit,
  onToggle,
  onMoveUp,
  onMoveDown,
}: {
  section: WebsiteHomepageSection;
  index: number;
  total: number;
  saving: boolean;
  onEdit: () => void;
  onToggle: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
}) {
  const errors = section.rendered_content?.validation.errors ?? section.validation?.errors ?? [];
  const warnings = section.rendered_content?.validation.warnings ?? section.validation?.warnings ?? [];
  return (
    <article className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
      <div className={`h-2 bg-gradient-to-r ${sectionTone(section.section_type)}`} />
      <div className="p-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{section.sequence} · {section.section_key}</p>
            <h3 className="mt-1 text-lg font-semibold text-slate-950">{section.title || sectionTypeLabel(section.section_type)}</h3>
            <p className="mt-1 text-sm text-slate-600">{sectionTypeLabel(section.section_type)} · {section.source_type.replaceAll("_", " ")}</p>
          </div>
          <StatusBadge value={section.is_active} />
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <MiniStat label="Rendered" value={section.rendered_content?.item_count ?? 0} />
          <MiniStat label="Errors" value={errors.length} />
          <MiniStat label="Warnings" value={warnings.length} />
        </div>
        {errors.length || warnings.length ? (
          <div className="mt-4 space-y-2">
            {errors.map((text) => <p key={text} className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">{text}</p>)}
            {warnings.map((text) => <p key={text} className="rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">{text}</p>)}
          </div>
        ) : null}
        <div className="mt-4 flex flex-wrap gap-2">
          <button disabled={saving || index === 0} className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-400" onClick={onMoveUp}>Move up</button>
          <button disabled={saving || index === total - 1} className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-400" onClick={onMoveDown}>Move down</button>
          <button disabled={saving} className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-400" onClick={onToggle}>{section.is_active ? "Disable" : "Enable"}</button>
          <button disabled={saving} className="rounded-xl bg-slate-950 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400" onClick={onEdit}>Edit details</button>
        </div>
      </div>
    </article>
  );
}

function MiniStat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-2xl bg-slate-50 p-3">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-lg font-bold text-slate-950">{value}</p>
    </div>
  );
}

function TreePanel({ title, items }: { title: string; items: Array<{ id: string; label: string; url: string; children?: Array<{ id: string; label: string; url: string }> }> }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <h3 className="font-semibold text-slate-900">{title}</h3>
      <div className="mt-3 space-y-3">
        {items.length ? items.map((item) => (
          <div key={item.id} className="rounded-xl bg-slate-50 p-3">
            <p className="font-medium text-slate-900">{item.label}</p>
            <p className="mt-1 truncate text-xs text-slate-500">{item.url}</p>
            {item.children?.length ? (
              <div className="mt-2 space-y-1 border-l border-slate-300 pl-3">
                {item.children.map((child) => (
                  <p key={child.id} className="text-xs text-slate-600">{child.label} · {child.url}</p>
                ))}
              </div>
            ) : null}
          </div>
        )) : <p className="rounded-xl border border-dashed border-slate-300 p-3 text-sm text-slate-500">No items configured.</p>}
      </div>
    </div>
  );
}
