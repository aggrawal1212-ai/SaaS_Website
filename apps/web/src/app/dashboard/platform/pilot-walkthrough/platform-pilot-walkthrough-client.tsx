"use client";

import Link from "next/link";
import { PILOT_SAMPLE_ROUTES, PILOT_WALKTHROUGH_COMMANDS, PILOT_WALKTHROUGH_STEPS, type PilotWalkthroughStep } from "../../../../lib/pilot-walkthrough";

function copyText(text: string) {
  if (typeof navigator !== "undefined" && navigator.clipboard) {
    void navigator.clipboard.writeText(text);
  }
}

const audienceLabel: Record<PilotWalkthroughStep["audience"], string> = {
  operator: "Operator prep",
  platform: "Superadmin demo",
  institution: "University admin demo",
  public: "Public visitor demo",
};

export function PlatformPilotWalkthroughClient() {
  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-indigo-200 bg-indigo-50 p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">Local pilot walkthrough</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Operator script for showing the HEI Website Builder</h1>
            <p className="mt-2 max-w-4xl text-sm leading-6 text-slate-700">
              Use this page during a local demonstration. It keeps the flow limited to platform onboarding, institution website setup, complete sample websites, sample-content review and public website browsing.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800" href="/dashboard/platform/pilot-readiness">
              Check readiness
            </Link>
            <Link className="rounded-xl border border-indigo-300 bg-white px-4 py-2 text-sm font-semibold text-indigo-800 hover:border-indigo-500" href="/dashboard/platform/pilot-feedback">
              Capture feedback
            </Link>
            <Link className="rounded-xl border border-indigo-300 bg-white px-4 py-2 text-sm font-semibold text-indigo-800 hover:border-indigo-500" href="/dashboard/platform/tenants">
              Institution onboarding
            </Link>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 lg:grid-cols-5">
        <MetricCard label="Demo acts" value="5" helper="Operator, superadmin, admin, review, public" />
        <MetricCard label="Sample sites" value="7" helper="One per supported institution type" />
        <MetricCard label="Primary command" value="readiness" helper="Run before opening browser" />
        <MetricCard label="Scope" value="website" helper="No ERP/admission workflow" />
        <MetricCard label="Mode" value="local" helper="Deployment remains paused" />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Pre-demo command panel</p>
            <h2 className="mt-1 text-2xl font-bold text-slate-950">Prepare and verify the local pilot</h2>
            <p className="mt-1 text-sm text-slate-600">Copy these from top to bottom. They are explicit write commands only where preparation is intended.</p>
          </div>
          <button className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" type="button" onClick={() => copyText(Object.values(PILOT_WALKTHROUGH_COMMANDS).join("\n"))}>
            Copy all commands
          </button>
        </div>
        <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-5">
          <CommandCard title="Prepare sample sites" command={PILOT_WALKTHROUGH_COMMANDS.prepare} />
          <CommandCard title="Readiness report" command={PILOT_WALKTHROUGH_COMMANDS.readiness} />
          <CommandCard title="API checks" command={PILOT_WALKTHROUGH_COMMANDS.apiChecks} />
          <CommandCard title="Start services" command={PILOT_WALKTHROUGH_COMMANDS.startServices} />
          <CommandCard title="Browser smoke" command={PILOT_WALKTHROUGH_COMMANDS.browserSmoke} />
        </div>
      </section>

      <section className="mt-6 grid gap-5">
        {PILOT_WALKTHROUGH_STEPS.map((step, index) => <WalkthroughStepCard key={step.id} step={step} index={index + 1} />)}
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-emerald-700">Sample website route sheet</p>
            <h2 className="mt-1 text-2xl font-bold text-slate-950">Open these during the public-site demonstration</h2>
            <p className="mt-1 text-sm text-slate-600">Each sample site should show a complete editable HEI website with the same route family.</p>
          </div>
          <Link className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm font-semibold text-emerald-800 hover:border-emerald-500" href="/sample-state-university">
            Open first sample
          </Link>
        </div>
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          {PILOT_SAMPLE_ROUTES.map((sample) => (
            <div key={sample.slug} className="rounded-3xl border border-slate-200 p-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-slate-950">{sample.label}</h3>
                  <p className="mt-1 text-sm text-slate-500">{sample.institutionType} · {sample.slug}</p>
                </div>
                <Link className="rounded-xl bg-slate-950 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800" href={sample.primaryUrl}>Open homepage</Link>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {sample.routes.map((route) => (
                  <Link key={route} className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-300 hover:text-blue-700" href={`${sample.primaryUrl}${route}`}>
                    {route.replace("?", " ?")}
                  </Link>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-2xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function CommandCard({ title, command }: { title: string; command: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-semibold text-slate-950">{title}</p>
        <button className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100" onClick={() => copyText(command)} type="button">Copy</button>
      </div>
      <code className="mt-3 block rounded-xl bg-slate-950 px-3 py-2 text-[11px] leading-5 text-white">{command}</code>
    </div>
  );
}

function WalkthroughStepCard({ step, index }: { step: PilotWalkthroughStep; index: number }) {
  return (
    <article className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="grid gap-5 lg:grid-cols-[0.85fr_1.15fr]">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Step {index} · {audienceLabel[step.audience]}</p>
          <h2 className="mt-1 text-2xl font-bold text-slate-950">{step.title}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">{step.goal}</p>
          {step.route ? (
            <Link className="mt-4 inline-flex rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" href={step.route}>
              Open {step.route}
            </Link>
          ) : null}
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <h3 className="font-semibold text-slate-950">Checklist</h3>
            <ol className="mt-3 space-y-2 text-sm text-slate-700">
              {step.checks.map((item) => <li key={item} className="rounded-xl bg-white px-3 py-2 ring-1 ring-slate-100">{item}</li>)}
            </ol>
          </div>
          <div className="rounded-2xl border border-indigo-100 bg-indigo-50 p-4">
            <h3 className="font-semibold text-slate-950">Talking points</h3>
            <ul className="mt-3 space-y-2 text-sm text-indigo-950">
              {step.talkingPoints.map((item) => <li key={item} className="rounded-xl bg-white/80 px-3 py-2 ring-1 ring-indigo-100">{item}</li>)}
            </ul>
          </div>
        </div>
      </div>
    </article>
  );
}
