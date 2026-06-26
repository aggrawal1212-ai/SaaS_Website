"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";

import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, logout, type CurrentUser } from "../../../lib/auth";
import { fetchWorkflowQueue, type WorkflowQueueItem, type WorkflowQueueResponse } from "../../../lib/workflow-queue";
import { StatusBadge } from "../../../components/StatusBadge";

const queueLabels: Record<string, string> = {
  drafts: "Drafts",
  submitted_for_review: "Submitted for review",
  changes_requested: "Changes requested",
  approved_for_publish: "Approved for publish",
  published_with_pending_revision: "Published with pending revision",
  not_applicable: "Not applicable",
  review_overdue: "Review overdue",
  review_due_soon: "Review due soon",
};

const queueHelp: Record<string, string> = {
  drafts: "Disclosure items where a draft exists but has not been submitted yet.",
  submitted_for_review: "Items waiting for approver action.",
  changes_requested: "Items returned to the author for correction.",
  approved_for_publish: "Approved items that are not yet publicly published.",
  published_with_pending_revision: "Items with a public version plus a newer draft/review version.",
  not_applicable: "Items marked Not Applicable with reason.",
  review_overdue: "Published or Not Applicable items whose review date has passed.",
  review_due_soon: "Items due for periodic review in the next 30 days.",
};

export function WorkflowQueueClient() {
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [data, setData] = useState<WorkflowQueueResponse | null>(null);
  const [activeQueue, setActiveQueue] = useState("submitted_for_review");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [user, queue] = await Promise.all([fetchCurrentUser(), fetchWorkflowQueue()]);
      setCurrentUser(user);
      setData(queue);
      if (!queue.queues[activeQueue]) {
        setActiveQueue(Object.keys(queue.queues)[0] ?? "drafts");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 401) window.location.href = "/auth/login";
      } else {
        setError("Could not load the workflow queue from the local API.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleLogout() {
    await logout();
    window.location.href = "/auth/login";
  }

  const filteredItems = useMemo(() => {
    const items = data?.queues[activeQueue] ?? [];
    const normalized = query.trim().toLowerCase();
    if (!normalized) return items;
    return items.filter((item) => [item.code, item.title, item.section, item.status]
      .join(" ")
      .toLowerCase()
      .includes(normalized));
  }, [activeQueue, data, query]);

  if (loading) {
    return <PageShell><NoticeCard title="Loading workflow queue" body="Reading pending UGC disclosure workflow actions from the local API." /></PageShell>;
  }

  if (error || !data) {
    return <PageShell><NoticeCard title="Could not load workflow queue" body={error ?? "Workflow data unavailable."} danger /></PageShell>;
  }

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;

  return (
    <PageShell currentUser={currentUser} onLogout={handleLogout} tenantSlug={tenant?.slug}>
      <section className="grid gap-4 md:grid-cols-4">
        <MetricCard label="Submitted" value={String(data.summary.submitted_for_review ?? 0)} helper="Need review" />
        <MetricCard label="Approved" value={String(data.summary.approved_for_publish ?? 0)} helper="Need publish" />
        <MetricCard label="Changes requested" value={String(data.summary.changes_requested ?? 0)} helper="Back with author" />
        <MetricCard label="Overdue review" value={String(data.summary.review_overdue ?? 0)} helper="Needs freshness check" />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Approval and review queues</h2>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-600">
              This screen separates author work, approver work, publication work, and periodic review work so the UGC disclosure process does not depend on a single flat task list.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" onClick={load}>Refresh</button>
            <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href="/dashboard/disclosures">Disclosures</Link>
          </div>
        </div>

        <div className="mt-6 grid gap-3 md:grid-cols-[0.8fr_1.2fr]">
          <div className="space-y-2">
            {Object.keys(data.queues).map((key) => (
              <button
                className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3 text-left text-sm ${activeQueue === key ? "border-blue-500 bg-blue-50 text-blue-900" : "border-slate-200 bg-white text-slate-700 hover:border-blue-300"}`}
                key={key}
                onClick={() => setActiveQueue(key)}
              >
                <span>
                  <span className="block font-semibold">{queueLabels[key] ?? key.replaceAll("_", " ")}</span>
                  <span className="mt-1 block text-xs text-slate-500">{queueHelp[key] ?? "Workflow queue"}</span>
                </span>
                <span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-semibold text-slate-700">{data.summary[key] ?? 0}</span>
              </button>
            ))}
          </div>

          <div>
            <label className="block">
              <span className="text-sm font-medium text-slate-700">Search current queue</span>
              <input
                className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
                placeholder="Search by UGC code, title, section, or status"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>

            <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Item</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Versions</th>
                    <th className="px-4 py-3 text-right">Open</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {filteredItems.length ? filteredItems.map((item) => <QueueRow item={item} key={item.id} />) : (
                    <tr><td className="px-4 py-8 text-center text-slate-500" colSpan={4}>No items in this queue.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>
    </PageShell>
  );
}

function QueueRow({ item }: { item: WorkflowQueueItem }) {
  return (
    <tr>
      <td className="px-4 py-3">
        <p className="font-semibold text-slate-900">{item.title}</p>
        <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{item.code} · {item.section}</p>
        {item.next_review_due_at ? <p className="mt-1 text-xs text-slate-500">Review due: {new Date(item.next_review_due_at).toLocaleDateString()}</p> : null}
      </td>
      <td className="px-4 py-3"><StatusBadge value={item.status} /></td>
      <td className="px-4 py-3 text-xs text-slate-600">
        <p>Public: {item.current_public_version_number ?? "—"}</p>
        <p>Draft: {item.draft_version_number ?? "—"}</p>
        <p>Submitted: {item.submitted_version_number ?? "—"}</p>
        <p>Approved: {item.approved_version_number ?? "—"}</p>
      </td>
      <td className="px-4 py-3 text-right">
        <Link className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/dashboard/disclosures/${item.id}`}>
          Open
        </Link>
      </td>
    </tr>
  );
}

function PageShell({ children, currentUser, onLogout, tenantSlug }: { children: ReactNode; currentUser?: CurrentUser | null; onLogout?: () => void; tenantSlug?: string }) {
  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">UGC workflow</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Approval queue</h1>
          <p className="mt-2 text-sm text-slate-600">{currentUser ? `Signed in as ${currentUser.user.email}` : "Local dashboard"}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href="/dashboard">Dashboard</Link>
          {tenantSlug ? <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/${tenantSlug}`}>Public site</Link> : null}
          {onLogout ? <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" onClick={onLogout}>Logout</button> : null}
        </div>
      </header>
      {children}
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{helper}</p>
    </div>
  );
}

function NoticeCard({ title, body, danger = false }: { title: string; body: string; danger?: boolean }) {
  return (
    <div className={`rounded-3xl border p-8 shadow-sm ${danger ? "border-red-200 bg-red-50 text-red-800" : "border-slate-200 bg-white text-slate-800"}`}>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-sm leading-6">{body}</p>
      <Link className="mt-5 inline-block rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white" href="/dashboard">
        Back to dashboard
      </Link>
    </div>
  );
}
