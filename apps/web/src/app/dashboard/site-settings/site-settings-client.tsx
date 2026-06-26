"use client";

import Link from "next/link";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import {
  createPublicNavigationItem,
  createTenantDomain,
  deletePublicNavigationItem,
  deleteTenantDomain,
  fetchPublicNavigation,
  fetchTenantDomains,
  fetchTenantSettings,
  fetchTenantTheme,
  updatePublicNavigationItem,
  updateTenantDomain,
  updateTenantSettings,
  updateTenantTheme,
  verifyTenantDomain,
  type NavigationLinkType,
  type PublicNavigationItem,
  type TenantDomain,
  type TenantSettings,
  type TenantTheme,
} from "../../../lib/site-settings";

interface PageState {
  user: CurrentUser;
  settings: TenantSettings;
  theme: TenantTheme;
  domains: TenantDomain[];
  navigation: PublicNavigationItem[];
}

const defaultNavigationForm = {
  id: "",
  label: "",
  url: "",
  link_type: "internal" as NavigationLinkType,
  sequence: 0,
  is_active: true,
  opens_new_tab: false,
};

type NavigationForm = typeof defaultNavigationForm;

function asLanguageArray(raw: string): string[] {
  return raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function languagesToInput(languages: string[]): string {
  return languages.join(", ");
}

function parseJsonObject(raw: string): Record<string, unknown> {
  if (!raw.trim()) return {};
  const parsed = JSON.parse(raw);
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error("Custom CSS tokens must be a JSON object.");
  }
  return parsed as Record<string, unknown>;
}

