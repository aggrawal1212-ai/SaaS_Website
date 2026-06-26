"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  fetchWebsiteLaunchCenter,
  runWebsiteLaunchAction,
  type WebsiteLaunchActionPayload,
  type WebsiteLaunchCenter,
  type WebsiteLaunchCheckItem,
  type WebsiteLaunchStage,
} from "../../../../lib/website-admin";
import { StatusBadge } from "../../../../components/StatusBadge";

function statusLabel(status: string): string {
  if (status === "launched") return "Launched";
  if (status === "ready_to_open") return "Ready to open";
  if (status === "review_required") return "Review recommended";
  if (status === "blocked") return "Blocked";
  if (status === "complete") return "Complete";
  if (status === "in_progress") return "In progress";
  if (status === "pending") return "Pending";
  return status.replaceAll("_", " ");
}

function statusTone(status: string): string {
  if (["launched", "ready", "complete"].includes(status)) return "from-emerald-500 to-teal-700";
  if (["ready_to_open", "review_required", "in_progress", "warning"].includes(status)) return "from-amber-500 to-orange-600";
  return "from-red-600 to-rose-700";
}

function itemTone(item: WebsiteLaunchCheckItem): string {
  if (item.passed) return "border-emerald-200 bg-emerald-50 text-emerald-800";
  if (item.severity === "critical") return "border-red-200 bg-red-50 text-red-800";
  return "border-amber-200 bg-amber-50 text-amber-800";
}

function actionLabel(action: WebsiteLaunchActionPayload["action"]): string {
  return {
    open_public_site: "Open public website",
    put_under_maintenance: "Put under maintenance",
    enable_indexing: "Allow indexing",
    disable_indexing: "Block indexing",
    mark_tenant_active: "Mark institution active",
  }[action];
}

