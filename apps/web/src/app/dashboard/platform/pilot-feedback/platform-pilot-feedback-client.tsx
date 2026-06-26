"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  PILOT_FEEDBACK_CHECKLIST,
  PILOT_FEEDBACK_COPY_TEMPLATE,
  PILOT_FEEDBACK_SECTIONS,
  PILOT_FEEDBACK_STORAGE_KEY,
  buildPilotFeedbackMarkdown,
  type PilotFeedbackChecklistItem,
} from "../../../../lib/pilot-feedback";

function copyText(text: string) {
  if (typeof navigator !== "undefined" && navigator.clipboard) {
    void navigator.clipboard.writeText(text);
  }
}

function downloadText(filename: string, content: string, mimeType = "text/plain") {
  if (typeof document === "undefined") return;
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const element = document.createElement("a");
  element.href = url;
  element.download = filename;
  element.click();
  URL.revokeObjectURL(url);
}

export function PlatformPilotFeedbackClient() {
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [summary, setSummary] = useState("");

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(PILOT_FEEDBACK_STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as { checked?: Record<string, boolean>; notes?: Record<string, string>; summary?: string };
      setChecked(parsed.checked || {});
      setNotes(parsed.notes || {});
      setSummary(parsed.summary || "");
    } catch {
      // Ignore invalid local storage payloads and start a fresh feedback session.
    }
  }, []);

  useEffect(() => {
    try {
      window.localStorage.setItem(PILOT_FEEDBACK_STORAGE_KEY, JSON.stringify({ checked, notes, summary }));
    } catch {
      // Local storage may be unavailable in strict browser settings; the page remains usable.
    }
  }, [checked, notes, summary]);

  const completed = useMemo(() => Object.values(checked).filter(Boolean).length, [checked]);
  const total = PILOT_FEEDBACK_CHECKLIST.length;
  const markdown = useMemo(() => buildPilotFeedbackMarkdown(checked, notes, summary), [checked, notes, summary]);

  function resetSession() {
    setChecked({});
    setNotes({});
    setSummary("");
    try {
      window.localStorage.removeItem(PILOT_FEEDBACK_STORAGE_KEY);
    } catch {
      // Ignore local storage errors.
    }
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-purple-700">Local pilot feedback</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Capture reviewer feedback while walking through the pilot</h1>
            <p className="mt-2 max-w-4xl text-sm leading-6 text-slate-600">
              Use this local-only checklist during the demonstration. It stores notes in this browser only and does not write to the backend database.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl bg-purple-700 px-4 py-2 text-sm font-semibold text-white hover:bg-purple-800" href="/dashboard/platform/pilot-walkthrough">
              Open walkthrough
            </Link>
            <Link className="rounded-xl border border-purple-200 bg-purple-50 px-4 py-2 text-sm font-semibold text-purple-800 hover:border-purple-400" href="/dashboard/platform/pilot-readiness">
              Check readiness
            </Link>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <MetricCard label="Checklist" value={`${completed}/${total}`} helper="Items marked clear" />
        <MetricCard label="Notes" value={Object.values(notes).filter((value) => value.trim()).length} helper="Items with comments" />
        <MetricCard label="Storage" value="browser" helper="No backend write" />
        <MetricCard label="Scope" value="website" helper="No ERP workflow" />
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[1fr_0.8fr]">
        <div className="space-y-5">
          {PILOT_FEEDBACK_SECTIONS.map((section) => {
            const items = PILOT_FEEDBACK_CHECKLIST.filter((item) => item.section === section.id);
            return (
              <article key={section.id} className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                  <div>
                    <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">{section.audience}</p>
                    <h2 className="mt-1 text-2xl font-bold text-slate-950">{section.title}</h2>
                    <p className="mt-2 text-sm leading-6 text-slate-600">{section.goal}</p>
                  </div>
                  {section.route ? (
                    <Link className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:text-blue-700" href={section.route}>
                      Open route
                    </Link>
                  ) : null}
                </div>
                <div className="mt-5 space-y-3">
                  {items.map((item) => (
                    <FeedbackItem
                      key={item.id}
                      item={item}
                      checked={Boolean(checked[item.id])}
                      note={notes[item.id] || ""}
                      onChecked={(value) => setChecked((current) => ({ ...current, [item.id]: value }))}
                      onNote={(value) => setNotes((current) => ({ ...current, [item.id]: value }))}
                    />
                  ))}
                </div>
              </article>
            );
          })}
        </div>

        <aside className="space-y-6">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">Decision notes</p>
            <h2 className="mt-1 text-2xl font-bold text-slate-950">Final local pilot summary</h2>
            <textarea
              className="mt-4 min-h-40 w-full rounded-2xl border border-slate-200 p-4 text-sm text-slate-800 outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
              value={summary}
              onChange={(event) => setSummary(event.target.value)}
              placeholder="Example: Ready for controlled pilot after replacing sample gallery images and simplifying the access-code handoff wording."
            />
            <div className="mt-4 flex flex-wrap gap-3">
              <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" type="button" onClick={() => copyText(markdown)}>
                Copy markdown
              </button>
              <button className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" type="button" onClick={() => downloadText("local-pilot-feedback.md", markdown)}>
                Download .md
              </button>
              <button className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" type="button" onClick={() => downloadText("local-pilot-feedback.json", JSON.stringify({ checked, notes, summary }, null, 2), "application/json")}>
                Download .json
              </button>
              <button className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-sm font-semibold text-red-700 hover:border-red-300" type="button" onClick={resetSession}>
                Reset
              </button>
            </div>
          </div>

          <div className="rounded-3xl border border-amber-200 bg-amber-50 p-6 text-amber-950 shadow-sm">
            <p className="text-sm font-semibold uppercase tracking-wide text-amber-700">Suggested feedback format</p>
            <pre className="mt-3 whitespace-pre-wrap rounded-2xl bg-white/80 p-4 text-xs leading-5 text-slate-800 ring-1 ring-amber-100">{PILOT_FEEDBACK_COPY_TEMPLATE}</pre>
            <button className="mt-4 rounded-xl bg-amber-700 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-800" type="button" onClick={() => copyText(PILOT_FEEDBACK_COPY_TEMPLATE)}>
              Copy template
            </button>
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Route sequence</p>
            <div className="mt-4 grid gap-2">
              <RouteLink href="/dashboard/platform/pilot-readiness" label="Pilot readiness" />
              <RouteLink href="/dashboard/platform/pilot-walkthrough" label="Pilot walkthrough" />
              <RouteLink href="/dashboard/platform/tenants" label="Institution onboarding" />
              <RouteLink href="/dashboard/website/setup" label="Start Website" />
              <RouteLink href="/dashboard/website" label="Website dashboard" />
              <RouteLink href="/sample-state-university" label="Sample public site" />
            </div>
          </div>
        </aside>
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

function FeedbackItem({ item, checked, note, onChecked, onNote }: { item: PilotFeedbackChecklistItem; checked: boolean; note: string; onChecked: (value: boolean) => void; onNote: (value: string) => void }) {
  return (
    <div className={`rounded-2xl border p-4 ${checked ? "border-emerald-200 bg-emerald-50" : "border-slate-200 bg-slate-50"}`}>
      <label className="flex cursor-pointer items-start gap-3">
        <input className="mt-1 h-4 w-4 rounded border-slate-300 text-emerald-700" type="checkbox" checked={checked} onChange={(event) => onChecked(event.target.checked)} />
        <span>
          <span className="block font-semibold text-slate-950">{item.label}</span>
          <span className="mt-1 block text-sm leading-6 text-slate-600">{item.expected}</span>
        </span>
      </label>
      <textarea
        className="mt-3 min-h-20 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-800 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
        value={note}
        onChange={(event) => onNote(event.target.value)}
        placeholder="Record issue, reviewer quote, local command failure or improvement request."
      />
    </div>
  );
}

function RouteLink({ href, label }: { href: string; label: string }) {
  return (
    <Link className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:text-blue-700" href={href}>
      {label}
      <span className="mt-1 block text-xs font-normal text-slate-500">{href}</span>
    </Link>
  );
}