export function SiteSettingsClient() {
  const [state, setState] = useState<PageState | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [savingTheme, setSavingTheme] = useState(false);
  const [savingNavigation, setSavingNavigation] = useState(false);
  const [savingDomain, setSavingDomain] = useState(false);

  const [settingsForm, setSettingsForm] = useState({
    default_language: "en",
    supported_languages: "en, hi",
    timezone: "Asia/Kolkata",
    academic_year_start_month: 7,
    public_site_enabled: true,
    search_enabled: true,
  });
  const [themeForm, setThemeForm] = useState({
    primary_color: "#1d4ed8",
    secondary_color: "#0f172a",
    accent_color: "#f59e0b",
    font_family: "Inter",
    homepage_layout_key: "default",
    custom_css: "{}",
  });
  const [navigationForm, setNavigationForm] = useState<NavigationForm>(defaultNavigationForm);
  const [domainForm, setDomainForm] = useState({ domain: "", redirect_mode: "none", make_primary: false });

  const tenant = state?.user.current_tenant ?? state?.user.memberships[0]?.tenant ?? null;
  const publicUrl = tenant ? `/${tenant.slug}` : "/";

  useEffect(() => {
    let isMounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [user, settings, theme, domains, navigation] = await Promise.all([
          fetchCurrentUser(),
          fetchTenantSettings(),
          fetchTenantTheme(),
          fetchTenantDomains(),
          fetchPublicNavigation(),
        ]);
        if (!isMounted) return;
        setState({ user, settings, theme, domains, navigation });
        setSettingsForm({
          default_language: settings.default_language,
          supported_languages: languagesToInput(settings.supported_languages),
          timezone: settings.timezone,
          academic_year_start_month: settings.academic_year_start_month,
          public_site_enabled: settings.public_site_enabled,
          search_enabled: settings.search_enabled,
        });
        setThemeForm({
          primary_color: theme.primary_color,
          secondary_color: theme.secondary_color,
          accent_color: theme.accent_color,
          font_family: theme.font_family,
          homepage_layout_key: theme.homepage_layout_key,
          custom_css: JSON.stringify(theme.custom_css ?? {}, null, 2),
        });
      } catch (err) {
        if (!isMounted) return;
        if (err instanceof ApiError) {
          setError(err.message);
          if (err.status === 401) window.location.href = "/auth/login";
        } else {
          setError("Could not load site settings from the local API.");
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    load();
    return () => {
      isMounted = false;
    };
  }, []);

  const sortedNavigation = useMemo(
    () => [...(state?.navigation ?? [])].sort((a, b) => a.sequence - b.sequence || a.label.localeCompare(b.label)),
    [state?.navigation],
  );

  async function reloadNavigation() {
    const navigation = await fetchPublicNavigation();
    setState((current) => (current ? { ...current, navigation } : current));
  }

  async function reloadDomains() {
    const domains = await fetchTenantDomains();
    setState((current) => (current ? { ...current, domains } : current));
  }

  async function handleSettingsSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingSettings(true);
    setError(null);
    setSuccess(null);
    try {
      const settings = await updateTenantSettings({
        default_language: settingsForm.default_language.trim() || "en",
        supported_languages: asLanguageArray(settingsForm.supported_languages),
        timezone: settingsForm.timezone.trim() || "Asia/Kolkata",
        academic_year_start_month: Number(settingsForm.academic_year_start_month),
        public_site_enabled: settingsForm.public_site_enabled,
        search_enabled: settingsForm.search_enabled,
      });
      setState((current) => (current ? { ...current, settings } : current));
      setSuccess("Public website settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings.");
    } finally {
      setSavingSettings(false);
    }
  }

  async function handleThemeSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingTheme(true);
    setError(null);
    setSuccess(null);
    try {
      const theme = await updateTenantTheme({
        primary_color: themeForm.primary_color,
        secondary_color: themeForm.secondary_color,
        accent_color: themeForm.accent_color,
        font_family: themeForm.font_family.trim() || "Inter",
        homepage_layout_key: themeForm.homepage_layout_key.trim() || "default",
        custom_css: parseJsonObject(themeForm.custom_css),
      });
      setState((current) => (current ? { ...current, theme } : current));
      setSuccess("Theme settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save theme.");
    } finally {
      setSavingTheme(false);
    }
  }

  async function handleDomainSubmit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    setSavingDomain(true);
    setError(null);
    setSuccess(null);
    try {
      if (!domainForm.domain.trim()) throw new Error("Domain is required.");
      await createTenantDomain({
        domain: domainForm.domain.trim(),
        redirect_mode: domainForm.redirect_mode,
        make_primary: domainForm.make_primary,
      });
      setDomainForm({ domain: "", redirect_mode: "none", make_primary: false });
      await reloadDomains();
      setSuccess("Custom domain request created. Add the DNS record, then run verification.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create domain request.");
    } finally {
      setSavingDomain(false);
    }
  }

  async function handleVerifyDomain(domain: TenantDomain) {
    setSavingDomain(true);
    setError(null);
    setSuccess(null);
    try {
      await verifyTenantDomain(domain.id);
      await reloadDomains();
      setSuccess("Domain verification check completed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify domain.");
    } finally {
      setSavingDomain(false);
    }
  }

  async function handleMakePrimary(domain: TenantDomain) {
    setSavingDomain(true);
    setError(null);
    setSuccess(null);
    try {
      await updateTenantDomain(domain.id, { make_primary: true });
      await reloadDomains();
      setSuccess("Primary domain updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update primary domain.");
    } finally {
      setSavingDomain(false);
    }
  }

  async function handleDeleteDomain(domain: TenantDomain) {
    if (!window.confirm(`Delete domain "${domain.domain}"?`)) return;
    setSavingDomain(true);
    setError(null);
    setSuccess(null);
    try {
      await deleteTenantDomain(domain.id);
      await reloadDomains();
      setSuccess("Domain deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete domain.");
    } finally {
      setSavingDomain(false);
    }
  }

  async function handleNavigationSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingNavigation(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        label: navigationForm.label.trim(),
        url: navigationForm.url.trim(),
        link_type: navigationForm.link_type,
        sequence: Number(navigationForm.sequence),
        is_active: navigationForm.is_active,
        opens_new_tab: navigationForm.opens_new_tab,
      };
      if (!payload.label || !payload.url) {
        throw new Error("Navigation label and URL are required.");
      }
      if (navigationForm.id) {
        await updatePublicNavigationItem(navigationForm.id, payload);
        setSuccess("Navigation item updated.");
      } else {
        await createPublicNavigationItem(payload);
        setSuccess("Navigation item created.");
      }
      setNavigationForm(defaultNavigationForm);
      await reloadNavigation();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save navigation item.");
    } finally {
      setSavingNavigation(false);
    }
  }

  async function handleDeleteNavigation(item: PublicNavigationItem) {
    if (!window.confirm(`Delete navigation item "${item.label}"?`)) return;
    setError(null);
    setSuccess(null);
    try {
      await deletePublicNavigationItem(item.id);
      setSuccess("Navigation item deleted.");
      await reloadNavigation();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete navigation item.");
    }
  }

  function editNavigation(item: PublicNavigationItem) {
    setNavigationForm({
      id: item.id,
      label: item.label,
      url: item.url,
      link_type: item.link_type as NavigationLinkType,
      sequence: item.sequence,
      is_active: item.is_active,
      opens_new_tab: item.opens_new_tab,
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading site settings...</p>
        </div>
      </main>
    );
  }

  if (error && !state) {
    return (
      <main className="mx-auto max-w-4xl px-6 py-10">
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Site settings could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <Link className="mt-6 inline-block rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" href="/dashboard">
            Return to dashboard
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <Link className="text-sm font-medium text-blue-700 hover:underline" href="/dashboard">← Dashboard</Link>
            <p className="mt-4 text-sm font-semibold uppercase tracking-wide text-blue-700">Advanced website configuration</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Theme, public settings, and menu</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Configure the local white-label public website for {tenant?.name ?? "the current institution"}. UGC public disclosure remains mandatory; these controls manage presentation and navigation only.
            </p>
          </div>
          <Link className="w-max rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href={publicUrl}>
            Preview public site
          </Link>
        </div>
        {(error || success) && (
          <div className={`mt-5 rounded-2xl p-4 text-sm ${error ? "border border-red-200 bg-red-50 text-red-800" : "border border-emerald-200 bg-emerald-50 text-emerald-800"}`}>
            {error || success}
          </div>
        )}
      </header>

      <section className="mt-6 grid gap-6 lg:grid-cols-[1fr_0.8fr]">
        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={handleThemeSubmit}>
          <h2 className="text-xl font-semibold text-slate-950">Brand theme</h2>
          <p className="mt-1 text-sm text-slate-600">These values are stored institution-wise and are used by the public website.</p>

          <div className="mt-5 grid gap-4 md:grid-cols-3">
            <ColorField label="Primary color" value={themeForm.primary_color} onChange={(value) => setThemeForm((form) => ({ ...form, primary_color: value }))} />
            <ColorField label="Secondary color" value={themeForm.secondary_color} onChange={(value) => setThemeForm((form) => ({ ...form, secondary_color: value }))} />
            <ColorField label="Accent color" value={themeForm.accent_color} onChange={(value) => setThemeForm((form) => ({ ...form, accent_color: value }))} />
          </div>

          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <TextField label="Font family" value={themeForm.font_family} onChange={(value) => setThemeForm((form) => ({ ...form, font_family: value }))} />
            <TextField label="Homepage layout key" value={themeForm.homepage_layout_key} onChange={(value) => setThemeForm((form) => ({ ...form, homepage_layout_key: value }))} />
          </div>

          <label className="mt-5 block">
            <span className="text-sm font-medium text-slate-700">Advanced design tokens</span>
            <textarea
              className="mt-2 min-h-40 w-full rounded-2xl border border-slate-300 px-4 py-3 font-mono text-sm outline-none focus:border-blue-500"
              value={themeForm.custom_css}
              onChange={(event) => setThemeForm((form) => ({ ...form, custom_css: event.target.value }))}
            />
          </label>

          <div className="mt-6 rounded-2xl border border-slate-200 p-4" style={{ borderColor: themeForm.primary_color }}>
            <p className="text-sm font-semibold" style={{ color: themeForm.primary_color }}>Theme preview</p>
            <h3 className="mt-2 text-2xl font-bold" style={{ color: themeForm.secondary_color }}>White-label HEI public website</h3>
            <button type="button" className="mt-4 rounded-xl px-4 py-2 text-sm font-semibold text-white" style={{ backgroundColor: themeForm.accent_color }}>
              Sample action
            </button>
          </div>

          <button className="mt-6 rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60" disabled={savingTheme} type="submit">
            {savingTheme ? "Saving theme..." : "Save theme"}
          </button>
        </form>

        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={handleSettingsSubmit}>
          <h2 className="text-xl font-semibold text-slate-950">Public website settings</h2>
          <p className="mt-1 text-sm text-slate-600">Keep the site and search enabled for UGC-aligned public disclosure access.</p>

          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <TextField label="Default language" value={settingsForm.default_language} onChange={(value) => setSettingsForm((form) => ({ ...form, default_language: value }))} />
            <TextField label="Supported languages" value={settingsForm.supported_languages} onChange={(value) => setSettingsForm((form) => ({ ...form, supported_languages: value }))} helper="Comma-separated, for example: en, hi" />
            <TextField label="Timezone" value={settingsForm.timezone} onChange={(value) => setSettingsForm((form) => ({ ...form, timezone: value }))} />
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Academic year start month</span>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-500"
                min={1}
                max={12}
                type="number"
                value={settingsForm.academic_year_start_month}
                onChange={(event) => setSettingsForm((form) => ({ ...form, academic_year_start_month: Number(event.target.value) }))}
              />
            </label>
          </div>

          <div className="mt-5 space-y-3">
            <CheckboxField label="Enable public website" checked={settingsForm.public_site_enabled} onChange={(value) => setSettingsForm((form) => ({ ...form, public_site_enabled: value }))} />
            <CheckboxField label="Enable public search" checked={settingsForm.search_enabled} onChange={(value) => setSettingsForm((form) => ({ ...form, search_enabled: value }))} />
          </div>

          <button className="mt-6 rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60" disabled={savingSettings} type="submit">
            {savingSettings ? "Saving settings..." : "Save public settings"}
          </button>

          <div className="mt-6 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Launch domains</h3>
                <p className="mt-1 text-xs text-slate-500">The platform subdomain is automatic. Add a custom domain only after the institution can update DNS.</p>
              </div>
              <Link className="text-xs font-semibold text-blue-700 underline" href="/dashboard/website/launch">Launch Centre</Link>
            </div>
            <div className="mt-3 space-y-3">
              {state?.domains.length ? state.domains.map((domain) => (
                <div key={domain.id} className="rounded-xl bg-white p-3 text-sm shadow-sm">
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <p className="font-medium text-slate-900">{domain.domain}</p>
                      <p className="text-slate-500">{domain.domain_type.replaceAll("_", " ")} · {domain.verification_status.replaceAll("_", " ")} · SSL {domain.ssl_status.replaceAll("_", " ")}{domain.is_primary ? " · primary" : ""}</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {domain.domain_type === "custom_domain" && domain.verification_status !== "verified" ? (
                        <button className="rounded-lg border border-blue-200 px-3 py-1.5 text-xs font-semibold text-blue-700 disabled:opacity-50" disabled={savingDomain} type="button" onClick={() => handleVerifyDomain(domain)}>Verify</button>
                      ) : null}
                      {domain.can_make_primary ? (
                        <button className="rounded-lg border border-emerald-200 px-3 py-1.5 text-xs font-semibold text-emerald-700 disabled:opacity-50" disabled={savingDomain} type="button" onClick={() => handleMakePrimary(domain)}>Make primary</button>
                      ) : null}
                      {domain.domain_type === "custom_domain" ? (
                        <button className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 disabled:opacity-50" disabled={savingDomain} type="button" onClick={() => handleDeleteDomain(domain)}>Delete</button>
                      ) : null}
                    </div>
                  </div>
                  {domain.domain_type === "custom_domain" ? (
                    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                      <p className="font-semibold text-slate-700">DNS records to add</p>
                      <div className="mt-2 space-y-2">
                        {domain.dns_instructions.records.map((record) => (
                          <div key={`${domain.id}-${record.type}-${record.host}`} className="rounded-lg bg-white p-2">
                            <p><span className="font-semibold">{record.type}</span> · Host: <code>{record.host}</code></p>
                            <p className="mt-1 break-all">Value: <code>{record.value}</code></p>
                            <p className="mt-1 text-slate-500">{record.purpose}</p>
                          </div>
                        ))}
                      </div>
                      {domain.failure_reason ? <p className="mt-2 text-red-700">{domain.failure_reason}</p> : null}
                    </div>
                  ) : null}
                </div>
              )) : <p className="text-sm text-slate-500">No domains configured yet.</p>}
            </div>

            <div className="mt-4 rounded-xl border border-dashed border-slate-300 bg-white p-3">
              <h4 className="text-sm font-semibold text-slate-900">Request custom domain</h4>
              <div className="mt-3 grid gap-3 md:grid-cols-[1fr_0.6fr]">
                <TextField label="Domain" value={domainForm.domain} onChange={(value) => setDomainForm((form) => ({ ...form, domain: value }))} helper="Example: www.college.edu.in" />
                <label className="block">
                  <span className="text-sm font-medium text-slate-700">Redirect mode</span>
                  <select
                    className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-500"
                    value={domainForm.redirect_mode}
                    onChange={(event) => setDomainForm((form) => ({ ...form, redirect_mode: event.target.value }))}
                  >
                    <option value="none">No redirect</option>
                    <option value="apex_to_www">Apex to www</option>
                    <option value="www_to_apex">www to apex</option>
                  </select>
                </label>
              </div>
              <div className="mt-3">
                <CheckboxField label="Make primary after verification" checked={domainForm.make_primary} onChange={(value) => setDomainForm((form) => ({ ...form, make_primary: value }))} />
              </div>
              <button className="mt-3 rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" disabled={savingDomain} type="button" onClick={() => handleDomainSubmit()}>
                {savingDomain ? "Saving domain..." : "Add domain request"}
              </button>
            </div>
          </div>
        </form>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={handleNavigationSubmit}>
          <h2 className="text-xl font-semibold text-slate-950">Public menu item</h2>
          <p className="mt-1 text-sm text-slate-600">Create institution-controlled menu and footer links for the public website.</p>

          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <TextField label="Label" value={navigationForm.label} onChange={(value) => setNavigationForm((form) => ({ ...form, label: value }))} />
            <TextField label="URL" value={navigationForm.url} onChange={(value) => setNavigationForm((form) => ({ ...form, url: value }))} helper="Example: /demo/disclosures, /demo/contact, or https://..." />
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Link type</span>
              <select
                className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-500"
                value={navigationForm.link_type}
                onChange={(event) => setNavigationForm((form) => ({ ...form, link_type: event.target.value as NavigationLinkType }))}
              >
                <option value="internal">Internal</option>
                <option value="external">External</option>
                <option value="anchor">Anchor</option>
              </select>
            </label>
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Sequence</span>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-500"
                type="number"
                value={navigationForm.sequence}
                onChange={(event) => setNavigationForm((form) => ({ ...form, sequence: Number(event.target.value) }))}
              />
            </label>
          </div>

          <div className="mt-5 space-y-3">
            <CheckboxField label="Active" checked={navigationForm.is_active} onChange={(value) => setNavigationForm((form) => ({ ...form, is_active: value }))} />
            <CheckboxField label="Open in new tab" checked={navigationForm.opens_new_tab} onChange={(value) => setNavigationForm((form) => ({ ...form, opens_new_tab: value }))} />
          </div>

          <div className="mt-6 flex flex-wrap gap-3">
            <button className="rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60" disabled={savingNavigation} type="submit">
              {savingNavigation ? "Saving menu..." : navigationForm.id ? "Update menu item" : "Add menu item"}
            </button>
            {navigationForm.id && (
              <button className="rounded-xl border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:border-slate-400" type="button" onClick={() => setNavigationForm(defaultNavigationForm)}>
                Cancel edit
              </button>
            )}
          </div>
        </form>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">Current public menu</h2>
          <div className="mt-5 overflow-hidden rounded-2xl border border-slate-200">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Seq.</th>
                  <th className="px-4 py-3">Label</th>
                  <th className="px-4 py-3">URL</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {sortedNavigation.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3 text-slate-500">{item.sequence}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{item.label}</td>
                    <td className="px-4 py-3 text-slate-600">{item.url}</td>
                    <td className="px-4 py-3 text-slate-600">{item.is_active ? "Active" : "Hidden"}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2">
                        <button className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700" type="button" onClick={() => editNavigation(item)}>Edit</button>
                        <button className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700" type="button" onClick={() => handleDeleteNavigation(item)}>Delete</button>
                      </div>
                    </td>
                  </tr>
                ))}
                {!sortedNavigation.length && (
                  <tr>
                    <td className="px-4 py-6 text-center text-slate-500" colSpan={5}>No navigation items configured yet.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  );
}

function TextField({ label, value, onChange, helper }: { label: string; value: string; onChange: (value: string) => void; helper?: string }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <input
        className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-500"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      {helper && <span className="mt-1 block text-xs text-slate-500">{helper}</span>}
    </label>
  );
}

function ColorField({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <div className="mt-2 flex gap-2">
        <input className="h-11 w-14 rounded-xl border border-slate-300" type="color" value={value} onChange={(event) => onChange(event.target.value)} />
        <input className="min-w-0 flex-1 rounded-2xl border border-slate-300 px-4 py-2.5 font-mono text-sm outline-none focus:border-blue-500" value={value} onChange={(event) => onChange(event.target.value)} />
      </div>
    </label>
  );
}

function CheckboxField({ label, checked, onChange }: { label: string; checked: boolean; onChange: (value: boolean) => void }) {
  return (
    <label className="flex items-center gap-3 rounded-2xl border border-slate-200 p-3 text-sm text-slate-700">
      <input className="h-4 w-4" checked={checked} type="checkbox" onChange={(event) => onChange(event.target.checked)} />
      {label}
    </label>
  );
}
