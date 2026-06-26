"use client";

import Link from "next/link";
import { FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../../components/StatusBadge";
import { ApiError } from "../../../../lib/api-client";
import { formatBytes } from "../../../../lib/observability-admin";
import {
  createSupportAccessGrant,
  createSupportNote,
  fetchPlatformSupportOverview,
  fetchPlatformSupportTenantDetail,
  type PlatformSupportOverview,
  type PlatformSupportTenantDetail,
  type SupportTenantSummary,
} from "../../../../lib/support-admin";

const noteTypes = ["general", "incident", "domain", "launch", "media", "billing", "access"];
const priorities = ["info", "warning", "high", "critical"];

export function PlatformSupportClient() {
  const [overview, setOverview] = useState<PlatformSupportOverview | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string>("");
  const [detail, setDetail] = useState<PlatformSupportTenantDetail | null>(null);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteBody, setNoteBody] = useState("");
  const [noteType, setNoteType] = useState("general");
  const [priority, setPriority] = useState("info");
  const [accessReason, setAccessReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadOverview() {
    setLoading(true);
    setError(null);
    try {
      const payload = await fetchPlatformSupportOverview(100);
      setOverview(payload);
      setSelectedSlug((current) => current || payload.tenants[0]?.tenant.slug || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load support overview.");
    } finally {
      setLoading(false);
    }
  }

  async function loadDetail(slug: string) {
    if (!slug) return;
    setDetailLoading(true);
    setError(null);
    try {
      const payload = await fetchPlatformSupportTenantDetail(slug);
      setDetail(payload);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load institution support detail.");
    } finally {
      setDetailLoading(false);
    }
  }

  useEffect(() => {
    loadOverview();
  }, []);

  useEffect(() => {
    loadDetail(selectedSlug);
  }, [selectedSlug]);

  const selectedSummary = useMemo(() => overview?.tenants.find((row) => row.tenant.slug === selectedSlug) ?? null, [overview, selectedSlug]);

  async function submitNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedSlug || !noteTitle.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await createSupportNote(selectedSlug, {
        title: noteTitle.trim(),
        body: noteBody.trim(),
        note_type: noteType,
        priority,
        status: "open",
      });
      setNoteTitle("");
      setNoteBody("");
      await Promise.all([loadOverview(), loadDetail(selectedSlug)]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save support note.");
    } finally {
      setSaving(false);
    }
  }

  async function submitAccessGrant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedSlug || !accessReason.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await createSupportAccessGrant(selectedSlug, {
        reason: accessReason.trim(),
        scope: "read_only_support",
        status: "requested",
        duration_hours: 4,
      });
      setAccessReason("");
      await Promise.all([loadOverview(), loadDetail(selectedSlug)]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create support access record.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <Shell><Panel><p className="text-sm font-medium text-slate-600">Loading platform support operations...</p></Panel></Shell>;
  }

  if (error && !overview) {
    return (
      <Shell>
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Support overview could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <Link className="mt-5 inline-flex rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/dashboard">
            Back to dashboard
          </Link>
        </div>
      </Shell>
    );
  }

  return (
    <Shell>
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Platform support</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Institution support operations</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Super-admin support view for tenant health score, last admin login, storage, recent errors, support notes and auditable support access grants. Direct impersonation remains disabled by default.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/observability">
              Tenant health
            </Link>
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/audit">
              Activity log
            </Link>
            <button className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" onClick={() => loadOverview()} type="button">
              Refresh
            </button>
          </div>
        </div>
      </header>

      {error ? <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-6">
        <MetricCard label="Institutions" value={overview?.summary.tenant_count ?? 0} />
        <MetricCard label="Ready" value={overview?.summary.ready ?? 0} />
        <MetricCard label="Warnings" value={overview?.summary.warning ?? 0} />
        <MetricCard label="Blocked" value={overview?.summary.blocked ?? 0} />
        <MetricCard label="Open notes" value={overview?.summary.open_support_notes ?? 0} />
        <MetricCard label="Critical notes" value={overview?.summary.open_critical_notes ?? 0} />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.15fr]">
        <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-200 p-5">
            <h2 className="text-lg font-semibold text-slate-950">Institutions</h2>
            <p className="mt-1 text-sm text-slate-600">Select an institution for support detail.</p>
          </div>
          <div className="divide-y divide-slate-100">
            {(overview?.tenants ?? []).map((row) => (
              <TenantRow key={row.tenant.slug} row={row} selected={row.tenant.slug === selectedSlug} onSelect={() => setSelectedSlug(row.tenant.slug)} />
            ))}
            {!overview?.tenants.length ? <div className="p-8 text-sm text-slate-600">No institutions found.</div> : null}
          </div>
        </div>

        <div className="space-y-6">
          <Panel>
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div>
                <h2 className="text-xl font-semibold text-slate-950">{selectedSummary?.tenant.name ?? "Select institution"}</h2>
                <p className="mt-1 text-sm text-slate-600">{selectedSummary?.tenant.slug ?? "—"} {selectedSummary?.primary_domain ? `· ${selectedSummary.primary_domain.domain}` : ""}</p>
              </div>
              {selectedSummary ? <StatusBadge value={selectedSummary.health_status} /> : null}
            </div>
            {selectedSummary ? <SupportSummary row={selectedSummary} /> : null}
          </Panel>

          <Panel>
            <h2 className="text-lg font-semibold text-slate-950">Add support note</h2>
            <form className="mt-4 space-y-3" onSubmit={submitNote}>
              <input className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" placeholder="Short title" value={noteTitle} onChange={(event) => setNoteTitle(event.target.value)} />
              <textarea className="min-h-24 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" placeholder="Support note / handover context" value={noteBody} onChange={(event) => setNoteBody(event.target.value)} />
              <div className="grid gap-3 md:grid-cols-3">
                <Select value={noteType} onChange={setNoteType} options={noteTypes} />
                <Select value={priority} onChange={setPriority} options={priorities} />
                <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={saving || !selectedSlug || !noteTitle.trim()} type="submit">
                  Save note
                </button>
              </div>
            </form>
          </Panel>

          <Panel>
            <h2 className="text-lg font-semibold text-slate-950">Support access grant</h2>
            <p className="mt-1 text-sm text-slate-600">Creates an auditable support access request only. It does not impersonate tenant admins.</p>
            <form className="mt-4 flex flex-col gap-3 md:flex-row" onSubmit={submitAccessGrant}>
              <input className="min-w-0 flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" placeholder="Reason for support access" value={accessReason} onChange={(event) => setAccessReason(event.target.value)} />
              <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={saving || !selectedSlug || !accessReason.trim()} type="submit">
                Request grant
              </button>
            </form>
          </Panel>

          <section className="grid gap-6 lg:grid-cols-2">
            <Panel>
              <h2 className="text-lg font-semibold text-slate-950">Recent support notes</h2>
              {detailLoading ? <p className="mt-3 text-sm text-slate-500">Loading...</p> : <List rows={(detail?.recent_support_notes ?? []).map((row) => ({ id: row.id, title: row.title, helper: `${row.priority} · ${row.status}`, status: row.note_type }))} empty="No support notes yet." />}
            </Panel>
            <Panel>
              <h2 className="text-lg font-semibold text-slate-950">Support access records</h2>
              {detailLoading ? <p className="mt-3 text-sm text-slate-500">Loading...</p> : <List rows={(detail?.support_access_grants ?? []).map((row) => ({ id: row.id, title: row.reason, helper: `${row.scope} · expires ${row.expires_at ? formatDate(row.expires_at) : "—"}`, status: row.status }))} empty="No support access records yet." />}
            </Panel>
          </section>
        </div>
      </section>
    </Shell>
  );
}

function Shell({ children }: { children: ReactNode }) {
  return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>;
}

function Panel({ children }: { children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">{children}</div>;
}

function MetricCard({ label, value }: { label: string; value: number }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold text-slate-950">{value}</p></div>;
}

function TenantRow({ row, selected, onSelect }: { row: SupportTenantSummary; selected: boolean; onSelect: () => void }) {
  return (
    <button className={`w-full px-5 py-4 text-left hover:bg-slate-50 ${selected ? "bg-blue-50" : "bg-white"}`} onClick={onSelect} type="button">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="font-semibold text-slate-950">{row.tenant.name}</p>
          <p className="mt-1 text-sm text-slate-500">{row.tenant.slug} · {row.tenant.status}</p>
          <p className="mt-1 text-xs text-slate-500">Admins: {row.admins.active_admins} · Last login: {row.admins.last_admin_login ? formatDate(row.admins.last_admin_login) : "—"}</p>
        </div>
        <StatusBadge value={row.health_status} />
      </div>
    </button>
  );
}

function SupportSummary({ row }: { row: SupportTenantSummary }) {
  return (
    <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      <SmallStat label="Health score" value={`${row.health_score}/100`} />
      <SmallStat label="Storage" value={`${formatBytes(row.storage.total_bytes)} · ${row.storage.usage_percent}%`} />
      <SmallStat label="Open errors" value={String(row.recent_errors.open_events)} />
      <SmallStat label="Open notes" value={String(row.support_notes.open)} />
      <SmallStat label="Active admins" value={String(row.admins.active_admins)} />
      <SmallStat label="Access grants" value={String(row.support_access.total)} />
      <SmallStat label="Blockers" value={String(row.blocker_count)} />
      <SmallStat label="Warnings" value={String(row.warning_count)} />
    </div>
  );
}

function SmallStat({ label, value }: { label: string; value: string }) {
  return <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 font-semibold text-slate-950">{value}</p></div>;
}

function Select({ value, onChange, options }: { value: string; onChange: (value: string) => void; options: string[] }) {
  return <select className="rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" value={value} onChange={(event) => onChange(event.target.value)}>{options.map((option) => <option key={option} value={option}>{formatLabel(option)}</option>)}</select>;
}

function List({ rows, empty }: { rows: Array<{ id: string; title: string; helper: string; status: string }>; empty: string }) {
  if (!rows.length) return <p className="mt-3 rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-500">{empty}</p>;
  return <div className="mt-4 space-y-3">{rows.map((row) => <div className="rounded-2xl border border-slate-200 p-4" key={row.id}><div className="flex items-start justify-between gap-3"><div><p className="font-semibold text-slate-900">{row.title}</p><p className="mt-1 text-sm text-slate-500">{row.helper}</p></div><StatusBadge value={row.status} /></div></div>)}</div>;
}

function formatLabel(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (match) => match.toUpperCase());
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}
