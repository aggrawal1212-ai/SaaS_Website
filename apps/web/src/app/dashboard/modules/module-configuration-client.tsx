"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  fetchTenantModuleSummary,
  fetchTenantModules,
  updateTenantModule,
  type TenantModuleItem,
  type TenantModuleSummary,
} from "../../../lib/module-admin";
import { StatusBadge } from "../../../components/StatusBadge";
import { isFutureModuleCode, moduleScopeLabel } from "../../../lib/product-ux";

const CATEGORY_LABELS: Record<string, string> = {
  core: "Core foundation",
  compliance: "Compliance",
  academic: "Academic website/future modules",
  admissions: "Future admissions management",
  payments: "Payments",
  erp: "Future ERP / operations",
  communication: "Communication",
  other: "Other",
};

function formatCategory(category: string): string {
  return CATEGORY_LABELS[category] ?? category.replaceAll("_", " ");
}

function stringifySettings(settings: Record<string, unknown>): string {
  return JSON.stringify(settings ?? {}, null, 2);
}

function parseSettings(text: string): Record<string, unknown> {
  const trimmed = text.trim();
  if (!trimmed) return {};
  const parsed = JSON.parse(trimmed);
  if (parsed === null || Array.isArray(parsed) || typeof parsed !== "object") {
    throw new Error("Settings must be a JSON object.");
  }
  return parsed as Record<string, unknown>;
}

