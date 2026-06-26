"use client";

import { FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../../components/StatusBadge";
import { ApiError } from "../../../../lib/api-client";
import {
  createDataSubjectRequest,
  createPlatformDependencyScan,
  createSecurityIncident,
  fetchPlatformDependencyScans,
  fetchPlatformProductionCloseout,
  fetchPlatformSecurityCloseout,
  fetchPlatformSecurityOverview,
  fetchPlatformTenantSecurity,
  seedPlatformSecurityControls,
  seedPlatformTenantSecurity,
  updateDataSubjectRequest,
  updateSecurityControl,
  updateSecurityIncident,
  type DependencyScanSummary,
  type PlatformSecurityOverview,
  type ProductionHardeningCloseoutReport,
  type SecurityCloseoutReport,
  type TenantSecurityOverview,
} from "../../../../lib/security-admin";

const controlStatuses = ["not_started", "in_progress", "passing", "warning", "blocked", "accepted_risk", "not_applicable"];

export function PlatformSecurityClient() {
  const [overview, setOverview] = useState<PlatformSecurityOverview | null>(null);
  const [closeout, setCloseout] = useState<SecurityCloseoutReport | null>(null);
  const [dependencyScans, setDependencyScans] = useState<DependencyScanSummary | null>(null);
  const [productionCloseout, setProductionCloseout] = useState<ProductionHardeningCloseoutReport | null>(null);
  const [selectedSlug, setSelectedSlug] = useState("");
  const [detail, setDetail] = useState<TenantSecurityOverview | null>(null);
  const [requestEmail, setRequestEmail] = useState("");
  const [requestType, setRequestType] = useState("access");
  const [incidentTitle, setIncidentTitle] = useState("");
  const [incidentSeverity, setIncidentSeverity] = useState("medium");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadOverview() {
    setLoading(true);
    setError(null);
    try {
      const [payload, closeoutPayload, scansPayload, productionPayload] = await Promise.all([fetchPlatformSecurityOverview(100), fetchPlatformSecurityCloseout(), fetchPlatformDependencyScans(10), fetchPlatformProductionCloseout({ strict: false })]);
      setOverview(payload);
      setCloseout(closeoutPayload);
      setDependencyScans(scansPayload);
      setProductionCloseout(productionPayload);
      setSelectedSlug((current) => current || payload.tenants[0]?.tenant.slug || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load security overview.");
    } finally {
      setLoading(false);
    }
  }

  async function loadDetail(slug: string) {
    if (!slug) return;
    setDetailLoading(true);
    setError(null);
    try {
      setDetail(await fetchPlatformTenantSecurity(slug));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load institution security detail.");
    } finally {
      setDetailLoading(false);
    }
  }

  useEffect(() => { loadOverview(); }, []);
  useEffect(() => { loadDetail(selectedSlug); }, [selectedSlug]);

  const selectedSummary = useMemo(() => overview?.tenants.find((row) => row.tenant.slug === selectedSlug) ?? null, [overview, selectedSlug]);

  async function seedPlatform() {
    setSaving(true);
    try {
      await seedPlatformSecurityControls();
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not seed platform controls.");
    } finally { setSaving(false); }
  }

  async function queueDependencyScan() {
    setSaving(true);
    try {
      await createPlatformDependencyScan({ scan_type: "all", execute: false });
      const [closeoutPayload, scansPayload] = await Promise.all([fetchPlatformSecurityCloseout(), fetchPlatformDependencyScans(10)]);
      setCloseout(closeoutPayload);
      setDependencyScans(scansPayload);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create dependency scan record.");
    } finally { setSaving(false); }
  }

  async function seedTenant() {
    if (!selectedSlug) return;
    setSaving(true);
    try {
      await seedPlatformTenantSecurity(selectedSlug);
      await Promise.all([loadOverview(), loadDetail(selectedSlug)]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not seed institution security defaults.");
    } finally { setSaving(false); }
  }

  async function setControlStatus(controlId: string, status: string) {
    setSaving(true);
    try {
      await updateSecurityControl(controlId, { status });
      await loadDetail(selectedSlug);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update security control.");
    } finally { setSaving(false); }
  }

  async function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!requestEmail.trim()) return;
    setSaving(true);
    try {
      await createDataSubjectRequest({ request_type: requestType, requester_email: requestEmail.trim(), summary: "Created from security dashboard." });
      setRequestEmail("");
      await loadDetail(selectedSlug);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create privacy request.");
    } finally { setSaving(false); }
  }

  async function submitIncident(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!incidentTitle.trim()) return;
    setSaving(true);
    try {
      await createSecurityIncident({ title: incidentTitle.trim(), severity: incidentSeverity, incident_type: "security" });
      setIncidentTitle("");
      await Promise.all([loadOverview(), loadDetail(selectedSlug)]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create incident.");
    } finally { setSaving(false); }
  }

  async function closeDsr(requestId: string) {
    setSaving(true);
    try {
      await updateDataSubjectRequest(requestId, { status: "completed", response_notes: "Completed from dashboard." });
      await loadDetail(selectedSlug);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update privacy request.");
    } finally { setSaving(false); }
  }

  async function resolveIncident(incidentId: string) {
    setSaving(true);
    try {
      await updateSecurityIncident(incidentId, { status: "resolved", containment_notes: "Resolved from dashboard." });
      await loadDetail(selectedSlug);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update incident.");
    } finally { setSaving(false); }
  }

  if (loading) return <Shell><Panel><p className="text-sm font-medium text-slate-600">Loading security and privacy readiness...</p></Panel></Shell>;

  return (
    <Shell>
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">P10 security and privacy</p>
            <h1 className="mt-2 text-3xl font-bold text-slate-950">Security and privacy readiness</h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-600">Track ASVS-style controls, security headers, privacy purpose inventory, data-subject requests and incident response before public onboarding.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={seedPlatform} disabled={saving} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">Seed platform controls</button>
            <button onClick={seedTenant} disabled={saving || !selectedSlug} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50">Seed selected institution</button>
            <button onClick={queueDependencyScan} disabled={saving} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50">Record dependency scan</button>
          </div>
        </div>
        {error ? <p className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700">{error}</p> : null}
      </header>

      <div className="grid gap-4 md:grid-cols-4">
        <Metric label="Config score" value={`${overview?.configuration.score ?? 0}%`} />
        <Metric label="Blocked institutions" value={overview?.summary.blocked_tenants ?? 0} />
        <Metric label="Warning institutions" value={overview?.summary.warning_tenants ?? 0} />
        <Metric label="Config blockers" value={overview?.configuration.blockers.length ?? 0} />
        <Metric label="New CSP reports" value={closeout?.csp_reports.new ?? 0} />
        <Metric label="Latest dependency scan" value={dependencyScans?.latest?.status ?? "none"} />
        <Metric label="Closeout status" value={closeout?.status ?? "unknown"} />
        <Metric label="Production gate" value={productionCloseout?.status ?? "unknown"} />
      </div>

      <Panel>
        <div className="grid gap-4 lg:grid-cols-3">
          <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">CSP reporting</p><p className="mt-2 text-sm text-slate-700">{closeout?.csp_reports.total ?? 0} reports in the current window · {closeout?.csp_reports.new ?? 0} unreviewed</p></div>
          <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Dependency manifests</p><p className="mt-2 text-sm text-slate-700">{dependencyScans?.manifest_status.manifests.filter((item) => item.exists).length ?? 0} detected · latest scan {dependencyScans?.latest?.status ?? "not recorded"}</p></div>
          <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Security closeout</p><p className="mt-2 text-sm text-slate-700">{closeout?.blockers.length ?? 0} blockers · {closeout?.warnings.length ?? 0} warnings</p></div>
        </div>
      </Panel>

      <Panel>
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-950">Production hardening closeout</h2>
            <p className="mt-1 text-sm text-slate-600">Environment, runbook, launch, observability, billing and security gates for final release preparation.</p>
          </div>
          <StatusBadge status={productionCloseout?.status ?? "unknown"} />
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <Metric label="Environment" value={productionCloseout?.environment.status ?? "unknown"} />
          <Metric label="Env blockers" value={productionCloseout?.environment.summary.blockers ?? 0} />
          <Metric label="Source ready" value={productionCloseout?.source.ready ? "yes" : "no"} />
          <Metric label="Warnings" value={productionCloseout?.warnings.length ?? 0} />
        </div>
        {productionCloseout?.blockers.length ? <ul className="mt-4 list-disc pl-5 text-sm font-medium text-rose-700">{productionCloseout.blockers.map((item) => <li key={item}>{item}</li>)}</ul> : null}
      </Panel>

      <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
        <Panel>
          <h2 className="text-lg font-bold text-slate-950">Institutions</h2>
          <div className="mt-4 space-y-2">
            {overview?.tenants.map((row) => (
              <button key={row.tenant.slug} onClick={() => setSelectedSlug(row.tenant.slug)} className={`w-full rounded-2xl border px-4 py-3 text-left ${selectedSlug === row.tenant.slug ? "border-slate-900 bg-slate-50" : "border-slate-200 bg-white"}`}>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-sm font-semibold text-slate-900">{row.tenant.name}</span>
                  <StatusBadge status={row.status} />
                </div>
                <p className="mt-1 text-xs text-slate-500">{row.open_privacy_requests} open privacy requests · {row.open_incidents} high incidents</p>
              </button>
            ))}
          </div>
        </Panel>

        <div className="space-y-6">
          {selectedSummary ? <Panel><div className="flex items-center justify-between"><div><h2 className="text-xl font-bold text-slate-950">{selectedSummary.tenant.name}</h2><p className="text-sm text-slate-500">{selectedSummary.tenant.slug}</p></div><StatusBadge status={selectedSummary.status} /></div></Panel> : null}
          {detailLoading ? <Panel><p className="text-sm text-slate-600">Loading institution detail...</p></Panel> : detail ? <Detail detail={detail} saving={saving} onControlStatus={setControlStatus} onCloseDsr={closeDsr} onResolveIncident={resolveIncident} /> : null}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel>
          <h2 className="text-lg font-bold text-slate-950">Record privacy request</h2>
          <form onSubmit={submitRequest} className="mt-4 space-y-3">
            <select value={requestType} onChange={(event) => setRequestType(event.target.value)} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"><option value="access">Access</option><option value="export">Export</option><option value="correction">Correction</option><option value="deletion">Deletion</option><option value="deactivation">Deactivation</option></select>
            <input value={requestEmail} onChange={(event) => setRequestEmail(event.target.value)} type="email" placeholder="Requester email" className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            <button disabled={saving || !selectedSlug} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">Create request</button>
          </form>
        </Panel>
        <Panel>
          <h2 className="text-lg font-bold text-slate-950">Record security incident</h2>
          <form onSubmit={submitIncident} className="mt-4 space-y-3">
            <input value={incidentTitle} onChange={(event) => setIncidentTitle(event.target.value)} placeholder="Incident title" className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            <select value={incidentSeverity} onChange={(event) => setIncidentSeverity(event.target.value)} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select>
            <button disabled={saving || !selectedSlug} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">Create incident</button>
          </form>
        </Panel>
      </div>
    </Shell>
  );
}

function Detail({ detail, saving, onControlStatus, onCloseDsr, onResolveIncident }: { detail: TenantSecurityOverview; saving: boolean; onControlStatus: (id: string, status: string) => void; onCloseDsr: (id: string) => void; onResolveIncident: (id: string) => void }) {
  return <div className="space-y-6">
    <div className="grid gap-4 md:grid-cols-4"><Metric label="Controls" value={detail.controls.total} /><Metric label="Blocking controls" value={detail.controls.blocking} /><Metric label="Privacy requests" value={detail.privacy.data_subject_requests.open} /><Metric label="Open high incidents" value={detail.incidents.open_high_or_critical} /></div>
    {detail.blockers.length ? <Panel><h3 className="font-bold text-rose-700">Blockers</h3><ul className="mt-2 list-disc pl-5 text-sm text-rose-700">{detail.blockers.map((item) => <li key={item}>{item}</li>)}</ul></Panel> : null}
    <Panel><h3 className="text-lg font-bold text-slate-950">Security controls</h3><div className="mt-4 space-y-3">{detail.controls.items.map((item) => <div key={item.id} className="rounded-2xl border border-slate-200 p-4"><div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between"><div><p className="font-semibold text-slate-900">{item.title}</p><p className="mt-1 text-xs text-slate-500">{item.category} · {item.severity} · {item.asvs_reference}</p><p className="mt-2 text-sm text-slate-600">{item.description}</p></div><select value={item.status} disabled={saving} onChange={(event) => onControlStatus(item.id, event.target.value)} className="rounded-xl border border-slate-300 px-3 py-2 text-sm">{controlStatuses.map((status) => <option key={status} value={status}>{status}</option>)}</select></div></div>)}</div></Panel>
    <Panel><h3 className="text-lg font-bold text-slate-950">Privacy purposes</h3><div className="mt-4 grid gap-3 md:grid-cols-2">{detail.privacy.purposes.map((item) => <div key={item.id} className="rounded-2xl border border-slate-200 p-4"><div className="flex items-center justify-between"><p className="font-semibold text-slate-900">{item.name}</p><StatusBadge status={item.status} /></div><p className="mt-2 text-sm text-slate-600">{item.purpose}</p><p className="mt-2 text-xs text-slate-500">Retention: {item.retention_days} days</p></div>)}</div></Panel>
    <Panel><h3 className="text-lg font-bold text-slate-950">Recent privacy requests</h3><div className="mt-4 space-y-3">{detail.privacy.data_subject_requests.recent.map((item) => <div key={item.id} className="flex items-center justify-between rounded-2xl border border-slate-200 p-4"><div><p className="font-semibold text-slate-900">{item.request_type}</p><p className="text-xs text-slate-500">{item.requester_email_hash.slice(0, 12)} · due {item.due_at || "not set"}</p></div><div className="flex items-center gap-2"><StatusBadge status={item.status} />{item.status !== "completed" ? <button onClick={() => onCloseDsr(item.id)} disabled={saving} className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold disabled:opacity-50">Complete</button> : null}</div></div>)}</div></Panel>
    <Panel><h3 className="text-lg font-bold text-slate-950">Incidents</h3><div className="mt-4 space-y-3">{detail.incidents.items.map((item) => <div key={item.id} className="flex items-center justify-between rounded-2xl border border-slate-200 p-4"><div><p className="font-semibold text-slate-900">{item.title}</p><p className="text-xs text-slate-500">{item.incident_type} · {item.severity}</p></div><div className="flex items-center gap-2"><StatusBadge status={item.status} />{item.status !== "resolved" ? <button onClick={() => onResolveIncident(item.id)} disabled={saving} className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold disabled:opacity-50">Resolve</button> : null}</div></div>)}</div></Panel>
  </div>;
}

function Metric({ label, value }: { label: string; value: string | number }) { return <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold text-slate-950">{value}</p></div>; }
function Shell({ children }: { children: ReactNode }) { return <main className="min-h-screen bg-slate-50 px-4 py-8 text-slate-900 sm:px-6 lg:px-8"><div className="mx-auto max-w-7xl space-y-6">{children}</div></main>; }
function Panel({ children }: { children: ReactNode }) { return <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">{children}</section>; }
