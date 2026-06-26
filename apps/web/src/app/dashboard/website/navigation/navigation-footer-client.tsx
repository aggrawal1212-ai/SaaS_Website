"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  createWebsiteFooterColumn,
  createWebsiteFooterLink,
  createWebsiteNavigationItem,
  createWebsiteQuickLink,
  createWebsiteQuickLinkGroup,
  deleteWebsiteFooterColumn,
  deleteWebsiteFooterLink,
  deleteWebsiteNavigationItem,
  deleteWebsiteQuickLink,
  deleteWebsiteQuickLinkGroup,
  fetchWebsiteFooterColumns,
  fetchWebsiteFooterLinks,
  fetchWebsiteLinkBuilderCatalog,
  fetchWebsiteNavigation,
  fetchWebsiteNavigationTree,
  fetchWebsiteQuickLinkGroups,
  fetchWebsiteQuickLinks,
  fetchWebsiteRenderPreview,
  updateWebsiteFooterColumn,
  updateWebsiteFooterLink,
  updateWebsiteNavigationItem,
  updateWebsiteQuickLink,
  updateWebsiteQuickLinkGroup,
  type WebsiteFooterColumn,
  type WebsiteFooterLink,
  type WebsiteLinkBuilderCatalog,
  type WebsiteNavigationItem,
  type WebsiteNavigationTreeItem,
  type WebsiteQuickLink,
  type WebsiteQuickLinkGroup,
  type WebsiteRecommendedFooterColumn,
  type WebsiteRecommendedNavigationItem,
  type WebsiteRecommendedQuickLinkGroup,
  type WebsiteRenderPreview,
} from "../../../../lib/website-admin";
import { StatusBadge } from "../../../../components/StatusBadge";
import { EditorAlert, confirmEditorAction } from "../../../../components/EditorFeedback";

type TabKey = "navigation" | "footer" | "quick_links";

type NavigationForm = {
  id: string | null;
  label: string;
  url: string;
  menu_area: string;
  link_type: string;
  parent: string;
  icon_key: string;
  audience: string;
  sequence: string;
  opens_new_tab: boolean;
  is_active: boolean;
};

type FooterColumnForm = {
  id: string | null;
  title: string;
  sequence: string;
  is_active: boolean;
};

type FooterLinkForm = {
  id: string | null;
  column: string;
  label: string;
  url: string;
  link_type: string;
  sequence: string;
  opens_new_tab: boolean;
  is_active: boolean;
};

type QuickGroupForm = {
  id: string | null;
  name: string;
  area: string;
  audience: string;
  sequence: string;
  is_active: boolean;
};

type QuickLinkForm = {
  id: string | null;
  group: string;
  label: string;
  url: string;
  icon_key: string;
  sequence: string;
  is_active: boolean;
};

interface BuilderState {
  catalog: WebsiteLinkBuilderCatalog;
  navigation: WebsiteNavigationItem[];
  navigationTree: Record<string, WebsiteNavigationTreeItem[]>;
  footerColumns: WebsiteFooterColumn[];
  footerLinks: WebsiteFooterLink[];
  quickGroups: WebsiteQuickLinkGroup[];
  quickLinks: WebsiteQuickLink[];
  renderPreview: WebsiteRenderPreview;
}

const defaultNavForm: NavigationForm = {
  id: null,
  label: "",
  url: "",
  menu_area: "main",
  link_type: "internal",
  parent: "",
  icon_key: "",
  audience: "public",
  sequence: "10",
  opens_new_tab: false,
  is_active: true,
};

const defaultFooterColumnForm: FooterColumnForm = {
  id: null,
  title: "",
  sequence: "10",
  is_active: true,
};

const defaultFooterLinkForm: FooterLinkForm = {
  id: null,
  column: "",
  label: "",
  url: "",
  link_type: "internal_page",
  sequence: "10",
  opens_new_tab: false,
  is_active: true,
};

const defaultQuickGroupForm: QuickGroupForm = {
  id: null,
  name: "",
  area: "homepage",
  audience: "public",
  sequence: "10",
  is_active: true,
};

const defaultQuickLinkForm: QuickLinkForm = {
  id: null,
  group: "",
  label: "",
  url: "",
  icon_key: "",
  sequence: "10",
  is_active: true,
};

