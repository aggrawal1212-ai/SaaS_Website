"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import { fetchLocalPilotReadiness, type LocalPilotReadinessCheck, type LocalPilotReadinessReport, type LocalPilotReadinessSampleSite } from "../../../../lib/platform-admin";
import { StatusBadge } from "../../../../components/StatusBadge";

function statusTone(status: string): string {
  if (status === "ready") return "from-emerald-600 to-teal-700";
  if (status === "warning") return "from-amber-500 to-orange-600";
  return "from-red-600 to-rose-700";
}

function statusLabel(status: string): string {
  if (status === "ready") return "Ready for local pilot";
  if (status === "warning") return "Ready with review notes";
  return "Blocked for local pilot";
}

function copyCommand(command: string) {
  if (typeof navigator !== "undefined" && navigator.clipboard) {
    void navigator.clipboard.writeText(command);
  }
}

export function PlatformPilotReadinessClient() {
  const [report, setReport] = useState<LocalPilotReadinessReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadReport() {
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchLocalPilotReadiness());
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load the local pilot-readiness report from the API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadReport();
  }, []);

  const criticalChecks = useMemo(() => report?.checks.filter((item) => !item.passed && item.severity === "critical") ?? [], [report]);
  const recommendedChecks = useMemo(() => report?.checks.filter((item) => !item.passed && item.severity !== "critical") ?? [], [report]);

  if (loading) {
    return (
      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading local pilot-readiness report...</p>
        </div>
      </main>
    );
  }

  if (error || !report) {
    return (
      <main className="mx-auto max-w-5xl px-6 py-8">
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Pilot readiness could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button className="rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={loadReport}>Retry</button>
            <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/dashboard/platform/tenants">Open onboarding</Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        <div className={`bg-gradient-to-r ${statusTone(report.status)} px-6 py-7 text-white`}>
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-white/80">Platform local pilot readiness</p>
              <h1 className="mt-1 text-3xl font-bold tracking-tight">{statusLabel(report.status)}</h1>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-white/85">{report.scope_note}</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-slate-100" onClick={loadReport}>Refresh report</button>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/platform/pilot-walkthrough">Pilot walkthrough</Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/platform/pilot-feedback">Pilot feedback</Link>
              <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/platform/tenants">Institution onboarding</Link>
            </div>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-5">
        <MetricCard label="Status" value={report.status} helper="Local pilot gate" />
        <MetricCard label="Checks passed" value={`${report.summary.passed}/${report.summary.total}`} helper="Read-only checks" />
        <MetricCard label="Critical blockers" value={report.summary.critical_failed} helper="Must resolve before demo" />
        <MetricCard label="Review notes" value={report.summary.recommended_failed} helper="Non-blocking items" />
        <MetricCard label="Sample sites" value={`${report.summary.sample_sites_ready}/${report.summary.sample_site_count}`} helper="Institution-type demos" />
      </section>

      {criticalChecks.length ? (
        <section className="mt-6 rounded-3xl border border-red-200 bg-red-50 p-6 shadow-sm">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-red-700">Blocking actions</p>
              <h2 className="mt-1 text-2xl font-bold text-slate-950">Resolve these before showing the pilot</h2>
              <p className="mt-1 text-sm text-red-900">The report is read-only. Use the command shown for each blocker to prepare missing local sample data.</p>
            </div>
            <CommandChip command={report.commands.prepare_samples} />
          </div>
          <CheckList checks={criticalChecks} tone="red" />
        </section>
      ) : null}

      <section className="mt-6 grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Institution-type sample websites</p>
              <h2 className="mt-1 text-2xl font-bold text-slate-950">Seven demo sites for pilot walkthrough</h2>
              <p className="mt-1 text-sm text-slate-600">Each row should open a complete editable website with pages, notices, documents, gallery, contact, disclosures and admissions information.</p>
            </div>
            <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href="/dashboard/platform/tenants">Create real institution</Link>
          </div>
          <div className="mt-5 grid gap-3 md:grid-cols-2">
            {report.sample_sites.map((site) => <SampleSiteCard key={site.slug} site={site} />)}
          </div>
        </div>

        <div className="space-y-6">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">Local command panel</p>
            <h2 className="mt-1 text-2xl font-bold text-slate-950">Run these on your laptop</h2>
            <div className="mt-4 space-y-3">
              <CommandPanel title="Prepare sample sites" command={report.commands.prepare_samples} />
              <CommandPanel title="Browser smoke" command={report.commands.browser_smoke} />
              <CommandPanel title="Full L6 acceptance" command={report.commands.l6_acceptance} />
            </div>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Recommended checks</p>
            {recommendedChecks.length ? <CheckList checks={recommendedChecks.slice(0, 8)} tone="amber" /> : <p className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">No recommended follow-up is currently open.</p>}
          </div>
        </div>
      </section>
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string | number; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function CheckList({ checks, tone }: { checks: LocalPilotReadinessCheck[]; tone: "red" | "amber" }) {
  const classes = tone === "red" ? "border-red-200 bg-white text-red-900" : "border-amber-200 bg-amber-50 text-amber-950";
  return (
    <div className="mt-4 space-y-3">
      {checks.map((check) => (
        <div key={check.key} className={`rounded-2xl border p-4 ${classes}`}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="font-semibold text-slate-950">{check.title}</p>
              <p className="mt-1 text-sm">{check.detail}</p>
              {check.action ? <code className="mt-3 block rounded-xl bg-slate-950 px-3 py-2 text-xs text-white">{check.action}</code> : null}
            </div>
            <StatusBadge value={check.passed} />
          </div>
        </div>
      ))}
    </div>
  );
}

function SampleSiteCard({ site }: { site: LocalPilotReadinessSampleSite }) {
  const counts = site.counts || {};
  return (
    <div className={`rounded-3xl border p-5 ${site.exists ? "border-emerald-200 bg-emerald-50" : "border-red-200 bg-red-50"}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-semibold text-slate-950">{site.slug}</p>
          <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{site.institution_type.replaceAll("_", " ")}</p>
        </div>
        <StatusBadge value={site.exists} />
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-center text-xs">
        <MiniCount label="Pages" value={counts.published_pages ?? 0} />
        <MiniCount label="Notices" value={counts.published_notices ?? 0} />
        <MiniCount label="Gallery" value={counts.published_gallery_albums ?? 0} />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Link className="rounded-xl bg-white px-3 py-2 text-xs font-semibold text-slate-800 ring-1 ring-slate-200 hover:bg-slate-50" href={site.public_url}>Open site</Link>
        <Link className="rounded-xl bg-white px-3 py-2 text-xs font-semibold text-slate-800 ring-1 ring-slate-200 hover:bg-slate-50" href={`${site.public_url}/admissions`}>Admissions</Link>
        <Link className="rounded-xl bg-white px-3 py-2 text-xs font-semibold text-slate-800 ring-1 ring-slate-200 hover:bg-slate-50" href={`${site.public_url}/contact`}>Contact</Link>
      </div>
    </div>
  );
}

function MiniCount({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-2xl bg-white/80 p-2 ring-1 ring-slate-100">
      <p className="text-lg font-bold text-slate-950">{value}</p>
      <p className="text-[11px] font-medium text-slate-500">{label}</p>
    </div>
  );
}

function CommandPanel({ title, command }: { title: string; command: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
      <div className="flex items-center justify-between gap-3">
        <p className="font-semibold text-slate-950">{title}</p>
        <button className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100" onClick={() => copyCommand(command)} type="button">Copy</button>
      </div>
      <code className="mt-3 block rounded-xl bg-slate-950 px-3 py-2 text-xs text-white">{command}</code>
    </div>
  );
}

function CommandChip({ command }: { command: string }) {
  return (
    <button className="rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white hover:bg-red-800" onClick={() => copyCommand(command)} type="button">Copy prepare command</button>
  );
}