export function ModuleConfigurationClient() {
  const [modules, setModules] = useState<TenantModuleItem[]>([]);
  const [summary, setSummary] = useState<TenantModuleSummary | null>(null);
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [settingsText, setSettingsText] = useState("{}");
  const [loading, setLoading] = useState(true);
  const [savingCode, setSavingCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [moduleRows, moduleSummary] = await Promise.all([
        fetchTenantModules(),
        fetchTenantModuleSummary(),
      ]);
      setModules(moduleRows);
      setSummary(moduleSummary);
      if (!selectedCode && moduleRows.length > 0) {
        setSelectedCode(moduleRows[0].module.code);
        setSettingsText(stringifySettings(moduleRows[0].settings));
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load module configuration from the local API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const categories = useMemo(() => {
    return Array.from(new Set(modules.map((item) => item.module.category))).sort();
  }, [modules]);

  const filteredModules = useMemo(() => {
    const lower = query.trim().toLowerCase();
    return modules.filter((item) => {
      const matchesCategory = category === "all" || item.module.category === category;
      const matchesQuery = !lower || [item.module.code, item.module.name, item.module.description, item.module.category]
        .join(" ")
        .toLowerCase()
        .includes(lower);
      return matchesCategory && matchesQuery;
    });
  }, [modules, category, query]);

  const selected = useMemo(() => {
    return modules.find((item) => item.module.code === selectedCode) ?? null;
  }, [modules, selectedCode]);
  const selectedIsFutureModule = selected ? isFutureModuleCode(selected.module.code) : false;

  function selectModule(item: TenantModuleItem) {
    setSelectedCode(item.module.code);
    setSettingsText(stringifySettings(item.settings));
    setError(null);
    setMessage(null);
  }

  async function refreshOne(moduleCode: string, updated: TenantModuleItem) {
    setModules((current) => current.map((item) => item.module.code === moduleCode ? updated : item));
    const moduleSummary = await fetchTenantModuleSummary();
    setSummary(moduleSummary);
    setSelectedCode(updated.module.code);
    setSettingsText(stringifySettings(updated.settings));
  }

  async function handleToggle(item: TenantModuleItem) {
    if (item.module.is_core) {
      setError("Core features are mandatory and cannot be disabled.");
      return;
    }
    if (isFutureModuleCode(item.module.code)) {
      setError(`${item.module.name} is not available for this institution.`);
      return;
    }
    setSavingCode(item.module.code);
    setError(null);
    setMessage(null);
    try {
      const updated = await updateTenantModule(item.module.code, { is_enabled: !item.is_enabled });
      await refreshOne(item.module.code, updated);
      setMessage(`${updated.module.name} ${updated.is_enabled ? "enabled" : "disabled"}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update module state.");
    } finally {
      setSavingCode(null);
    }
  }

  async function handleSaveSettings() {
    if (!selected) return;
    setSavingCode(selected.module.code);
    setError(null);
    setMessage(null);
    try {
      const parsedSettings = parseSettings(settingsText);
      const updated = await updateTenantModule(selected.module.code, { settings: parsedSettings });
      await refreshOne(selected.module.code, updated);
      setMessage(`Settings saved for ${updated.module.name}.`);
    } catch (err) {
      if (err instanceof ApiError) setError(err.message);
      else if (err instanceof Error) setError(err.message);
      else setError("Could not save module settings.");
    } finally {
      setSavingCode(null);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading module configuration...</p>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Institution features</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Feature access overview</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-600">
            Review website features available to this institution. Platform-controlled features cannot be changed from this screen.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard">
            Dashboard
          </Link>
          <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" onClick={loadData}>
            Refresh
          </button>
        </div>
      </header>

      {summary ? (
        <section className="mt-6 grid gap-4 md:grid-cols-5">
          <MetricCard label="Total features" value={summary.total} helper="Available records" />
          <MetricCard label="Core features" value={summary.core_total} helper="Always enabled" />
          <MetricCard label="Optional features" value={summary.optional_total} helper="Platform controlled" />
          <MetricCard label="Enabled" value={summary.enabled_total} helper="Available now" />
          <MetricCard label="Unavailable" value={summary.disabled_optional_total} helper="Not selected" />
        </section>
      ) : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">Feature catalog</h2>
              <p className="mt-1 text-sm text-slate-600">Only selected website-builder features should be visible to institution users.</p>
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-blue-500"
                placeholder="Search features..."
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
              <select
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-blue-500"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
              >
                <option value="all">All categories</option>
                {categories.map((item) => (
                  <option key={item} value={item}>{formatCategory(item)}</option>
                ))}
              </select>
            </div>
          </div>

          {error ? <Alert tone="error" text={error} /> : null}
          {message ? <Alert tone="success" text={message} /> : null}

          <div className="mt-5 overflow-hidden rounded-2xl border border-slate-200">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Feature</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">State</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredModules.map((item) => (
                  <tr
                    key={item.id}
                    className={`cursor-pointer hover:bg-slate-50 ${selectedCode === item.module.code ? "bg-blue-50/60" : ""}`}
                    onClick={() => selectModule(item)}
                  >
                    <td className="px-4 py-3 align-top">
                      <p className="font-semibold text-slate-950">{item.module.name}</p>
                      <p className="mt-1 font-mono text-xs text-slate-500">{item.module.code}</p>
                      {item.module.description ? <p className="mt-1 text-xs text-slate-500">{item.module.description}</p> : null}
                      {isFutureModuleCode(item.module.code) ? <p className="mt-2 inline-flex rounded-full border border-amber-200 bg-amber-50 px-2 py-1 text-xs font-semibold text-amber-800">Unavailable</p> : null}
                    </td>
                    <td className="px-4 py-3 align-top text-slate-600">{formatCategory(item.module.category)}</td>
                    <td className="px-4 py-3 align-top">
                      <div className="flex flex-col gap-2">
                        <StatusBadge value={isFutureModuleCode(item.module.code) ? "future_not_enabled" : item.is_enabled ? "enabled" : "disabled"} />
                        {item.module.is_core ? <span className="text-xs font-medium text-amber-700">Mandatory core</span> : null}
                        {isFutureModuleCode(item.module.code) ? <span className="text-xs font-medium text-amber-700">Future scope</span> : null}
                      </div>
                    </td>
                    <td className="px-4 py-3 align-top text-right" onClick={(event) => event.stopPropagation()}>
                      <button
                        className={`rounded-xl px-3 py-2 text-xs font-semibold ${item.module.is_core || isFutureModuleCode(item.module.code) ? "cursor-not-allowed bg-slate-100 text-slate-400" : item.is_enabled ? "bg-red-50 text-red-700 hover:bg-red-100" : "bg-blue-700 text-white hover:bg-blue-800"}`}
                        disabled={item.module.is_core || isFutureModuleCode(item.module.code) || savingCode === item.module.code}
                        onClick={() => handleToggle(item)}
                      >
                        {item.module.is_core ? "Locked" : isFutureModuleCode(item.module.code) ? "Future" : item.is_enabled ? "Disable" : "Enable"}
                      </button>
                    </td>
                  </tr>
                ))}
                {filteredModules.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-sm text-slate-500">No modules match the current filter.</td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </div>

        <aside className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          {selected ? (
            <>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Selected module</p>
                  <h2 className="mt-1 text-2xl font-bold text-slate-950">{selected.module.name}</h2>
                  <p className="mt-1 font-mono text-xs text-slate-500">{selected.module.code}</p>
                </div>
                <StatusBadge value={selectedIsFutureModule ? "future_not_enabled" : selected.is_enabled ? "enabled" : "disabled"} />
              </div>
              <div className="mt-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                {selectedIsFutureModule ? moduleScopeLabel(selected.module.code, selected.module.category) : selected.safety_note}
              </div>
              <dl className="mt-5 grid gap-3 text-sm">
                <InfoRow label="Category" value={formatCategory(selected.module.category)} />
                <InfoRow label="Core module" value={selected.module.is_core ? "Yes" : "No"} />
                <InfoRow label="Scope" value={moduleScopeLabel(selected.module.code, selected.module.category)} />
                <InfoRow label="Can disable" value={selected.can_disable && !selectedIsFutureModule ? "Yes" : "No"} />
                <InfoRow label="Enabled at" value={selected.enabled_at ? new Date(selected.enabled_at).toLocaleString() : "Not enabled by tenant"} />
              </dl>

              <div className="mt-6">
                <label className="text-sm font-semibold text-slate-900" htmlFor="module-settings-json">Module settings JSON</label>
                <p className="mt-1 text-xs text-slate-500">
                  Local placeholder for per-module configuration. Keep this as a JSON object.
                </p>
                <textarea
                  id="module-settings-json"
                  className="mt-3 h-64 w-full rounded-2xl border border-slate-300 px-3 py-3 font-mono text-sm text-slate-900 outline-none focus:border-blue-500"
                  value={settingsText}
                  onChange={(event) => setSettingsText(event.target.value)}
                  spellCheck={false}
                />
                <button
                  className="mt-3 w-full rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-wait disabled:bg-slate-400"
                  disabled={savingCode === selected.module.code || selectedIsFutureModule}
                  onClick={handleSaveSettings}
                >
                  {selectedIsFutureModule ? "Future module settings disabled" : "Save settings"}
                </button>
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-600">Select a module to view details.</p>
          )}
        </aside>
      </section>
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string | number; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{helper}</p>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-4 rounded-2xl bg-slate-50 px-4 py-3">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right font-medium text-slate-900">{value}</dd>
    </div>
  );
}

function Alert({ tone, text }: { tone: "error" | "success"; text: string }) {
  const classes = tone === "error"
    ? "border-red-200 bg-red-50 text-red-800"
    : "border-emerald-200 bg-emerald-50 text-emerald-800";
  return <div className={`mt-4 rounded-2xl border px-4 py-3 text-sm ${classes}`}>{text}</div>;
}
