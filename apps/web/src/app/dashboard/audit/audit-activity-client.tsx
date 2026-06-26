"use client";

import Link from "next/link";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  fetchAuditCatalog,
  fetchAuditLogs,
  fetchAuditRetentionPolicy,
  fetchAuditSummary,
  type AuditCatalog,
  type AuditFilters,
  type AuditLogItem,
  type AuditRetentionPolicy,
  type AuditSummary,
} from "../../../lib/audit-admin";

interface AuditState {
  summary: AuditSummary;
  logs: AuditLogItem[];
  count: number;
  next: string | null;
  previous: string | null;
}

const emptyFilters: AuditFilters = {
  q: "",
  action: "",
  object_type: "",
  actor: "",
  category: "",
  risk: "",
  start: "",
  end: "",
  page: 1,
};

const riskStyles: Record<string, string> = {
  critical: "border-red-200 bg-red-50 text-red-800",
  high: "border-orange-200 bg-orange-50 text-orange-800",
  medium: "border-blue-200 bg-blue-50 text-blue-800",
  low: "border-slate-200 bg-slate-50 text-slate-700",
};

export function AuditActivityClient() {
  const [catalog, setCatalog] = useState<AuditCatalog | null>(null);
  const [data, setData] = useState<AuditState | null>(null);
  const [filters, setFilters] = useState<AuditFilters>(emptyFilters);
  const [draftFilters, setDraftFilters] = useState<AuditFilters>(emptyFilters);
  const [selected, setSelected] = useState<AuditLogItem | null>(null);
  const [retention, setRetention] = useState<AuditRetentionPolicy | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(activeFilters: AuditFilters) {
    setLoading(true);
    setError(null);
    try {
      const [catalogPayload, summary, logPage, retentionPayload] = await Promise.all([
        catalog ? Promise.resolve(catalog) : fetchAuditCatalog(),
        fetchAuditSummary(activeFilters),
        fetchAuditLogs(activeFilters),
        fetchAuditRetentionPolicy(),
      ]);
      setCatalog(catalogPayload);
      setData({
        summary,
        logs: logPage.results,
        count: logPage.count,
        next: logPage.next,
        previous: logPage.previous,
      });
      setRetention(retentionPayload);
      setSelected((current) => {
        if (!current) return logPage.results[0] ?? null;
        return logPage.results.find((row) => row.id === current.id) ?? logPage.results[0] ?? null;
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Could not load institution activity logs from the local API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load(filters);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters]);

  const actionOptions = useMemo(() => {
    const labels = new Set<string>();
    data?.summary.action_counts.forEach((row) => labels.add(row.label));
    data?.logs.forEach((row) => labels.add(row.action));
    return Array.from(labels).sort();
  }, [data]);

  const objectTypeOptions = useMemo(() => {
    const labels = new Set<string>();
    data?.summary.object_type_counts.forEach((row) => labels.add(row.label));
    data?.logs.forEach((row) => row.object_type && labels.add(row.object_type));
    return Array.from(labels).sort();
  }, [data]);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFilters({ ...draftFilters, page: 1 });
  }

  function applyQuickFilter(next: Partial<AuditFilters>) {
    const merged = { ...emptyFilters, ...next, page: 1 };
    setDraftFilters(merged);
    setFilters(merged);
  }

  function clearFilters() {
    setDraftFilters(emptyFilters);
    setFilters(emptyFilters);
  }

  function goToPage(page: number) {
    setFilters((current) => ({ ...current, page }));
    setDraftFilters((current) => ({ ...current, page }));
  }

  const page = Number(filters.page ?? 1);
  const pageSize = data?.logs.length || 25;
  const firstRow = data && data.count > 0 ? (page - 1) * pageSize + 1 : 0;
  const lastRow = data ? Math.min(page * pageSize, data.count) : 0;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Audit and activity review</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Website activity audit</h1>
          <p className="mt-2 text-sm text-slate-600">
            Track who changed branding, pages, homepage sections, navigation, footer, media, launch settings, users, roles and disclosures.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/website/launch">
            Launch centre
          </Link>
          <button className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" onClick={() => load(filters)}>
            Refresh
          </button>
        </div>
      </header>

      {error ? <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-5">
        <MetricCard label="Total activity" value={String(data?.summary.total_logs ?? "—")} helper="Matching filters" />
        <MetricCard label="Website changes" value={String(data?.summary.website_builder_count ?? "—")} helper="Builder actions" />
        <MetricCard label="Critical 30 days" value={String(data?.summary.critical_last_30_days ?? "—")} helper="Public/access risks" />
        <MetricCard label="Last 7 days" value={String(data?.summary.last_7_days ?? "—")} helper="Recent activity" />
        <MetricCard label="Rows" value={String(data?.count ?? "—")} helper="Paginated results" />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-4 flex flex-wrap gap-2">
          {catalog?.recommended_filters.map((filter) => (
            <button
              key={filter.label}
              className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-800 hover:bg-blue-100"
              onClick={() => applyQuickFilter({ category: filter.category ?? "", risk: filter.risk ?? "" })}
              type="button"
            >
              {filter.label}
            </button>
          ))}
        </div>
        <form className="grid gap-4 lg:grid-cols-8" onSubmit={applyFilters}>
          <label className="lg:col-span-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Search</span>
            <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" value={draftFilters.q ?? ""} onChange={(event) => setDraftFilters((current) => ({ ...current, q: event.target.value }))} placeholder="Action, actor, IP, object type" />
          </label>
          <SelectFilter label="Category" value={draftFilters.category ?? ""} onChange={(value) => setDraftFilters((current) => ({ ...current, category: value }))} options={catalog?.categories ?? []} emptyLabel="All categories" />
          <SelectFilter label="Risk" value={draftFilters.risk ?? ""} onChange={(value) => setDraftFilters((current) => ({ ...current, risk: value }))} options={catalog?.risk_levels ?? []} emptyLabel="All risks" />
          <label>
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Action</span>
            <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" value={draftFilters.action ?? ""} onChange={(event) => setDraftFilters((current) => ({ ...current, action: event.target.value }))}>
              <option value="">All actions</option>
              {actionOptions.map((action) => <option key={action} value={action}>{action}</option>)}
            </select>
          </label>
          <label>
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Object type</span>
            <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" value={draftFilters.object_type ?? ""} onChange={(event) => setDraftFilters((current) => ({ ...current, object_type: event.target.value }))}>
              <option value="">All objects</option>
              {objectTypeOptions.map((objectType) => <option key={objectType} value={objectType}>{objectType}</option>)}
            </select>
          </label>
          <label>
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Actor</span>
            <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" value={draftFilters.actor ?? ""} onChange={(event) => setDraftFilters((current) => ({ ...current, actor: event.target.value }))} placeholder="Email/name" />
          </label>
          <div className="flex items-end gap-2">
            <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" type="submit">Apply</button>
            <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={clearFilters}>Clear</button>
          </div>
          <label>
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Start date</span>
            <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" type="date" value={draftFilters.start ?? ""} onChange={(event) => setDraftFilters((current) => ({ ...current, start: event.target.value }))} />
          </label>
          <label>
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">End date</span>
            <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" type="date" value={draftFilters.end ?? ""} onChange={(event) => setDraftFilters((current) => ({ ...current, end: event.target.value }))} />
          </label>
        </form>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-[1.25fr_0.75fr]">
        <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-col gap-2 border-b border-slate-200 p-5 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">Activity stream</h2>
              <p className="mt-1 text-sm text-slate-600">{loading ? "Loading..." : data && data.count > 0 ? `Showing ${firstRow}-${lastRow} of ${data.count}` : "No audit logs matched the current filters."}</p>
            </div>
            <div className="flex gap-2">
              <button className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-40" disabled={!data?.previous || page <= 1} onClick={() => goToPage(Math.max(page - 1, 1))}>Previous</button>
              <button className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-40" disabled={!data?.next} onClick={() => goToPage(page + 1)}>Next</button>
            </div>
          </div>
          <div className="divide-y divide-slate-100">
            {(data?.logs ?? []).map((log) => (
              <button key={log.id} className={`w-full px-5 py-4 text-left hover:bg-slate-50 ${selected?.id === log.id ? "bg-blue-50" : "bg-white"}`} onClick={() => setSelected(log)}>
                <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-semibold text-slate-950">{log.action_label || formatAction(log.action)}</p>
                      <Badge>{log.category_label}</Badge>
                      <RiskBadge risk={log.risk_level} />
                    </div>
                    <p className="mt-1 text-sm text-slate-600">{log.object_label || log.object_type || "Record"} {log.object_id ? `· ${shortId(log.object_id)}` : ""}</p>
                    <p className="mt-1 text-xs text-slate-500">Actor: {log.actor_display || "System/anonymous"}</p>
                  </div>
                  <time className="text-xs font-medium text-slate-500" dateTime={log.created_at}>{formatDateTime(log.created_at)}</time>
                </div>
              </button>
            ))}
            {!loading && (data?.logs.length ?? 0) === 0 ? <div className="p-8 text-sm text-slate-600">No activity found for this institution and filter combination.</div> : null}
          </div>
        </div>

        <aside className="space-y-6">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">Selected activity</h2>
            {selected ? (
              <div className="mt-4 space-y-4 text-sm">
                <DetailRow label="Summary" value={selected.summary || selected.action_label || selected.action} />
                <DetailRow label="Action" value={selected.action} />
                <DetailRow label="Category / risk" value={`${selected.category_label || selected.category} · ${selected.risk_level}`} />
                <DetailRow label="Object" value={`${selected.object_label || selected.object_type || "—"}${selected.object_id ? ` · ${selected.object_id}` : ""}`} />
                <DetailRow label="Actor" value={selected.actor_display || "System/anonymous"} />
                <DetailRow label="Created" value={formatDateTime(selected.created_at)} />
                <DetailRow label="IP address" value={selected.ip_address || "—"} />
                <DetailRow label="Changed fields" value={selected.changed_fields.length ? selected.changed_fields.join(", ") : "—"} />
                <JsonBlock title="Before" value={selected.before_data} />
                <JsonBlock title="After" value={selected.after_data} />
              </div>
            ) : <p className="mt-3 text-sm text-slate-600">Select an activity row to inspect stored before/after data.</p>}
          </div>


          {retention ? (
            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-950">Retention policy</h2>
              <div className="mt-4 space-y-3 text-sm">
                <DetailRow label="Policy" value={`${retention.policy.retention_days} days · append-only ${retention.policy.append_only ? "enabled" : "disabled"}`} />
                <DetailRow label="Old records" value={`${retention.counts.older_than_retention} older than policy · ${retention.counts.critical_logs} critical total`} />
                <DetailRow label="Deletion" value={retention.policy.automatic_deletion_enabled ? "Automatic deletion enabled" : "Automatic deletion disabled"} />
              </div>
            </div>
          ) : null}

          <CounterCard title="Risk levels" rows={data?.summary.risk_counts ?? []} onRowClick={(label) => applyQuickFilter({ risk: label })} />
          <CounterCard title="Categories" rows={data?.summary.category_counts ?? []} onRowClick={(label) => applyQuickFilter({ category: label })} />
          <CounterCard title="Top actors" rows={data?.summary.actor_counts ?? []} />
          <CounterCard title="Object types" rows={data?.summary.object_type_counts ?? []} />
        </aside>
      </section>
    </main>
  );
}

function SelectFilter({ label, value, onChange, options, emptyLabel }: { label: string; value: string; onChange: (value: string) => void; options: Array<{ key: string; label: string }>; emptyLabel: string }) {
  return (
    <label>
      <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</span>
      <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">{emptyLabel}</option>
        {options.map((option) => <option key={option.key} value={option.key}>{option.label}</option>)}
      </select>
    </label>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-2 text-3xl font-bold text-slate-950">{value}</p><p className="mt-1 text-sm text-slate-600">{helper}</p></div>;
}

function CounterCard({ title, rows, onRowClick }: { title: string; rows: Array<{ label: string; count: number }>; onRowClick?: (label: string) => void }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-950">{title}</h2>
      <div className="mt-4 space-y-3">
        {rows.length ? rows.map((row) => (
          <button key={row.label} className="flex w-full items-center justify-between gap-4 rounded-xl px-2 py-1 text-left text-sm hover:bg-slate-50" onClick={() => onRowClick?.(row.label)} type="button">
            <span className="truncate text-slate-700">{formatCounterLabel(row.label)}</span>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{row.count}</span>
          </button>
        )) : <p className="text-sm text-slate-500">No data yet.</p>}
      </div>
    </div>
  );
}

function Badge({ children }: { children: string }) {
  return <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700">{children}</span>;
}

function RiskBadge({ risk }: { risk: string }) {
  return <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${riskStyles[risk] ?? riskStyles.low}`}>{formatCounterLabel(risk)}</span>;
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 break-words text-slate-800">{value}</p></div>;
}

function JsonBlock({ title, value }: { title: string; value: Record<string, unknown> | null }) {
  return <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</p><pre className="mt-1 max-h-56 overflow-auto rounded-2xl bg-slate-950 p-3 text-xs text-slate-100">{value ? JSON.stringify(value, null, 2) : "—"}</pre></div>;
}

function formatAction(action: string): string {
  return action.split(".").map((part) => part.replace(/_/g, " ")).map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join(" · ");
}

function formatCounterLabel(label: string): string {
  return label.replace(/_/g, " ").replace(/\b\w/g, (match) => match.toUpperCase());
}

function shortId(id: string): string {
  return id.length > 12 ? `${id.slice(0, 8)}…` : id;
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}