function StageCard({ stage }: { stage: WebsiteLaunchStage }) {
  const failed = stage.items.filter((item) => !item.passed);
  return (
    <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-xl font-semibold text-slate-950">{stage.title}</h2>
            <StatusBadge value={statusLabel(stage.status)} />
          </div>
          <p className="mt-2 max-w-3xl text-sm text-slate-600">{stage.description}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-right">
          <p className="text-2xl font-bold text-slate-950">{stage.score}%</p>
          <p className="text-xs text-slate-500">{stage.summary.completed}/{stage.summary.total} done</p>
        </div>
      </div>
      <div className="mt-5 grid gap-3 lg:grid-cols-2">
        {(failed.length ? failed : stage.items.slice(0, 4)).map((item) => (
          <div key={item.key} className={`rounded-2xl border p-4 ${itemTone(item)}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-sm font-semibold">{item.title}</p>
                <p className="mt-1 text-xs opacity-90">{item.detail}</p>
              </div>
              <span className="shrink-0 rounded-full bg-white/70 px-2 py-1 text-[11px] font-semibold uppercase tracking-wide">
                {item.passed ? "OK" : item.severity}
              </span>
            </div>
            {!item.passed && item.action_url ? (
              <Link className="mt-3 inline-flex text-xs font-semibold underline" href={item.action_url}>
                Fix this area
              </Link>
            ) : null}
          </div>
        ))}
      </div>
    </section>
  );
}

export function LaunchCenterClient() {
  const [data, setData] = useState<WebsiteLaunchCenter | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [maintenanceMessage, setMaintenanceMessage] = useState("Website is temporarily under maintenance. Please check again later.");

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const payload = await fetchWebsiteLaunchCenter();
      setData(payload);
      if (payload.public_status.maintenance_message) setMaintenanceMessage(payload.public_status.maintenance_message);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load launch centre from the local API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const criticalActions = useMemo(() => data?.next_actions.filter((item) => item.severity === "critical") ?? [], [data]);

  async function runAction(action: WebsiteLaunchActionPayload["action"], force = false) {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const payload = await runWebsiteLaunchAction({ action, force, maintenance_message: maintenanceMessage });
      setData(payload);
      setMessage(`${actionLabel(action)} completed.`);
    } catch (err) {
      if (err instanceof ApiError) setError(err.message);
      else setError("Could not complete the launch action.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <main className="min-h-screen bg-slate-50 p-8 text-slate-700">Loading launch centre...</main>;
  if (!data) return <main className="min-h-screen bg-slate-50 p-8 text-red-700">{error || "Launch centre unavailable."}</main>;

  return (
    <main className="min-h-screen bg-slate-50 p-6 text-slate-900 lg:p-10">
      <div className={`rounded-[2rem] bg-gradient-to-br ${statusTone(data.status)} p-8 text-white shadow-xl`}>
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.25em] text-white/80">Website Launch Centre</p>
            <h1 className="mt-3 text-4xl font-bold">{data.tenant.name}</h1>
            <p className="mt-3 max-w-3xl text-sm text-white/85">
              Final go-live dashboard for branding, homepage, pages, navigation, media, disclosure, accessibility, link health and public visibility.
            </p>
          </div>
          <div className="grid gap-3 text-right sm:grid-cols-3 lg:min-w-[420px]">
            <div className="rounded-2xl bg-white/15 p-4">
              <p className="text-3xl font-bold">{data.score}%</p>
              <p className="text-xs text-white/75">Launch score</p>
            </div>
            <div className="rounded-2xl bg-white/15 p-4">
              <p className="text-3xl font-bold">{data.summary.critical_open}</p>
              <p className="text-xs text-white/75">Critical open</p>
            </div>
            <div className="rounded-2xl bg-white/15 p-4">
              <p className="text-3xl font-bold">{data.summary.completed}/{data.summary.total}</p>
              <p className="text-xs text-white/75">Checks done</p>
            </div>
          </div>
        </div>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50" href={data.public_status.public_url}>
            Open public site
          </Link>
          <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/homepage">
            Homepage preview
          </Link>
          <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/pages">
            Pages
          </Link>
          <Link className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/navigation">
            Menus and footer
          </Link>
        </div>
      </div>

      {error ? <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div> : null}
      {message ? <div className="mt-6 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">{message}</div> : null}

      <section className="mt-8 grid gap-5 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">Current public status</h2>
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <StatusRow label="Institution status" value={data.public_status.tenant_status} />
            <StatusRow label="Public site enabled" value={data.public_status.public_site_enabled ? "yes" : "no"} />
            <StatusRow label="Maintenance mode" value={data.public_status.maintenance_mode ? "on" : "off"} />
            <StatusRow label="Robots policy" value={data.public_status.robots_policy} />
            <StatusRow label="Primary domain" value={data.public_status.primary_domain || data.public_status.public_url} />
            <StatusRow label="Canonical base URL" value={data.public_status.canonical_base_url} />
            <StatusRow label="Routing strategy" value={data.public_status.route_strategy} />
            <StatusRow label="Robots.txt" value={data.public_status.robots_txt_url || "unavailable"} />
            <StatusRow label="Sitemap.xml" value={data.public_status.sitemap_xml_url || "unavailable"} />
            <StatusRow label="Verified custom domains" value={`${data.public_status.verified_custom_domain_count}/${data.public_status.custom_domain_count}`} />
          </div>
          <p className="mt-4 rounded-2xl bg-slate-50 p-4 text-sm text-slate-600">
            {data.launch_actions.open_blocked_reason}
          </p>
          <Link className="mt-3 inline-flex text-sm font-semibold text-blue-700 underline" href="/dashboard/site-settings">
            Manage domains and DNS
          </Link>
        </div>
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">Launch actions</h2>
          <div className="mt-4 space-y-3">
            <button
              className="w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:bg-slate-300"
              disabled={saving || !data.launch_actions.can_open_public_site}
              onClick={() => runAction("open_public_site")}
            >
              Open public website
            </button>
            <div className="rounded-2xl border border-slate-200 p-3">
              <label className="text-xs font-semibold uppercase tracking-wide text-slate-500">Maintenance message</label>
              <textarea
                className="mt-2 min-h-20 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-blue-500"
                value={maintenanceMessage}
                onChange={(event) => setMaintenanceMessage(event.target.value)}
              />
              <button className="mt-2 rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" disabled={saving} onClick={() => runAction("put_under_maintenance")}>
                Put under maintenance
              </button>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" disabled={saving} onClick={() => runAction("enable_indexing")}>
                Allow indexing
              </button>
              <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" disabled={saving} onClick={() => runAction("disable_indexing")}>
                Block indexing
              </button>
            </div>
            <button className="w-full rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" disabled={saving} onClick={() => runAction("mark_tenant_active")}>
              Mark institution active
            </button>
          </div>
        </div>
      </section>

      {criticalActions.length ? (
        <section className="mt-8 rounded-3xl border border-red-200 bg-red-50 p-6">
          <h2 className="text-xl font-semibold text-red-900">Critical blockers to fix first</h2>
          <div className="mt-4 grid gap-3 lg:grid-cols-2">
            {criticalActions.map((item) => (
              <div key={item.key} className="rounded-2xl border border-red-200 bg-white p-4">
                <p className="font-semibold text-red-900">{item.title}</p>
                <p className="mt-1 text-sm text-red-700">{item.detail}</p>
                <Link className="mt-3 inline-flex text-sm font-semibold text-red-700 underline" href={item.action_url}>Fix this</Link>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <div className="mt-8 grid gap-5">
        {data.stages.map((stage) => <StageCard key={stage.key} stage={stage} />)}
      </div>
    </main>
  );
}

function StatusRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-sm font-semibold text-slate-900">{value.replaceAll("_", " ")}</p>
    </div>
  );
}
