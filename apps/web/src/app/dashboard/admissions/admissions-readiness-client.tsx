"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchPrograms, type ProgramItem } from "../../../lib/academic-master-admin";
import {
  createApplicationForm,
  createAdmissionOffering,
  createAdmissionSession,
  createApplicationFeeOrder,
  createFeeHead,
  fetchAdmissionOfferings,
  fetchAdmissionsSummary,
  fetchAdmissionSessions,
  fetchApplicationForms,
  fetchApplications,
  fetchFeeHeads,
  submitApplication,
  type AdmissionOfferingItem,
  type AdmissionsSummary,
  type AdmissionSessionItem,
  type ApplicationFormItem,
  type ApplicationItem,
  type FeeHeadItem,
} from "../../../lib/admissions-admin";
import { StatusBadge } from "../../../components/StatusBadge";

interface State {
  summary: AdmissionsSummary;
  sessions: AdmissionSessionItem[];
  offerings: AdmissionOfferingItem[];
  forms: ApplicationFormItem[];
  feeHeads: FeeHeadItem[];
  applications: ApplicationItem[];
  programs: ProgramItem[];
}

const today = new Date().toISOString().slice(0, 10);

export function AdmissionsReadinessClient() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionForm, setSessionForm] = useState({ name: "Admissions 2026-27", academic_year: "2026-27", status: "open", start_date: today, end_date: "" });
  const [feeForm, setFeeForm] = useState({ code: "APP_FEE", name: "Application Fee", amount_rupees: "500" });

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [summary, sessions, offerings, forms, feeHeads, applications, programs] = await Promise.all([
        fetchAdmissionsSummary(),
        fetchAdmissionSessions(),
        fetchAdmissionOfferings(),
        fetchApplicationForms(),
        fetchFeeHeads(),
        fetchApplications(),
        fetchPrograms(),
      ]);
      setState({ summary, sessions, offerings, forms, feeHeads, applications, programs });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load admissions readiness APIs. Check that the ADMISSIONS module is enabled.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  const defaultSession = state?.sessions[0] ?? null;
  const defaultProgram = state?.programs[0] ?? null;
  const defaultFeeHead = state?.feeHeads.find((item) => item.is_active) ?? state?.feeHeads[0] ?? null;
  const offeredProgramIds = useMemo(() => new Set(state?.offerings.map((item) => item.program) ?? []), [state?.offerings]);

  async function createSession(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    await createAdmissionSession({ ...sessionForm, end_date: sessionForm.end_date || null });
    setMessage("Admission session created.");
    await load();
  }

  async function addDefaultOffering() {
    if (!defaultSession || !defaultProgram) return;
    setMessage(null);
    await createAdmissionOffering({ session: defaultSession.id, program: defaultProgram.id, seats: 60, eligibility: "Configure eligibility rules before production use." });
    setMessage("Program offering created for the selected session.");
    await load();
  }

  async function addDefaultForm() {
    if (!defaultSession) return;
    setMessage(null);
    await createApplicationForm({ session: defaultSession.id, name: "UG Application Form", status: "active" });
    setMessage("Application form shell created.");
    await load();
  }

  async function createFee(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    const amount = Math.round(Number(feeForm.amount_rupees || 0) * 100);
    await createFeeHead({ code: feeForm.code, name: feeForm.name, amount_paise: amount, is_active: true });
    setMessage("Fee head created.");
    await load();
  }

  async function submitDraft(application: ApplicationItem) {
    setMessage(null);
    await submitApplication(application.id);
    setMessage(`Application ${application.application_number} submitted.`);
    await load();
  }

  async function createFeeOrder(application: ApplicationItem) {
    if (!defaultFeeHead) return;
    setMessage(null);
    const order = await createApplicationFeeOrder(application.id, defaultFeeHead.id);
    setMessage(`Mock/local payment order created: ${order.order_id}`);
    await load();
  }

  if (loading) {
    return <PageShell><p className="text-sm text-slate-600">Loading admissions readiness...</p></PageShell>;
  }

  if (error || !state) {
    return <PageShell><ErrorBox message={error ?? "Admissions data unavailable."} onRetry={load} /></PageShell>;
  }

  return (
    <PageShell>
      <div className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Future module readiness</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-950">Admissions setup</h1>
          <p className="mt-2 text-sm text-slate-600">Local-only readiness for sessions, offerings, forms, fee heads, applications, and payment-order handoff.</p>
        </div>
        <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/modules">Module configuration</Link>
      </div>

      {message ? <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <Metric label="Readiness" value={`${state.summary.readiness_percentage}%`} helper={state.summary.modules.admissions_enabled ? "Admissions enabled" : "Module disabled"} />
        <Metric label="Open sessions" value={String(state.summary.counts.open_sessions ?? 0)} helper={`${state.summary.counts.sessions ?? 0} total sessions`} />
        <Metric label="Applications" value={String(state.summary.counts.applications ?? 0)} helper="Local records" />
        <Metric label="Fee heads" value={String(state.summary.counts.active_fee_heads ?? 0)} helper="Active fee definitions" />
      </section>

      {state.summary.missing_steps.length ? (
        <section className="mt-6 rounded-3xl border border-amber-200 bg-amber-50 p-6">
          <h2 className="font-semibold text-amber-950">Readiness gaps</h2>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-amber-900">
            {state.summary.missing_steps.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      ) : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={createSession}>
          <h2 className="text-lg font-semibold text-slate-950">Create admission session</h2>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <Input label="Name" value={sessionForm.name} onChange={(value) => setSessionForm((old) => ({ ...old, name: value }))} />
            <Input label="Academic year" value={sessionForm.academic_year} onChange={(value) => setSessionForm((old) => ({ ...old, academic_year: value }))} />
            <Input label="Start date" type="date" value={sessionForm.start_date} onChange={(value) => setSessionForm((old) => ({ ...old, start_date: value }))} />
            <Input label="End date" type="date" value={sessionForm.end_date} onChange={(value) => setSessionForm((old) => ({ ...old, end_date: value }))} />
          </div>
          <button className="mt-4 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Create session</button>
        </form>

        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={createFee}>
          <h2 className="text-lg font-semibold text-slate-950">Create fee head</h2>
          <div className="mt-4 grid gap-3 md:grid-cols-3">
            <Input label="Code" value={feeForm.code} onChange={(value) => setFeeForm((old) => ({ ...old, code: value }))} />
            <Input label="Name" value={feeForm.name} onChange={(value) => setFeeForm((old) => ({ ...old, name: value }))} />
            <Input label="Amount ₹" type="number" value={feeForm.amount_rupees} onChange={(value) => setFeeForm((old) => ({ ...old, amount_rupees: value }))} />
          </div>
          <button className="mt-4 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Create fee</button>
        </form>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-3">
        <ActionCard title="Program offering" helper={defaultSession && defaultProgram ? `${defaultProgram.name} in ${defaultSession.name}` : "Create a session and program first."} button="Add default offering" disabled={!defaultSession || !defaultProgram || (defaultProgram ? offeredProgramIds.has(defaultProgram.id) : false)} onClick={addDefaultOffering} />
        <ActionCard title="Application form shell" helper={defaultSession ? `For ${defaultSession.name}` : "Create an admission session first."} button="Create active form" disabled={!defaultSession} onClick={addDefaultForm} />
        <ActionCard title="Payments" helper="Use the Payments screen to configure mock gateway and simulate fee payment." button="Open payments" href="/dashboard/payments" />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <ListCard title="Sessions" rows={state.sessions.map((item) => ({ key: item.id, title: item.name, meta: `${item.academic_year} · ${item.offering_count ?? 0} offerings · ${item.application_count ?? 0} applications`, status: item.status }))} />
        <ListCard title="Fee heads" rows={state.feeHeads.map((item) => ({ key: item.id, title: item.name, meta: `${item.code} · ₹${item.amount_rupees}`, status: item.is_active ? "active" : "inactive" }))} />
        <ListCard title="Offerings" rows={state.offerings.map((item) => ({ key: item.id, title: item.program_name, meta: `${item.session_name} · ${item.seats} seats`, status: item.program_code }))} />
        <ListCard title="Forms" rows={state.forms.map((item) => ({ key: item.id, title: item.name, meta: `${item.session_name} · ${item.field_count ?? 0} fields`, status: item.status }))} />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-950">Applications</h2>
        <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Application</th><th className="px-4 py-3">Program</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-200">
              {state.applications.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-3"><p className="font-medium text-slate-900">{item.application_number}</p><p className="text-slate-500">{item.applicant_name || item.applicant_email}</p></td>
                  <td className="px-4 py-3 text-slate-600">{item.program_name}</td>
                  <td className="px-4 py-3"><StatusBadge value={item.status} /></td>
                  <td className="px-4 py-3"><div className="flex flex-wrap gap-2">{item.status === "draft" ? <button className="rounded-lg border px-3 py-1 font-semibold" onClick={() => submitDraft(item)}>Submit</button> : null}{defaultFeeHead && ["submitted", "fee_pending"].includes(item.status) ? <button className="rounded-lg border px-3 py-1 font-semibold" onClick={() => createFeeOrder(item)}>Create fee order</button> : null}</div></td>
                </tr>
              ))}
              {!state.applications.length ? <tr><td className="px-4 py-6 text-slate-500" colSpan={4}>No applications found. Demo seed creates one sample application.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </section>
    </PageShell>
  );
}

function PageShell({ children }: { children: ReactNode }) { return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>; }
function Metric({ label, value, helper }: { label: string; value: string; helper: string }) { return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold text-slate-950">{value}</p><p className="mt-1 text-sm text-slate-500">{helper}</p></div>; }
function Input({ label, value, onChange, type = "text" }: { label: string; value: string; onChange: (value: string) => void; type?: string }) { return <label className="block text-sm font-medium text-slate-700">{label}<input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" type={type} value={value} onChange={(event) => onChange(event.target.value)} /></label>; }
function ActionCard({ title, helper, button, onClick, disabled, href }: { title: string; helper: string; button: string; onClick?: () => void; disabled?: boolean; href?: string }) { return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="font-semibold text-slate-950">{title}</h2><p className="mt-2 text-sm text-slate-600">{helper}</p>{href ? <Link className="mt-4 inline-flex rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold" href={href}>{button}</Link> : <button className="mt-4 rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50" disabled={disabled} onClick={onClick}>{button}</button>}</div>; }
function ListCard({ title, rows }: { title: string; rows: Array<{ key: string; title: string; meta: string; status: string }> }) { return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="text-lg font-semibold text-slate-950">{title}</h2><div className="mt-4 space-y-3">{rows.length ? rows.map((row) => <div className="rounded-2xl border border-slate-200 p-4" key={row.key}><div className="flex items-start justify-between gap-3"><div><p className="font-medium text-slate-900">{row.title}</p><p className="mt-1 text-sm text-slate-500">{row.meta}</p></div><StatusBadge value={row.status} /></div></div>) : <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No records yet.</p>}</div></div>; }
function ErrorBox({ message, onRetry }: { message: string; onRetry: () => void }) { return <div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-red-800"><h1 className="text-lg font-semibold">Admissions screen unavailable</h1><p className="mt-2 text-sm">{message}</p><button className="mt-4 rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={onRetry}>Retry</button></div>; }
