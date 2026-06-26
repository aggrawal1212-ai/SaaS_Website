"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";

import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, logout, type CurrentUser } from "../../../lib/auth";
import { fetchDisclosureItems, type DisclosureItem } from "../../../lib/disclosures";
import { hasPermission } from "../../../lib/permissions";
import { StatusBadge } from "../../../components/StatusBadge";

export function DisclosuresClient() {
  const [items, setItems] = useState<DisclosureItem[]>([]);
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [section, setSection] = useState("all");
  const [status, setStatus] = useState("all");

  useEffect(() => {
    let isMounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [user, disclosureItems] = await Promise.all([
          fetchCurrentUser(),
          fetchDisclosureItems(),
        ]);
        if (!isMounted) return;
        setCurrentUser(user);
        setItems(disclosureItems);
      } catch (err) {
        if (!isMounted) return;
        if (err instanceof ApiError) {
          setError(err.message);
          if (err.status === 401) window.location.href = "/auth/login";
        } else {
          setError("Could not load the disclosure items.");
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    load();
    return () => {
      isMounted = false;
    };
  }, []);

  const sections = useMemo(() => {
    return Array.from(new Set(items.map((item) => item.section))).sort();
  }, [items]);

  const statuses = useMemo(() => {
    return Array.from(new Set(items.map((item) => item.status))).sort();
  }, [items]);

  const filteredItems = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return items.filter((item) => {
      const matchesQuery = !normalizedQuery || [item.code, item.title, item.section]
        .join(" ")
        .toLowerCase()
        .includes(normalizedQuery);
      const matchesSection = section === "all" || item.section === section;
      const matchesStatus = status === "all" || item.status === status;
      return matchesQuery && matchesSection && matchesStatus;
    });
  }, [items, query, section, status]);

  const summary = useMemo(() => {
    return items.reduce(
      (acc, item) => {
        acc.total += 1;
        acc[item.status] = (acc[item.status] ?? 0) + 1;
        return acc;
      },
      { total: 0 } as Record<string, number>,
    );
  }, [items]);

  async function handleLogout() {
    await logout();
    window.location.href = "/auth/login";
  }

  if (loading) {
    return <PageShell><NoticeCard tone="neutral" title="Loading disclosure items" body="Reading institution disclosure items." /></PageShell>;
  }

  if (error) {
    return (
      <PageShell>
        <NoticeCard tone="danger" title="Could not load disclosures" body={error} />
      </PageShell>
    );
  }

  return (
    <PageShell onLogout={handleLogout} currentUser={currentUser}>
      <section className="grid gap-4 md:grid-cols-4">
        <MetricCard label="Total items" value={String(summary.total)} />
        <MetricCard label="Published" value={String(summary.published ?? 0)} />
        <MetricCard label="Under review" value={String(summary.under_review ?? 0)} />
        <MetricCard label="Not applicable" value={String(summary.not_applicable ?? 0)} />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">UGC disclosure register</h2>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-600">
              Edit, submit, approve, and publish mandatory public self-disclosure items. The backend still enforces every permission; this screen only exposes the matching UI controls.
            </p>
          </div>
          <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href="/dashboard">
            Back to dashboard
          </Link>
        </div>

        <div className="mt-6 grid gap-3 md:grid-cols-[1.3fr_0.7fr_0.7fr]">
          <label className="block">
            <span className="text-sm font-medium text-slate-700">Search</span>
            <input
              className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
              placeholder="Search by UGC code, title, or section"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <label className="block">
            <span className="text-sm font-medium text-slate-700">Section</span>
            <select
              className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
              value={section}
              onChange={(event) => setSection(event.target.value)}
            >
              <option value="all">All sections</option>
              {sections.map((sectionCode) => <option key={sectionCode} value={sectionCode}>{sectionCode}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-sm font-medium text-slate-700">Status</span>
            <select
              className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
              value={status}
              onChange={(event) => setStatus(event.target.value)}
            >
              <option value="all">All statuses</option>
              {statuses.map((statusCode) => <option key={statusCode} value={statusCode}>{statusCode.replaceAll("_", " ")}</option>)}
            </select>
          </label>
        </div>

        <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">UGC item</th>
                <th className="px-4 py-3">Section</th>
                <th className="px-4 py-3">Content type</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filteredItems.length ? filteredItems.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900">{item.title}</p>
                    <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{item.code}</p>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{item.section}</td>
                  <td className="px-4 py-3 text-slate-600">{item.expected_content_type.replaceAll("_", " ")}</td>
                  <td className="px-4 py-3"><StatusBadge value={item.status} /></td>
                  <td className="px-4 py-3 text-right">
                    <Link className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/dashboard/disclosures/${item.id}`}>
                      {hasPermission(currentUser, "disclosures.edit") ? "Open / Edit" : "Open"}
                    </Link>
                  </td>
                </tr>
              )) : (
                <tr>
                  <td className="px-4 py-8 text-center text-slate-500" colSpan={5}>No disclosure items match the selected filters.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </PageShell>
  );
}

function PageShell({ children, currentUser, onLogout }: { children: ReactNode; currentUser?: CurrentUser | null; onLogout?: () => void }) {
  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">UGC compliance workflow</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Public self-disclosure</h1>
          <p className="mt-2 text-sm text-slate-600">
            {tenant ? tenant.name : "Institution dashboard"}{currentUser ? ` · ${currentUser.user.email}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {tenant ? <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={`/${tenant.slug}`}>Public site</Link> : null}
          {onLogout ? <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" onClick={onLogout}>Logout</button> : null}
        </div>
      </header>
      {children}
    </main>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
    </div>
  );
}

function NoticeCard({ title, body, tone }: { title: string; body: string; tone: "neutral" | "danger" }) {
  const classes = tone === "danger" ? "border-red-200 bg-red-50 text-red-800" : "border-slate-200 bg-white text-slate-800";
  return (
    <div className={`rounded-3xl border p-8 shadow-sm ${classes}`}>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-sm leading-6">{body}</p>
      <Link className="mt-5 inline-block rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white" href="/dashboard">
        Back to dashboard
      </Link>
    </div>
  );
}
