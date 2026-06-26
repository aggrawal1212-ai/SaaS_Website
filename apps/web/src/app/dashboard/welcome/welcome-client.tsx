"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  downloadTenantStarterDataPackage,
  fetchTenantHandoffMarkdown,
  fetchTenantWelcomePackage,
  type TenantHelpCard,
  type TenantWelcomeChecklistItem,
  type TenantWelcomePackage,
} from "../../../lib/onboarding";

export function WelcomeClient() {
  const [packageData, setPackageData] = useState<TenantWelcomePackage | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function loadWelcome() {
    setLoading(true);
    setError(null);
    try {
      setPackageData(await fetchTenantWelcomePackage());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the welcome page.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadWelcome();
  }, []);

  async function handleMarkdown() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const markdown = await fetchTenantHandoffMarkdown();
      const blob = new Blob([markdown], { type: "text/markdown" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${packageData?.tenant.slug ?? "institution"}_setup_summary.md`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setMessage("Setup summary downloaded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download setup summary.");
    } finally {
      setBusy(false);
    }
  }

  async function handleStarterPackage() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await downloadTenantStarterDataPackage(packageData?.starter_data_package.filename ?? "starter_data_package.zip");
      setMessage("Starter data package downloaded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download starter data package.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <main className="mx-auto max-w-6xl px-6 py-10"><Panel>Loading welcome page...</Panel></main>;
  }

  if (error && !packageData) {
    return <main className="mx-auto max-w-4xl px-6 py-10"><div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-sm text-red-800">{error}</div></main>;
  }

  if (!packageData) return null;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-blue-200 bg-blue-50 p-6 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Welcome</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{packageData.tenant.name}</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
              Use the actions below to prepare the public website, manage content, and assign staff access.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white" href="/dashboard/website/setup">Start Website</Link>
            <Link className="rounded-xl border border-blue-300 bg-white px-4 py-2 text-sm font-semibold text-blue-700" href="/dashboard">Dashboard</Link>
            <Link className="rounded-xl border border-blue-300 bg-white px-4 py-2 text-sm font-semibold text-blue-700" href={packageData.handoff.public_preview_url}>Preview website</Link>
          </div>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">{message}</div> : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Website actions</h2>
            <p className="mt-1 text-sm text-slate-600">Open the core areas needed to prepare and maintain the institution website.</p>
          </div>
          <div className="mt-5 grid gap-3 md:grid-cols-2">
            {packageData.checklist.map((item) => <ActionRow key={item.key} item={item} />)}
          </div>
        </div>

        <aside className="space-y-6">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Useful files</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">Download starter data and a compact institution setup note when needed.</p>
            <div className="mt-5 grid gap-3">
              <button disabled={busy} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:bg-slate-400" onClick={handleMarkdown}>Download setup summary</button>
              <button disabled={busy} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" onClick={handleStarterPackage}>Download starter files</button>
            </div>
            <div className="mt-5 rounded-2xl bg-slate-50 p-4 text-xs text-slate-600">
              <p className="font-semibold text-slate-800">Starter package contains:</p>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {packageData.starter_data_package.files.slice(2).map((file) => <li key={file.name}>{file.name}</li>)}
              </ul>
            </div>
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Help cards</h2>
            <div className="mt-4 space-y-3">
              {packageData.help_cards.map((card) => <HelpCard key={card.key} card={card} />)}
            </div>
          </div>
        </aside>
      </section>
    </main>
  );
}

function Panel({ children }: { children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-8 text-sm text-slate-600 shadow-sm">{children}</div>;
}

function ActionRow({ item }: { item: TenantWelcomeChecklistItem }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex h-full flex-col gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold text-slate-950">{item.title}</h3>
            {item.required ? <span className="rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-700">Required</span> : null}
          </div>
          <p className="mt-1 text-xs font-medium text-slate-500">Owner: {item.owner_role}</p>
        </div>
        <Link className="mt-auto inline-flex w-fit rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700" href={item.action_url}>Open</Link>
      </div>
    </div>
  );
}

function HelpCard({ card }: { card: TenantHelpCard }) {
  return (
    <div className="rounded-2xl bg-slate-50 p-4 text-sm">
      <p className="font-semibold text-slate-950">{card.title}</p>
      <p className="mt-1 text-slate-600">{card.summary}</p>
      <div className="mt-3 flex items-center justify-between gap-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">{card.audience}</span>
        {card.action_url.startsWith("/api/") ? <span className="text-xs text-slate-500">Use download button above</span> : <Link className="text-sm font-semibold text-blue-700" href={card.action_url}>{card.action_label}</Link>}
      </div>
    </div>
  );
}