function asNumber(value: string, fallback = 0): number {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function areaLabel(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

type ChoiceGroupKey = "menu_areas" | "navigation_link_types" | "footer_link_types" | "quick_link_areas" | "audiences" | "icons";

function optionLabel(catalog: WebsiteLinkBuilderCatalog | null, group: ChoiceGroupKey, key: string): string {
  const values = catalog?.[group] ?? [];
  const found = values.find((item) => item.key === key);
  return found?.label ?? areaLabel(key);
}

function flattenTree(items: WebsiteNavigationTreeItem[], depth = 0): Array<{ id: string; label: string; depth: number }> {
  return items.flatMap((item) => [
    { id: item.id, label: item.label, depth },
    ...flattenTree(item.children ?? [], depth + 1),
  ]);
}

function sortBySequence<T extends { sequence: number }>(items: T[]): T[] {
  return [...items].sort((a, b) => a.sequence - b.sequence);
}

export function NavigationFooterClient() {
  const [state, setState] = useState<BuilderState | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>("navigation");
  const [navForm, setNavForm] = useState<NavigationForm>(defaultNavForm);
  const [footerColumnForm, setFooterColumnForm] = useState<FooterColumnForm>(defaultFooterColumnForm);
  const [footerLinkForm, setFooterLinkForm] = useState<FooterLinkForm>(defaultFooterLinkForm);
  const [quickGroupForm, setQuickGroupForm] = useState<QuickGroupForm>(defaultQuickGroupForm);
  const [quickLinkForm, setQuickLinkForm] = useState<QuickLinkForm>(defaultQuickLinkForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [catalog, navigation, navigationTree, footerColumns, footerLinks, quickGroups, quickLinks, renderPreview] = await Promise.all([
        fetchWebsiteLinkBuilderCatalog(),
        fetchWebsiteNavigation(),
        fetchWebsiteNavigationTree(),
        fetchWebsiteFooterColumns(),
        fetchWebsiteFooterLinks(),
        fetchWebsiteQuickLinkGroups(),
        fetchWebsiteQuickLinks(),
        fetchWebsiteRenderPreview(),
      ]);
      setState({ catalog, navigation, navigationTree, footerColumns, footerLinks, quickGroups, quickLinks, renderPreview });
      setFooterLinkForm((current) => ({ ...current, column: current.column || footerColumns[0]?.id || "" }));
      setQuickLinkForm((current) => ({ ...current, group: current.group || quickGroups[0]?.id || "" }));
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load navigation, footer, and quick-link data from the local API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const navParents = useMemo(() => {
    if (!state) return [];
    return Object.values(state.navigationTree).flatMap((items) => flattenTree(items));
  }, [state]);

  const navigationByArea = useMemo(() => {
    const grouped: Record<string, WebsiteNavigationItem[]> = {};
    for (const item of state?.navigation ?? []) {
      grouped[item.menu_area] = [...(grouped[item.menu_area] ?? []), item];
    }
    return grouped;
  }, [state]);

  const footerLinksByColumn = useMemo(() => {
    const grouped: Record<string, WebsiteFooterLink[]> = {};
    for (const item of state?.footerLinks ?? []) {
      grouped[item.column] = [...(grouped[item.column] ?? []), item];
    }
    return grouped;
  }, [state]);

  const quickLinksByGroup = useMemo(() => {
    const grouped: Record<string, WebsiteQuickLink[]> = {};
    for (const item of state?.quickLinks ?? []) {
      grouped[item.group] = [...(grouped[item.group] ?? []), item];
    }
    return grouped;
  }, [state]);

  async function runMutation(work: () => Promise<void>, success: string, confirmMessage?: string) {
    if (confirmMessage && !confirmEditorAction(confirmMessage)) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await work();
      setMessage(success);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The requested change could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  async function saveNavigation() {
    if (!navForm.label.trim() || !navForm.url.trim()) {
      setError("Navigation label and URL are required.");
      return;
    }
    const payload = {
      label: navForm.label.trim(),
      url: navForm.url.trim(),
      menu_area: navForm.menu_area,
      link_type: navForm.link_type,
      parent: navForm.parent || null,
      icon_key: navForm.icon_key,
      audience: navForm.audience,
      sequence: asNumber(navForm.sequence, 0),
      opens_new_tab: navForm.opens_new_tab,
      is_active: navForm.is_active,
    };
    await runMutation(async () => {
      if (navForm.id) await updateWebsiteNavigationItem(navForm.id, payload);
      else await createWebsiteNavigationItem(payload);
      setNavForm(defaultNavForm);
    }, navForm.id ? "Navigation item updated." : "Navigation item created.");
  }

  async function saveFooterColumn() {
    if (!footerColumnForm.title.trim()) {
      setError("Footer column title is required.");
      return;
    }
    const payload = {
      title: footerColumnForm.title.trim(),
      sequence: asNumber(footerColumnForm.sequence, 0),
      is_active: footerColumnForm.is_active,
    };
    await runMutation(async () => {
      if (footerColumnForm.id) await updateWebsiteFooterColumn(footerColumnForm.id, payload);
      else await createWebsiteFooterColumn(payload);
      setFooterColumnForm(defaultFooterColumnForm);
    }, footerColumnForm.id ? "Footer column updated." : "Footer column created.");
  }

  async function saveFooterLink() {
    if (!footerLinkForm.column || !footerLinkForm.label.trim() || !footerLinkForm.url.trim()) {
      setError("Footer link column, label, and URL are required.");
      return;
    }
    const payload = {
      column: footerLinkForm.column,
      label: footerLinkForm.label.trim(),
      url: footerLinkForm.url.trim(),
      link_type: footerLinkForm.link_type,
      sequence: asNumber(footerLinkForm.sequence, 0),
      opens_new_tab: footerLinkForm.opens_new_tab,
      is_active: footerLinkForm.is_active,
    };
    await runMutation(async () => {
      if (footerLinkForm.id) await updateWebsiteFooterLink(footerLinkForm.id, payload);
      else await createWebsiteFooterLink(payload);
      setFooterLinkForm({ ...defaultFooterLinkForm, column: state?.footerColumns[0]?.id || "" });
    }, footerLinkForm.id ? "Footer link updated." : "Footer link created.");
  }

  async function saveQuickGroup() {
    if (!quickGroupForm.name.trim()) {
      setError("Quick-link group name is required.");
      return;
    }
    const payload = {
      name: quickGroupForm.name.trim(),
      area: quickGroupForm.area,
      audience: quickGroupForm.audience,
      sequence: asNumber(quickGroupForm.sequence, 0),
      is_active: quickGroupForm.is_active,
    };
    await runMutation(async () => {
      if (quickGroupForm.id) await updateWebsiteQuickLinkGroup(quickGroupForm.id, payload);
      else await createWebsiteQuickLinkGroup(payload);
      setQuickGroupForm(defaultQuickGroupForm);
    }, quickGroupForm.id ? "Quick-link group updated." : "Quick-link group created.");
  }

  async function saveQuickLink() {
    if (!quickLinkForm.group || !quickLinkForm.label.trim() || !quickLinkForm.url.trim()) {
      setError("Quick link group, label, and URL are required.");
      return;
    }
    const payload = {
      group: quickLinkForm.group,
      label: quickLinkForm.label.trim(),
      url: quickLinkForm.url.trim(),
      icon_key: quickLinkForm.icon_key,
      sequence: asNumber(quickLinkForm.sequence, 0),
      is_active: quickLinkForm.is_active,
    };
    await runMutation(async () => {
      if (quickLinkForm.id) await updateWebsiteQuickLink(quickLinkForm.id, payload);
      else await createWebsiteQuickLink(payload);
      setQuickLinkForm({ ...defaultQuickLinkForm, group: state?.quickGroups[0]?.id || "" });
    }, quickLinkForm.id ? "Quick link updated." : "Quick link created.");
  }

  async function applyRecommendedNavigation(items: WebsiteRecommendedNavigationItem[]) {
    await runMutation(async () => {
      for (const item of items) {
        const exists = state?.navigation.some((row) => row.label === item.label && row.url === item.url && row.menu_area === item.menu_area);
        if (!exists) await createWebsiteNavigationItem({ ...item, audience: "public", is_active: true, opens_new_tab: false });
      }
    }, "Recommended navigation items inserted where missing.");
  }

  async function applyRecommendedFooter(columns: WebsiteRecommendedFooterColumn[]) {
    await runMutation(async () => {
      for (const column of columns) {
        let existingColumn = state?.footerColumns.find((row) => row.title === column.title);
        if (!existingColumn) existingColumn = await createWebsiteFooterColumn({ title: column.title, sequence: column.sequence, is_active: true });
        for (const link of column.links) {
          const exists = state?.footerLinks.some((row) => row.column === existingColumn?.id && row.label === link.label && row.url === link.url);
          if (!exists && existingColumn) await createWebsiteFooterLink({ ...link, column: existingColumn.id, opens_new_tab: false, is_active: true });
        }
      }
    }, "Recommended footer columns and links inserted where missing.");
  }

  async function applyRecommendedQuickGroups(groups: WebsiteRecommendedQuickLinkGroup[]) {
    await runMutation(async () => {
      for (const group of groups) {
        let existingGroup = state?.quickGroups.find((row) => row.name === group.name && row.area === group.area);
        if (!existingGroup) existingGroup = await createWebsiteQuickLinkGroup({ name: group.name, area: group.area, audience: group.audience, sequence: group.sequence, is_active: true });
        for (const link of group.links) {
          const exists = state?.quickLinks.some((row) => row.group === existingGroup?.id && row.label === link.label && row.url === link.url);
          if (!exists && existingGroup) await createWebsiteQuickLink({ ...link, group: existingGroup.id, is_active: true });
        }
      }
    }, "Recommended quick-link groups inserted where missing.");
  }

  if (loading) {
    return <main className="p-6"><div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">Loading no-code navigation builder…</div></main>;
  }

  if (!state) {
    return <main className="p-6"><div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-red-800">{error || "Could not load builder data."}</div></main>;
  }

  const footerLinkCount = state.footerLinks.filter((item) => item.is_active).length;
  const quickLinkCount = state.quickLinks.filter((item) => item.is_active).length;
  const navCount = state.navigation.filter((item) => item.is_active).length;

  return (
    <main className="min-h-screen bg-slate-50 p-6">
      <header className="overflow-hidden rounded-3xl bg-gradient-to-r from-slate-950 via-blue-900 to-indigo-800 text-white shadow-sm">
        <div className="p-6 lg:p-8">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-blue-100">No-code website structure</p>
              <h1 className="mt-2 text-3xl font-bold tracking-tight">Navigation, footer and quick links</h1>
              <p className="mt-2 max-w-4xl text-sm leading-6 text-blue-50">Build public menus and shortcut links with normal form fields. Use the recommended academic samples for a university-style structure, then edit labels and URLs as needed.</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50" href="/dashboard/website">
                Builder overview
              </Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/homepage">
                Homepage preview
              </Link>
              <button className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={loadData}>
                Refresh
              </button>
            </div>
          </div>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            <HeroMetric label="Active navigation" value={navCount} helper="topbar, main, footer and mobile items" />
            <HeroMetric label="Footer links" value={footerLinkCount} helper={`${state.footerColumns.length} footer column(s)`} />
            <HeroMetric label="Quick links" value={quickLinkCount} helper={`${state.quickGroups.length} group(s)`} />
          </div>
        </div>
      </header>

      <div className="mt-5 space-y-3">
        {error ? <EditorAlert tone="error">{error}</EditorAlert> : null}
        {message ? <EditorAlert tone="success">{message}</EditorAlert> : null}
      </div>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap gap-2">
          <TabButton active={activeTab === "navigation"} onClick={() => setActiveTab("navigation")} label="Menus" />
          <TabButton active={activeTab === "footer"} onClick={() => setActiveTab("footer")} label="Footer" />
          <TabButton active={activeTab === "quick_links"} onClick={() => setActiveTab("quick_links")} label="Quick links" />
        </div>
      </section>

      {activeTab === "navigation" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
          <div className="space-y-6">
            <FormCard title={navForm.id ? "Edit menu item" : "Add menu item"} description="Use normal URLs such as /abc/notices, /abc/pages/about or an external URL.">
              <TextField label="Label" value={navForm.label} onChange={(value) => setNavForm({ ...navForm, label: value })} />
              <TextField label="URL" value={navForm.url} onChange={(value) => setNavForm({ ...navForm, url: value })} placeholder="/abc/pages/about" />
              <SelectField label="Menu area" value={navForm.menu_area} options={state.catalog.menu_areas} onChange={(value) => setNavForm({ ...navForm, menu_area: value })} />
              <SelectField label="Link type" value={navForm.link_type} options={state.catalog.navigation_link_types} onChange={(value) => setNavForm({ ...navForm, link_type: value })} />
              <SelectField label="Parent menu" value={navForm.parent} options={[{ key: "", label: "No parent / root item" }, ...navParents.map((item) => ({ key: item.id, label: `${"— ".repeat(item.depth)}${item.label}` }))]} onChange={(value) => setNavForm({ ...navForm, parent: value })} />
              <SelectField label="Icon" value={navForm.icon_key} options={[{ key: "", label: "No icon" }, ...state.catalog.icons]} onChange={(value) => setNavForm({ ...navForm, icon_key: value })} />
              <SelectField label="Audience" value={navForm.audience} options={state.catalog.audiences} onChange={(value) => setNavForm({ ...navForm, audience: value })} />
              <TextField label="Order" value={navForm.sequence} onChange={(value) => setNavForm({ ...navForm, sequence: value })} />
              <ToggleField label="Open in new tab" checked={navForm.opens_new_tab} onChange={(checked) => setNavForm({ ...navForm, opens_new_tab: checked })} />
              <ToggleField label="Active" checked={navForm.is_active} onChange={(checked) => setNavForm({ ...navForm, is_active: checked })} />
              <div className="flex flex-wrap gap-3 pt-2">
                <button disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={saveNavigation}>{navForm.id ? "Save menu item" : "Add menu item"}</button>
                <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={() => setNavForm(defaultNavForm)}>Clear</button>
              </div>
            </FormCard>
            <RecommendationCard title="Recommended academic menu" description={state.catalog.help.main_menu} onApply={() => applyRecommendedNavigation(state.catalog.recommended_navigation)} disabled={saving}>
              {state.catalog.recommended_navigation.slice(0, 10).map((item) => <SampleRow key={`${item.menu_area}-${item.label}`} title={item.label} meta={`${areaLabel(item.menu_area)} · ${item.url}`} />)}
            </RecommendationCard>
          </div>
          <div className="space-y-6">
            <StructureCard title="Current menu items" helper="Edit labels, order, active status and parent menu from here.">
              {state.catalog.menu_areas.map((area) => {
                const items = sortBySequence(navigationByArea[area.key] ?? []);
                if (!items.length) return null;
                return (
                  <div key={area.key} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                    <h3 className="font-semibold text-slate-950">{area.label}</h3>
                    <div className="mt-3 space-y-2">
                      {items.map((item) => (
                        <RecordRow
                          key={item.id}
                          title={item.label}
                          meta={`${item.url || "No URL"} · ${item.child_count} child item(s)`}
                          active={item.is_active}
                          onEdit={() => setNavForm({
                            id: item.id,
                            label: item.label,
                            url: item.url,
                            menu_area: item.menu_area,
                            link_type: item.link_type,
                            parent: item.parent ?? "",
                            icon_key: item.icon_key,
                            audience: item.audience,
                            sequence: String(item.sequence),
                            opens_new_tab: item.opens_new_tab,
                            is_active: item.is_active,
                          })}
                          onToggle={() => runMutation(async () => { await updateWebsiteNavigationItem(item.id, { is_active: !item.is_active }); }, "Navigation visibility updated.")}
                          onDelete={() => runMutation(async () => { await deleteWebsiteNavigationItem(item.id); }, "Navigation item deleted.", `Delete menu item "${item.label}"? Child links may also be affected.`)}
                        />
                      ))}
                    </div>
                  </div>
                );
              })}
            </StructureCard>
            <TreePreview tree={state.navigationTree} catalog={state.catalog} />
          </div>
        </section>
      ) : null}

      {activeTab === "footer" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
          <div className="space-y-6">
            <FormCard title={footerColumnForm.id ? "Edit footer column" : "Add footer column"} description="Footer columns group links such as Institution, Student Information, Public Information and Contact.">
              <TextField label="Column title" value={footerColumnForm.title} onChange={(value) => setFooterColumnForm({ ...footerColumnForm, title: value })} />
              <TextField label="Order" value={footerColumnForm.sequence} onChange={(value) => setFooterColumnForm({ ...footerColumnForm, sequence: value })} />
              <ToggleField label="Active" checked={footerColumnForm.is_active} onChange={(checked) => setFooterColumnForm({ ...footerColumnForm, is_active: checked })} />
              <div className="flex flex-wrap gap-3 pt-2">
                <button disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={saveFooterColumn}>{footerColumnForm.id ? "Save column" : "Add column"}</button>
                <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={() => setFooterColumnForm(defaultFooterColumnForm)}>Clear</button>
              </div>
            </FormCard>
            <FormCard title={footerLinkForm.id ? "Edit footer link" : "Add footer link"} description="Add useful public links in the selected footer column.">
              <SelectField label="Footer column" value={footerLinkForm.column} options={state.footerColumns.map((item) => ({ key: item.id, label: item.title }))} onChange={(value) => setFooterLinkForm({ ...footerLinkForm, column: value })} />
              <TextField label="Label" value={footerLinkForm.label} onChange={(value) => setFooterLinkForm({ ...footerLinkForm, label: value })} />
              <TextField label="URL" value={footerLinkForm.url} onChange={(value) => setFooterLinkForm({ ...footerLinkForm, url: value })} />
              <SelectField label="Link type" value={footerLinkForm.link_type} options={state.catalog.footer_link_types} onChange={(value) => setFooterLinkForm({ ...footerLinkForm, link_type: value })} />
              <TextField label="Order" value={footerLinkForm.sequence} onChange={(value) => setFooterLinkForm({ ...footerLinkForm, sequence: value })} />
              <ToggleField label="Open in new tab" checked={footerLinkForm.opens_new_tab} onChange={(checked) => setFooterLinkForm({ ...footerLinkForm, opens_new_tab: checked })} />
              <ToggleField label="Active" checked={footerLinkForm.is_active} onChange={(checked) => setFooterLinkForm({ ...footerLinkForm, is_active: checked })} />
              <div className="flex flex-wrap gap-3 pt-2">
                <button disabled={saving || !state.footerColumns.length} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={saveFooterLink}>{footerLinkForm.id ? "Save footer link" : "Add footer link"}</button>
                <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={() => setFooterLinkForm({ ...defaultFooterLinkForm, column: state.footerColumns[0]?.id || "" })}>Clear</button>
              </div>
            </FormCard>
            <RecommendationCard title="Recommended academic footer" description={state.catalog.help.footer} onApply={() => applyRecommendedFooter(state.catalog.recommended_footer)} disabled={saving}>
              {state.catalog.recommended_footer.map((column) => <SampleRow key={column.title} title={column.title} meta={`${column.links.length} suggested link(s)`} />)}
            </RecommendationCard>
          </div>
          <StructureCard title="Current footer" helper="Each column can be activated, hidden or removed. Remove a column only after moving important links.">
            {sortBySequence(state.footerColumns).map((column) => (
              <div key={column.id} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-slate-950">{column.title}</h3>
                    <p className="mt-1 text-xs text-slate-500">Order {column.sequence} · {footerLinksByColumn[column.id]?.length ?? 0} link(s)</p>
                  </div>
                  <StatusBadge value={column.is_active} />
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <SmallButton onClick={() => setFooterColumnForm({ id: column.id, title: column.title, sequence: String(column.sequence), is_active: column.is_active })}>Edit column</SmallButton>
                  <SmallButton onClick={() => runMutation(async () => { await updateWebsiteFooterColumn(column.id, { is_active: !column.is_active }); }, "Footer column visibility updated.")}>{column.is_active ? "Hide" : "Show"}</SmallButton>
                  <SmallButton danger onClick={() => runMutation(async () => { await deleteWebsiteFooterColumn(column.id); }, "Footer column deleted.", `Delete footer column "${column.title}"? Move important links first.`)}>Delete</SmallButton>
                </div>
                <div className="mt-4 space-y-2">
                  {sortBySequence(footerLinksByColumn[column.id] ?? []).map((link) => (
                    <RecordRow
                      key={link.id}
                      title={link.label}
                      meta={`${link.url} · ${optionLabel(state.catalog, "footer_link_types", link.link_type)}`}
                      active={link.is_active}
                      onEdit={() => setFooterLinkForm({ id: link.id, column: link.column, label: link.label, url: link.url, link_type: link.link_type, sequence: String(link.sequence), opens_new_tab: link.opens_new_tab, is_active: link.is_active })}
                      onToggle={() => runMutation(async () => { await updateWebsiteFooterLink(link.id, { is_active: !link.is_active }); }, "Footer link visibility updated.")}
                      onDelete={() => runMutation(async () => { await deleteWebsiteFooterLink(link.id); }, "Footer link deleted.", `Delete footer link "${link.label}"?`)}
                    />
                  ))}
                  {!footerLinksByColumn[column.id]?.length ? <p className="rounded-xl border border-dashed border-slate-300 bg-white p-3 text-sm text-slate-500">No links in this footer column.</p> : null}
                </div>
              </div>
            ))}
            {!state.footerColumns.length ? <p className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-5 text-sm text-slate-500">No footer columns yet. Insert the recommended footer or add a column manually.</p> : null}
          </StructureCard>
        </section>
      ) : null}

      {activeTab === "quick_links" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
          <div className="space-y-6">
            <FormCard title={quickGroupForm.id ? "Edit quick-link group" : "Add quick-link group"} description="Groups decide where the shortcuts appear: homepage, topbar, mobile, footer or student zone.">
              <TextField label="Group name" value={quickGroupForm.name} onChange={(value) => setQuickGroupForm({ ...quickGroupForm, name: value })} />
              <SelectField label="Area" value={quickGroupForm.area} options={state.catalog.quick_link_areas} onChange={(value) => setQuickGroupForm({ ...quickGroupForm, area: value })} />
              <SelectField label="Audience" value={quickGroupForm.audience} options={state.catalog.audiences} onChange={(value) => setQuickGroupForm({ ...quickGroupForm, audience: value })} />
              <TextField label="Order" value={quickGroupForm.sequence} onChange={(value) => setQuickGroupForm({ ...quickGroupForm, sequence: value })} />
              <ToggleField label="Active" checked={quickGroupForm.is_active} onChange={(checked) => setQuickGroupForm({ ...quickGroupForm, is_active: checked })} />
              <div className="flex flex-wrap gap-3 pt-2">
                <button disabled={saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={saveQuickGroup}>{quickGroupForm.id ? "Save group" : "Add group"}</button>
                <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={() => setQuickGroupForm(defaultQuickGroupForm)}>Clear</button>
              </div>
            </FormCard>
            <FormCard title={quickLinkForm.id ? "Edit quick link" : "Add quick link"} description="Shortcuts should be action-oriented: Admission, Examination, Syllabus, UGC Disclosure, Contact.">
              <SelectField label="Group" value={quickLinkForm.group} options={state.quickGroups.map((item) => ({ key: item.id, label: `${item.name} · ${areaLabel(item.area)}` }))} onChange={(value) => setQuickLinkForm({ ...quickLinkForm, group: value })} />
              <TextField label="Label" value={quickLinkForm.label} onChange={(value) => setQuickLinkForm({ ...quickLinkForm, label: value })} />
              <TextField label="URL" value={quickLinkForm.url} onChange={(value) => setQuickLinkForm({ ...quickLinkForm, url: value })} />
              <SelectField label="Icon" value={quickLinkForm.icon_key} options={[{ key: "", label: "No icon" }, ...state.catalog.icons]} onChange={(value) => setQuickLinkForm({ ...quickLinkForm, icon_key: value })} />
              <TextField label="Order" value={quickLinkForm.sequence} onChange={(value) => setQuickLinkForm({ ...quickLinkForm, sequence: value })} />
              <ToggleField label="Active" checked={quickLinkForm.is_active} onChange={(checked) => setQuickLinkForm({ ...quickLinkForm, is_active: checked })} />
              <div className="flex flex-wrap gap-3 pt-2">
                <button disabled={saving || !state.quickGroups.length} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={saveQuickLink}>{quickLinkForm.id ? "Save quick link" : "Add quick link"}</button>
                <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={() => setQuickLinkForm({ ...defaultQuickLinkForm, group: state.quickGroups[0]?.id || "" })}>Clear</button>
              </div>
            </FormCard>
            <RecommendationCard title="Recommended academic shortcuts" description={state.catalog.help.quick_links} onApply={() => applyRecommendedQuickGroups(state.catalog.recommended_quick_link_groups)} disabled={saving}>
              {state.catalog.recommended_quick_link_groups.map((group) => <SampleRow key={`${group.area}-${group.name}`} title={group.name} meta={`${areaLabel(group.area)} · ${group.links.length} suggested link(s)`} />)}
            </RecommendationCard>
          </div>
          <StructureCard title="Current quick links" helper="These feed homepage shortcut cards, mobile shortcuts and other public zones.">
            {sortBySequence(state.quickGroups).map((group) => (
              <div key={group.id} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-slate-950">{group.name}</h3>
                    <p className="mt-1 text-xs text-slate-500">{areaLabel(group.area)} · {areaLabel(group.audience)} · order {group.sequence}</p>
                  </div>
                  <StatusBadge value={group.is_active} />
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <SmallButton onClick={() => setQuickGroupForm({ id: group.id, name: group.name, area: group.area, audience: group.audience, sequence: String(group.sequence), is_active: group.is_active })}>Edit group</SmallButton>
                  <SmallButton onClick={() => runMutation(async () => { await updateWebsiteQuickLinkGroup(group.id, { is_active: !group.is_active }); }, "Quick-link group visibility updated.")}>{group.is_active ? "Hide" : "Show"}</SmallButton>
                  <SmallButton danger onClick={() => runMutation(async () => { await deleteWebsiteQuickLinkGroup(group.id); }, "Quick-link group deleted.", `Delete quick-link group "${group.name}"? Links inside this group may also be removed.`)}>Delete</SmallButton>
                </div>
                <div className="mt-4 space-y-2">
                  {sortBySequence(quickLinksByGroup[group.id] ?? []).map((link) => (
                    <RecordRow
                      key={link.id}
                      title={link.label}
                      meta={`${link.url} · ${link.icon_key || "no icon"}`}
                      active={link.is_active}
                      onEdit={() => setQuickLinkForm({ id: link.id, group: link.group, label: link.label, url: link.url, icon_key: link.icon_key, sequence: String(link.sequence), is_active: link.is_active })}
                      onToggle={() => runMutation(async () => { await updateWebsiteQuickLink(link.id, { is_active: !link.is_active }); }, "Quick link visibility updated.")}
                      onDelete={() => runMutation(async () => { await deleteWebsiteQuickLink(link.id); }, "Quick link deleted.", `Delete quick link "${link.label}"?`)}
                    />
                  ))}
                  {!quickLinksByGroup[group.id]?.length ? <p className="rounded-xl border border-dashed border-slate-300 bg-white p-3 text-sm text-slate-500">No links in this group.</p> : null}
                </div>
              </div>
            ))}
            {!state.quickGroups.length ? <p className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-5 text-sm text-slate-500">No quick-link groups yet. Insert recommended shortcuts or add a group manually.</p> : null}
          </StructureCard>
        </section>
      ) : null}

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Public render check</h2>
            <p className="mt-1 text-sm text-slate-600">The preview payload currently detects {state.renderPreview.broken_links.critical_count} critical link issue(s) and {state.renderPreview.broken_links.warning_count} warning(s).</p>
          </div>
          <StatusBadge value={state.renderPreview.broken_links.status} />
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          <MiniMetric label="Main menu roots" value={state.navigationTree.main?.length ?? 0} />
          <MiniMetric label="Footer columns" value={state.footerColumns.length} />
          <MiniMetric label="Homepage quick links" value={state.quickLinks.filter((item) => item.group_area === "homepage" && item.is_active).length} />
        </div>
      </section>
    </main>
  );
}

function HeroMetric({ label, value, helper }: { label: string; value: string | number; helper: string }) {
  return <div className="rounded-2xl bg-white/10 p-4 backdrop-blur"><p className="text-xs font-semibold uppercase tracking-wide text-blue-100">{label}</p><p className="mt-2 text-3xl font-black">{value}</p><p className="mt-1 text-xs text-blue-100">{helper}</p></div>;
}

function MiniMetric({ label, value }: { label: string; value: string | number }) {
  return <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold text-slate-950">{value}</p></div>;
}

function TabButton({ active, label, onClick }: { active: boolean; label: string; onClick: () => void }) {
  return <button className={`rounded-xl px-4 py-2 text-sm font-semibold ${active ? "bg-blue-700 text-white" : "border border-slate-300 text-slate-700 hover:border-blue-400 hover:text-blue-700"}`} onClick={onClick}>{label}</button>;
}

function FormCard({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="text-xl font-semibold text-slate-950">{title}</h2><p className="mt-1 text-sm leading-6 text-slate-600">{description}</p><div className="mt-5 space-y-4">{children}</div></div>;
}

function StructureCard({ title, helper, children }: { title: string; helper: string; children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="text-xl font-semibold text-slate-950">{title}</h2><p className="mt-1 text-sm leading-6 text-slate-600">{helper}</p><div className="mt-5 space-y-4">{children}</div></div>;
}

function RecommendationCard({ title, description, children, disabled, onApply }: { title: string; description: string; children: ReactNode; disabled: boolean; onApply: () => void }) {
  return <div className="rounded-3xl border border-blue-200 bg-blue-50 p-6"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><h2 className="text-lg font-semibold text-blue-950">{title}</h2><p className="mt-1 text-sm leading-6 text-blue-800">{description}</p></div><button disabled={disabled} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={onApply}>Insert missing samples</button></div><div className="mt-4 space-y-2">{children}</div></div>;
}

function SampleRow({ title, meta }: { title: string; meta: string }) {
  return <div className="rounded-2xl border border-blue-100 bg-white px-4 py-3"><p className="text-sm font-semibold text-slate-950">{title}</p><p className="mt-1 text-xs text-slate-500">{meta}</p></div>;
}

function TextField({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (value: string) => void; placeholder?: string }) {
  return <label className="block text-sm font-medium text-slate-700">{label}<input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={value} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} /></label>;
}

function SelectField({ label, value, options, onChange }: { label: string; value: string; options: Array<{ key: string; label: string }>; onChange: (value: string) => void }) {
  return <label className="block text-sm font-medium text-slate-700">{label}<select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={value} onChange={(event) => onChange(event.target.value)}>{options.length ? options.map((option) => <option key={option.key || "blank"} value={option.key}>{option.label}</option>) : <option value="">No option available</option>}</select></label>;
}

function ToggleField({ label, checked, onChange }: { label: string; checked: boolean; onChange: (checked: boolean) => void }) {
  return <label className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-medium text-slate-700"><span>{label}</span><input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} /></label>;
}

function SmallButton({ children, danger = false, onClick }: { children: ReactNode; danger?: boolean; onClick: () => void }) {
  return <button className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${danger ? "border-red-200 bg-red-50 text-red-700 hover:bg-red-100" : "border-slate-300 bg-white text-slate-700 hover:border-blue-300 hover:text-blue-700"}`} onClick={onClick}>{children}</button>;
}

function RecordRow({ title, meta, active, onEdit, onToggle, onDelete }: { title: string; meta: string; active: boolean; onEdit: () => void; onToggle: () => void; onDelete: () => void }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0"><p className="truncate font-semibold text-slate-950">{title}</p><p className="mt-1 truncate text-xs text-slate-500">{meta}</p></div>
        <StatusBadge value={active} />
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <SmallButton onClick={onEdit}>Edit</SmallButton>
        <SmallButton onClick={onToggle}>{active ? "Hide" : "Show"}</SmallButton>
        <SmallButton danger onClick={onDelete}>Delete</SmallButton>
      </div>
    </div>
  );
}

function TreePreview({ tree, catalog }: { tree: Record<string, WebsiteNavigationTreeItem[]>; catalog: WebsiteLinkBuilderCatalog }) {
  return (
    <StructureCard title="Public menu tree preview" helper="This shows the nested structure that will be sent to the public website renderer.">
      {catalog.menu_areas.map((area) => {
        const roots = tree[area.key] ?? [];
        if (!roots.length) return null;
        return <div key={area.key} className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><h3 className="font-semibold text-slate-950">{area.label}</h3><div className="mt-3 space-y-2">{roots.map((item) => <TreeNode key={item.id} item={item} />)}</div></div>;
      })}
    </StructureCard>
  );
}

function TreeNode({ item, depth = 0 }: { item: WebsiteNavigationTreeItem; depth?: number }) {
  return <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm" style={{ marginLeft: depth ? 16 : 0 }}><div className="flex items-center justify-between gap-3"><span className="font-medium text-slate-900">{item.label}</span><span className="truncate text-xs text-slate-500">{item.url}</span></div>{item.children?.length ? <div className="mt-2 space-y-2">{item.children.map((child) => <TreeNode key={child.id} item={child} depth={depth + 1} />)}</div> : null}</div>;
}
