"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../../components/StatusBadge";
import { ApiError } from "../../../../lib/api-client";
import {
  fetchWebsiteReviewQueue,
  runWebsitePageWorkflowAction,
  type WebsiteReviewQueue,
  type WebsiteReviewQueueItem,
} from "../../../../lib/website-admin";

function labelForStatus(status: string): string {
  return status.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function queueTone(status: string): string {
  if (status === "under_review") return "from-blue-600 to-indigo-700";
  if (status === "approved") return "from-emerald-600 to-teal-700";
  if (status === "changes_requested") return "from-amber-500 to-orange-600";
  return "from-slate-700 to-slate-950";
}

function summaryText(item: WebsiteReviewQueueItem): string {
  const snapshot = item.snapshot ?? {};
  const summary = snapshot.summary;
  if (typeof summary === "string" && summary.trim()) return summary;
  const body = snapshot.content_body;
  if (typeof body === "string" && body.trim()) return body.slice(0, 160);
  return item.change_summary || "No summary provided.";
}

export function WebsiteReviewClient() {
  const [queue, setQueue] = useState<WebsiteReviewQueue | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [busyId, setBusyId] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const filteredItems = useMemo(() => queue?.items ?? [], [queue]);

  async function loadData(filter = statusFilter) {
    setError("");
    try {
      setQueue(await fetchWebsiteReviewQueue(filter || undefined));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load publication review queue.");
    }
  }

  useEffect(() => {
    void loadData("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function runAction(item: WebsiteReviewQueueItem, action: "approve" | "request_changes" | "publish_approved") {
    setBusyId(item.id);
    setError("");
    setMessage("");
    try {
      await runWebsitePageWorkflowAction(
        item.page.id,
        action,
        action === "request_changes" ? "Changes requested from review queue." : `${labelForStatus(action)} from review queue.`,
      );
      setMessage(`Workflow action completed: ${labelForStatus(action)}.`);
      await loadData(statusFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Workflow action failed.");
    } finally {
      setBusyId("");
    }
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-indigo-950 to-fuchsia-800 text-white shadow-2xl">
        <div className="p-8">
          <p className="text-sm font-semibold uppercase tracking-[0.3em] text-blue-200">Website publication workflow</p>
          <div className="mt-3 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div>
              <h1 className="text-3xl font-bold tracking-tight">Review queue and publish gates</h1>
              <p className="mt-3 max-w-3xl text-sm text-blue-50">
                Submit structured pages for review, approve publication-ready versions, request changes, and publish only the approved copy.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/dashboard/website/pages" className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50">
                Structured pages
              </Link>
              <Link href="/dashboard/website" className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">
                Website builder
              </Link>
            </div>
          </div>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Total queue</p>
          <p className="mt-2 text-3xl font-bold text-slate-950">{queue?.summary.total ?? 0}</p>
        </div>
        <div className="rounded-3xl border border-blue-200 bg-blue-50 p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">Under review</p>
          <p className="mt-2 text-3xl font-bold text-blue-950">{queue?.summary.under_review ?? 0}</p>
        </div>
        <div className="rounded-3xl border border-emerald-200 bg-emerald-50 p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">Approved</p>
          <p className="mt-2 text-3xl font-bold text-emerald-950">{queue?.summary.approved ?? 0}</p>
        </div>
        <div className="rounded-3xl border border-amber-200 bg-amber-50 p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-amber-700">Changes requested</p>
          <p className="mt-2 text-3xl font-bold text-amber-950">{queue?.summary.changes_requested ?? 0}</p>
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-950">Filter review items</h2>
            <p className="text-sm text-slate-500">Use this queue before publishing an institution website.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {[
              ["", "All"],
              ["under_review", "Under review"],
              ["approved", "Approved"],
              ["changes_requested", "Changes requested"],
            ].map(([value, label]) => (
              <button
                key={value}
                onClick={() => {
                  setStatusFilter(value);
                  void loadData(value);
                }}
                className={`rounded-xl px-4 py-2 text-sm font-semibold ${statusFilter === value ? "bg-slate-950 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="mt-6 grid gap-5">
        {filteredItems.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-slate-600">
            No review items found. Submit a structured page from the page builder to start the workflow.
          </div>
        ) : null}
        {filteredItems.map((item) => (
          <article key={item.id} className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
            <div className={`bg-gradient-to-r ${queueTone(item.status)} px-6 py-5 text-white`}>
              <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-white/75">Version {item.version_number} · {item.page.page_type_key}</p>
                  <h3 className="mt-1 text-2xl font-bold">{item.page.title}</h3>
                </div>
                <StatusBadge value={item.status} />
              </div>
            </div>
            <div className="grid gap-5 p-6 lg:grid-cols-[1.4fr_0.8fr]">
              <div>
                <p className="text-sm leading-6 text-slate-600">{summaryText(item)}</p>
                <div className="mt-4 rounded-2xl bg-slate-50 p-4 text-xs text-slate-600">
                  <p><span className="font-semibold text-slate-900">Slug:</span> /{item.page.slug}</p>
                  <p><span className="font-semibold text-slate-900">Submitted by:</span> {item.created_by_email || "System"}</p>
                  <p><span className="font-semibold text-slate-900">Change note:</span> {item.change_summary || "—"}</p>
                </div>
              </div>
              <div className="flex flex-col gap-2">
                {item.status === "under_review" ? (
                  <>
                    <button disabled={busyId === item.id} onClick={() => runAction(item, "approve")} className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60">
                      Approve for publication
                    </button>
                    <button disabled={busyId === item.id} onClick={() => runAction(item, "request_changes")} className="rounded-xl bg-amber-500 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-600 disabled:opacity-60">
                      Request changes
                    </button>
                  </>
                ) : null}
                {item.status === "approved" ? (
                  <button disabled={busyId === item.id} onClick={() => runAction(item, "publish_approved")} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">
                    Publish approved version
                  </button>
                ) : null}
                <Link href="/dashboard/website/pages" className="rounded-xl border border-slate-300 px-4 py-2 text-center text-sm font-semibold text-slate-700 hover:bg-slate-50">
                  Open page builder
                </Link>
              </div>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}
