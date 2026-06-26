"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../components/StatusBadge";
import { ApiError } from "../../../lib/api-client";
import {
  evaluateObservabilityAlerts,
  fetchObservabilityAlerts,
  fetchObservabilityErrors,
  fetchTenantHealthReport,
  formatBytes,
  updateObservabilityAlertStatus,
  updateObservabilityErrorStatus,
  type ObservabilityAlert,
  type ObservabilityErrorEvent,
  type TenantHealthReport,
} from "../../../lib/observability-admin";

export function ObservabilityClient() {
  const [report, setReport] = useState<TenantHealthReport | null>(null);
  const [errors, setErrors] = useState<ObservabilityErrorEvent[]>([]);
  const [alerts, setAlerts] = useState<ObservabilityAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  async function loadSignals() {
    setLoading(true);
    setError(null);
    try {
      const [healthPayload, errorPayload, alertPayload] = await Promise.all([
        fetchTenantHealthReport(),
        fetchObservabilityErrors(8),
        fetchObservabilityAlerts(8),
      ]);
      setReport(healthPayload);
      setErrors(errorPayload.results ?? []);
      setAlerts(alertPayload.results ?? []);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load tenant health data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadSignals();
  }, []);

  async function runAction(action: () => Promise<unknown>, success: string) {
    setWorking(true);
    setActionMessage(null);
    setError(null);
    try {
      await action();
      setActionMessage(success);
      await loadSignals();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Observability action failed.");
    } finally {
      setWorking(false);
    }
  }

  const checks = useMemo(() => (report ? Object.values(report.checks) : []), [report]);

  if (loading) {
    return (
      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading tenant health signals...</p>
        </div>
      </main>
    );
  }

  if (error || !report) {
    return (
      <main className="mx-auto max-w-4xl px-6 py-8">
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Tenant health could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <div className="mt-5 flex flex-wrap gap-3">
            <button className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" onClick={() => void loadSignals()} type="button">
              Retry
            </button>
            <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/dashboard">
              Back to dashboard
            </Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Tenant health</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Observability foundation</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Operational view for API latency, errors, background jobs, storage usage, alerts, audit activity and public analytics. Alert and error lifecycle actions are audit logged.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge value={report.status} />
            <button
              className="rounded-xl border border-blue-600 bg-blue-50 px-4 py-2 text-sm font-semibold text-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              disabled={working}
              onClick={() => void runAction(() => evaluateObservabilityAlerts(), "Health alerts were evaluated.")}
              type="button"
            >
              Evaluate alerts
            </button>
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/observability/analytics">
              Public analytics
            </Link>
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/website/launch">
              Launch Centre
            </Link>
          </div>
        </div>
        {actionMessage ? <p className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">{actionMessage}</p> : null}
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <MetricCard label="Health score" value={`${report.score}%`} helper={`${report.tenant.name}`} />
        <MetricCard label="API p95" value={`${report.checks.api_latency.p95_ms} ms`} helper={`${report.checks.api_latency.total_requests} requests / ${report.checks.api_latency.window_hours}h`} />
        <MetricCard label="Open errors" value={String(report.checks.errors.open_events)} helper={`${report.checks.errors.open_critical} critical`} />
        <MetricCard label="Storage" value={formatBytes(report.checks.storage.total_bytes)} helper={`${report.checks.storage.file_count} files`} />
        <MetricCard label="Public views" value={String(report.checks.public_analytics.summary.page_views)} helper={`${report.checks.public_analytics.summary.document_downloads} downloads / ${report.checks.public_analytics.window_days}d`} />
      </section>

      {(report.blockers.length || report.warnings.length) ? (
        <section className="mt-6 grid gap-4 lg:grid-cols-2">
          <IssuePanel title="Blockers" items={report.blockers} empty="No critical operational blockers." tone="critical" />
          <IssuePanel title="Warnings" items={report.warnings} empty="No operational warnings." tone="warning" />
        </section>
      ) : null}

      <section className="mt-6 grid gap-4 lg:grid-cols-3">
        {checks.map((check) => (
          <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm" key={check.key}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-slate-950">{check.label}</h2>
                <p className="mt-1 text-sm text-slate-500">{check.key.replaceAll("_", " ")}</p>
              </div>
              <StatusBadge value={check.status} />
            </div>
            <CheckDetails check={check} />
          </div>
        ))}
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <RecentErrors
          disabled={working}
          errors={errors}
          onIgnore={(id) => runAction(() => updateObservabilityErrorStatus(id, { status: "ignored", note: "Ignored from tenant health dashboard." }), "Error event was ignored.")}
          onResolve={(id) => runAction(() => updateObservabilityErrorStatus(id, { status: "resolved", note: "Resolved from tenant health dashboard." }), "Error event was resolved.")}
        />
        <RecentAlerts
          alerts={alerts}
          disabled={working}
          onAcknowledge={(id) => runAction(() => updateObservabilityAlertStatus(id, { status: "acknowledged", note: "Acknowledged from tenant health dashboard." }), "Alert was acknowledged.")}
          onResolve={(id) => runAction(() => updateObservabilityAlertStatus(id, { status: "resolved", note: "Resolved from tenant health dashboard." }), "Alert was resolved.")}
        />
      </section>
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function CheckDetails({ check }: { check: TenantHealthReport["checks"][keyof TenantHealthReport["checks"]] }) {
  if (check.key === "api_latency") {
    return <DetailGrid rows={[["Requests", check.total_requests], ["Error rate", `${check.error_rate_percent}%`], ["Average", `${check.average_ms} ms`], ["Slow threshold", `${check.slow_request_threshold_ms} ms`]]} />;
  }
  if (check.key === "errors") {
    return <DetailGrid rows={[["Open", check.open_events], ["Critical", check.open_critical], ["Window", `${check.window_days} days`]]} />;
  }
  if (check.key === "background_jobs") {
    return <DetailGrid rows={[["Observed", check.observed_job_metrics], ["Media failed", check.media_jobs.failed ?? 0], ["Media queued", check.media_jobs.queued ?? 0]]} />;
  }
  if (check.key === "storage") {
    return <DetailGrid rows={[["Total", formatBytes(check.total_bytes)], ["Public", formatBytes(check.public_bytes)], ["Private", formatBytes(check.private_bytes)], ["Quota", check.quota_bytes ? formatBytes(check.quota_bytes) : "Not configured"]]} />;
  }
  if (check.key === "public_analytics") {
    return <DetailGrid rows={[["Page views", check.summary.page_views], ["Downloads", check.summary.document_downloads], ["Searches", check.summary.searches], ["No-result", check.summary.no_result_searches]]} />;
  }
  if (check.key === "alerts") {
    return <DetailGrid rows={[["Open", check.open_total], ["Critical", check.open_critical], ["High", check.open_high], ["Warning", check.open_warning]]} />;
  }
  return <DetailGrid rows={[["Audit logs", check.total_logs], ["Critical activity", check.critical_activity], ["Window", `${check.window_days} days`]]} />;
}

function DetailGrid({ rows }: { rows: Array<[string, string | number]> }) {
  return (
    <dl className="mt-5 grid grid-cols-2 gap-3 text-sm">
      {rows.map(([label, value]) => (
        <div className="rounded-2xl bg-slate-50 p-3 ring-1 ring-slate-100" key={label}>
          <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
          <dd className="mt-1 font-semibold text-slate-900">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function IssuePanel({ title, items, empty, tone }: { title: string; items: Array<{ code: string; message: string; check?: string }>; empty: string; tone: "critical" | "warning" }) {
  const classes = tone === "critical" ? "border-red-200 bg-red-50 text-red-900" : "border-amber-200 bg-amber-50 text-amber-900";
  return (
    <div className={`rounded-3xl border p-5 shadow-sm ${classes}`}>
      <h2 className="text-lg font-semibold">{title}</h2>
      {items.length ? (
        <ul className="mt-4 space-y-3 text-sm">
          {items.map((item) => <li className="rounded-2xl bg-white/70 p-3" key={`${item.check ?? ""}-${item.code}`}>{item.message}</li>)}
        </ul>
      ) : <p className="mt-3 text-sm">{empty}</p>}
    </div>
  );
}

function RecentErrors({ disabled, errors, onIgnore, onResolve }: { disabled: boolean; errors: ObservabilityErrorEvent[]; onIgnore: (id: string) => Promise<unknown>; onResolve: (id: string) => Promise<unknown> }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-950">Recent open errors</h2>
      <div className="mt-4 space-y-3">
        {errors.length ? errors.map((item) => (
          <div className="rounded-2xl border border-slate-200 p-4" key={item.id}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold text-slate-900">{item.exception_class}</p>
                <p className="mt-1 text-sm text-slate-500">{item.method} {item.path || "background job"}</p>
              </div>
              <StatusBadge value={item.severity} />
            </div>
            <p className="mt-2 line-clamp-2 text-sm text-slate-600">{item.message}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button className="rounded-xl border border-emerald-300 px-3 py-1.5 text-xs font-semibold text-emerald-700 disabled:opacity-50" disabled={disabled} onClick={() => void onResolve(item.id)} type="button">Resolve</button>
              <button className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 disabled:opacity-50" disabled={disabled} onClick={() => void onIgnore(item.id)} type="button">Ignore</button>
            </div>
          </div>
        )) : <EmptyState text="No open error events recorded for this institution." />}
      </div>
    </div>
  );
}

function RecentAlerts({ alerts, disabled, onAcknowledge, onResolve }: { alerts: ObservabilityAlert[]; disabled: boolean; onAcknowledge: (id: string) => Promise<unknown>; onResolve: (id: string) => Promise<unknown> }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-950">Open alerts</h2>
      <div className="mt-4 space-y-3">
        {alerts.length ? alerts.map((item) => (
          <div className="rounded-2xl border border-slate-200 p-4" key={item.id}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold text-slate-900">{item.title}</p>
                <p className="mt-1 text-sm text-slate-500">{item.alert_type}</p>
              </div>
              <StatusBadge value={item.severity} />
            </div>
            <p className="mt-2 line-clamp-2 text-sm text-slate-600">{item.message}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button className="rounded-xl border border-blue-300 px-3 py-1.5 text-xs font-semibold text-blue-700 disabled:opacity-50" disabled={disabled} onClick={() => void onAcknowledge(item.id)} type="button">Acknowledge</button>
              <button className="rounded-xl border border-emerald-300 px-3 py-1.5 text-xs font-semibold text-emerald-700 disabled:opacity-50" disabled={disabled} onClick={() => void onResolve(item.id)} type="button">Resolve</button>
            </div>
          </div>
        )) : <EmptyState text="No open alert events recorded for this institution." />}
      </div>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-500">{text}</div>;
}
