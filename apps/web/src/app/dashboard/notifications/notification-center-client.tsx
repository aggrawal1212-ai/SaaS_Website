"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  archiveNotification,
  fetchNotifications,
  fetchNotificationSummary,
  generateDisclosureReviewReminders,
  markAllNotificationsRead,
  markNotificationRead,
  type NotificationFilters,
  type NotificationItem,
  type NotificationSummary,
} from "../../../lib/notification-admin";
import { StatusBadge } from "../../../components/StatusBadge";

interface NotificationState {
  summary: NotificationSummary;
  notifications: NotificationItem[];
  count: number;
  next: string | null;
  previous: string | null;
}

const initialFilters: NotificationFilters = { status: "unread", category: "", severity: "", page: 1 };

export function NotificationCenterClient() {
  const [data, setData] = useState<NotificationState | null>(null);
  const [filters, setFilters] = useState<NotificationFilters>(initialFilters);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load(activeFilters = filters) {
    setLoading(true);
    setError(null);
    try {
      const [summary, page] = await Promise.all([
        fetchNotificationSummary(),
        fetchNotifications(activeFilters),
      ]);
      setData({ summary, notifications: page.results, count: page.count, next: page.next, previous: page.previous });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load notification data from the local API.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load(filters);
  }, [filters]);

  async function runAction(action: () => Promise<unknown>, success: string) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(success);
      await load(filters);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  function updateFilter(key: keyof NotificationFilters, value: string | number) {
    setFilters((current) => ({ ...current, [key]: value, page: key === "page" ? Number(value) : 1 }));
  }

  const page = Number(filters.page ?? 1);

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Notifications and review reminders</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Notification center</h1>
          <p className="mt-2 text-sm text-slate-600">
            Local-first in-app notification foundation for UGC review reminders. External email/SMS/WhatsApp delivery can be layered later.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard">
            Dashboard
          </Link>
          <button
            className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            disabled={busy}
            onClick={() => runAction(() => generateDisclosureReviewReminders(14), "Review reminder generation completed.")}
          >
            Generate review reminders
          </button>
        </div>
      </header>

      {error ? <Alert tone="error" text={error} /> : null}
      {message ? <Alert tone="success" text={message} /> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <Metric label="Unread" value={String(data?.summary.unread ?? 0)} />
        <Metric label="Critical" value={String(data?.summary.critical ?? 0)} />
        <Metric label="Warning" value={String(data?.summary.warning ?? 0)} />
        <Metric label="Total" value={String(data?.summary.total ?? 0)} />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div className="grid gap-3 md:grid-cols-3">
            <Select label="Status" value={String(filters.status ?? "")} onChange={(value) => updateFilter("status", value)} options={["", "unread", "read", "archived"]} />
            <Select label="Category" value={String(filters.category ?? "")} onChange={(value) => updateFilter("category", value)} options={["", "disclosure_review", "workflow", "document", "system"]} />
            <Select label="Severity" value={String(filters.severity ?? "")} onChange={(value) => updateFilter("severity", value)} options={["", "info", "success", "warning", "critical"]} />
          </div>
          <button
            className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700 disabled:opacity-60"
            disabled={busy || !data?.summary.unread}
            onClick={() => runAction(markAllNotificationsRead, "All unread notifications marked as read.")}
          >
            Mark all read
          </button>
        </div>

        <div className="mt-5 overflow-hidden rounded-2xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Notification</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Due</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {loading ? (
                <tr><td className="px-4 py-6 text-slate-500" colSpan={6}>Loading notifications...</td></tr>
              ) : data?.notifications.length ? data.notifications.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-950">{item.title}</p>
                    <p className="mt-1 text-sm text-slate-600">{item.message}</p>
                    {item.action_url ? <Link className="mt-2 inline-block text-sm font-semibold text-blue-700 hover:underline" href={item.action_url}>Open related record</Link> : null}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{labelize(item.category)}</td>
                  <td className="px-4 py-3"><StatusBadge value={item.severity} /></td>
                  <td className="px-4 py-3"><StatusBadge value={item.status} /></td>
                  <td className="px-4 py-3 text-slate-600">{item.due_at ? new Date(item.due_at).toLocaleDateString() : "—"}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-col gap-2">
                      {item.status === "unread" ? (
                        <button className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700" disabled={busy} onClick={() => runAction(() => markNotificationRead(item.id), "Notification marked as read.")}>Mark read</button>
                      ) : null}
                      {item.status !== "archived" ? (
                        <button className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700" disabled={busy} onClick={() => runAction(() => archiveNotification(item.id), "Notification archived.")}>Archive</button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              )) : (
                <tr><td className="px-4 py-6 text-slate-500" colSpan={6}>No notifications found for the selected filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-between text-sm text-slate-600">
          <span>{data ? `${data.count} records` : "No records"}</span>
          <div className="flex gap-2">
            <button className="rounded-lg border border-slate-300 px-3 py-1 font-semibold disabled:opacity-50" disabled={!data?.previous || page <= 1} onClick={() => updateFilter("page", page - 1)}>Previous</button>
            <span className="px-2 py-1">Page {page}</span>
            <button className="rounded-lg border border-slate-300 px-3 py-1 font-semibold disabled:opacity-50" disabled={!data?.next} onClick={() => updateFilter("page", page + 1)}>Next</button>
          </div>
        </div>
      </section>
    </main>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
    </div>
  );
}

function Select({ label, value, options, onChange }: { label: string; value: string; options: string[]; onChange: (value: string) => void }) {
  return (
    <label className="text-sm font-medium text-slate-700">
      {label}
      <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => <option key={option} value={option}>{option ? labelize(option) : "All"}</option>)}
      </select>
    </label>
  );
}

function Alert({ tone, text }: { tone: "error" | "success"; text: string }) {
  const cls = tone === "error" ? "border-red-200 bg-red-50 text-red-800" : "border-emerald-200 bg-emerald-50 text-emerald-800";
  return <div className={`mt-4 rounded-2xl border p-4 text-sm ${cls}`}>{text}</div>;
}

function labelize(value: string) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (char) => char.toUpperCase());
}
