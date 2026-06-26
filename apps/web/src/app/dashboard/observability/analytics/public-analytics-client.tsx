"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { StatusBadge } from "../../../../components/StatusBadge";
import { ApiError } from "../../../../lib/api-client";
import {
  fetchPublicAnalyticsEvents,
  fetchPublicAnalyticsOverview,
  type PublicAnalyticsEvent,
  type PublicAnalyticsOverview,
} from "../../../../lib/observability-admin";

export function PublicAnalyticsClient() {
  const [overview, setOverview] = useState<PublicAnalyticsOverview | null>(null);
  const [events, setEvents] = useState<PublicAnalyticsEvent[]>([]);
  const [days, setDays] = useState(30);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [analyticsPayload, eventsPayload] = await Promise.all([
          fetchPublicAnalyticsOverview(days),
          fetchPublicAnalyticsEvents(25),
        ]);
        if (!mounted) return;
        setOverview(analyticsPayload);
        setEvents(eventsPayload.results ?? []);
      } catch (err) {
        if (!mounted) return;
        setError(err instanceof ApiError ? err.message : "Could not load public analytics.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, [days]);

  if (loading) {
    return <Shell><Panel><p className="text-sm font-medium text-slate-600">Loading public analytics...</p></Panel></Shell>;
  }

  if (error || !overview) {
    return (
      <Shell>
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Public analytics could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <Link className="mt-5 inline-flex rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/dashboard/observability">
            Back to observability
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
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Public analytics</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Website usage and content signals</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Tracks public page views, document downloads, search queries, no-result searches, most visited pages and low-content public pages for the current institution.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {[7, 30, 90].map((value) => (
              <button
                className={`rounded-xl border px-4 py-2 text-sm font-semibold ${days === value ? "border-blue-600 bg-blue-50 text-blue-700" : "border-slate-300 text-slate-700 hover:border-blue-400 hover:text-blue-700"}`}
                key={value}
                onClick={() => setDays(value)}
                type="button"
              >
                {value} days
              </button>
            ))}
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/observability">
              Tenant health
            </Link>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-5">
        <MetricCard label="Page views" value={overview.summary.page_views} />
        <MetricCard label="Downloads" value={overview.summary.document_downloads} />
        <MetricCard label="Searches" value={overview.summary.searches} />
        <MetricCard label="No-result searches" value={overview.summary.no_result_searches} />
        <MetricCard label="Visitor hashes" value={overview.summary.unique_visitor_hashes} />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <RankingPanel title="Most visited pages" empty="No page-view events recorded yet." rows={overview.most_visited_pages.map((row) => ({ label: row.title || row.path || row.source_type, helper: row.path, count: row.count }))} />
        <RankingPanel title="Top document downloads" empty="No public document downloads recorded yet." rows={overview.top_downloads.map((row) => ({ label: row.title || "Document", helper: row.source_type, count: row.count }))} />
        <RankingPanel title="Top search queries" empty="No public searches recorded yet." rows={overview.search_terms.map((row) => ({ label: row.query, helper: row.source_type, count: row.count }))} />
        <RankingPanel title="No-result searches" empty="No no-result searches recorded yet." rows={overview.no_result_searches.map((row) => ({ label: row.query, helper: row.source_type, count: row.count }))} />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-3">
        <InsightPanel title="Low-content pages" rows={overview.content_insights.low_content_pages.map((row) => ({ id: row.id, title: row.title, helper: `${row.content_length}/${row.threshold} chars · ${row.views} views`, status: "warning" }))} empty="No low-content public pages detected." />
        <InsightPanel title="Zero-view pages" rows={overview.content_insights.zero_view_pages.map((row) => ({ id: row.id, title: row.title, helper: row.slug, status: "warning" }))} empty="No zero-view public pages in this window." />
        <InsightPanel title="Stale public documents" rows={overview.content_insights.stale_public_documents.map((row) => ({ id: row.id, title: row.title, helper: row.lifecycle_status, status: "warning" }))} empty="No stale public documents detected." />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-950">Recent analytics events</h2>
        <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Title / query</th>
                <th className="px-4 py-3">Path</th>
                <th className="px-4 py-3">Results</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {events.length ? events.map((event) => (
                <tr key={event.id}>
                  <td className="px-4 py-3"><StatusBadge value={event.event_type} /></td>
                  <td className="px-4 py-3 font-medium text-slate-900">{event.search_query || event.title || event.source_type}</td>
                  <td className="px-4 py-3 text-slate-500">{event.path}</td>
                  <td className="px-4 py-3 text-slate-500">{event.result_count}</td>
                </tr>
              )) : (
                <tr><td className="px-4 py-6 text-sm text-slate-500" colSpan={4}>No analytics events recorded yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </Shell>
  );
}

function Shell({ children }: { children: ReactNode }) {
  return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>;
}

function Panel({ children }: { children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">{children}</div>;
}

function MetricCard({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
    </div>
  );
}

function RankingPanel({ title, rows, empty }: { title: string; rows: Array<{ label: string; helper: string; count: number }>; empty: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-950">{title}</h2>
      <div className="mt-4 space-y-3">
        {rows.length ? rows.map((row) => (
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-slate-200 p-4" key={`${row.label}-${row.helper}`}>
            <div>
              <p className="font-semibold text-slate-900">{row.label}</p>
              <p className="mt-1 text-sm text-slate-500">{row.helper}</p>
            </div>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-sm font-semibold text-slate-700">{row.count}</span>
          </div>
        )) : <Empty text={empty} />}
      </div>
    </div>
  );
}

function InsightPanel({ title, rows, empty }: { title: string; rows: Array<{ id: string; title: string; helper: string; status: string }>; empty: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-950">{title}</h2>
      <div className="mt-4 space-y-3">
        {rows.length ? rows.map((row) => (
          <div className="rounded-2xl border border-slate-200 p-4" key={row.id}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold text-slate-900">{row.title}</p>
                <p className="mt-1 text-sm text-slate-500">{row.helper}</p>
              </div>
              <StatusBadge value={row.status} />
            </div>
          </div>
        )) : <Empty text={empty} />}
      </div>
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-500">{text}</div>;
}
