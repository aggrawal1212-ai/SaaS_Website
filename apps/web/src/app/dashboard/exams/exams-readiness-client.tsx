"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchPrograms, type ProgramItem } from "../../../lib/academic-master-admin";
import { StatusBadge } from "../../../components/StatusBadge";
import {
  createExamCandidate,
  createExamCentre,
  createExamRoom,
  createExamSession,
  createExamTimetableEntry,
  createInvigilationAssignment,
  createSeatAssignment,
  fetchExamCandidates,
  fetchExamCentres,
  fetchExamRooms,
  fetchExamSessions,
  fetchExamTimetable,
  fetchExamsSummary,
  fetchInvigilationAssignments,
  fetchSeatAssignments,
  type ExamCandidateItem,
  type ExamCentreItem,
  type ExamRoomItem,
  type ExamSessionItem,
  type ExamsSummary,
  type ExamTimetableItem,
  type InvigilationAssignmentItem,
  type SeatAssignmentItem,
} from "../../../lib/exam-admin";

interface State {
  summary: ExamsSummary;
  sessions: ExamSessionItem[];
  centres: ExamCentreItem[];
  rooms: ExamRoomItem[];
  timetable: ExamTimetableItem[];
  candidates: ExamCandidateItem[];
  seats: SeatAssignmentItem[];
  invigilation: InvigilationAssignmentItem[];
  programs: ProgramItem[];
}

const today = new Date().toISOString().slice(0, 10);

export function ExamsReadinessClient() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionForm, setSessionForm] = useState({ name: "B.Sc. Semester Exam June 2026", academic_year: "2025-26", exam_type: "semester", status: "scheduled", start_date: today, end_date: "" });
  const [centreForm, setCentreForm] = useState({ code: "C001", name: "Main Exam Centre", address: "Main campus" });

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [summary, sessions, centres, rooms, timetable, candidates, seats, invigilation, programs] = await Promise.all([
        fetchExamsSummary(),
        fetchExamSessions(),
        fetchExamCentres(),
        fetchExamRooms(),
        fetchExamTimetable(),
        fetchExamCandidates(),
        fetchSeatAssignments(),
        fetchInvigilationAssignments(),
        fetchPrograms(),
      ]);
      setState({ summary, sessions, centres, rooms, timetable, candidates, seats, invigilation, programs });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load exam management APIs. Check that EXAM_MANAGEMENT is enabled.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  const defaultSession = state?.sessions[0] ?? null;
  const defaultCentre = state?.centres[0] ?? null;
  const defaultRoom = state?.rooms[0] ?? null;
  const defaultProgram = state?.programs[0] ?? null;
  const defaultTimetable = state?.timetable[0] ?? null;
  const unseatedCandidate = state?.candidates.find((candidate) => !state.seats.some((seat) => seat.candidate === candidate.id)) ?? null;

  async function submitSession(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    await createExamSession({ ...sessionForm, end_date: sessionForm.end_date || null });
    setMessage("Exam session created.");
    await load();
  }

  async function submitCentre(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    await createExamCentre({ ...centreForm, is_active: true });
    setMessage("Exam centre created.");
    await load();
  }

  async function addDefaultRoom() {
    if (!defaultCentre) return;
    setMessage(null);
    await createExamRoom({ centre: defaultCentre.id, room_number: `R-${String((state?.rooms.length ?? 0) + 101)}`, building: "Main Block", floor: "Ground", capacity: 40, is_active: true });
    setMessage("Exam room created.");
    await load();
  }

  async function addDefaultTimetable() {
    if (!defaultSession) return;
    setMessage(null);
    await createExamTimetableEntry({
      session: defaultSession.id,
      program: defaultProgram?.id ?? null,
      course_code: defaultProgram?.code ?? "BSC-PHY-S2",
      course_title: defaultProgram?.name ?? "B.Sc. Physics Semester II",
      paper_code: `PHY-${200 + (state?.timetable.length ?? 1)}`,
      paper_title: "Mechanics and Properties of Matter",
      paper_type: "theory",
      exam_date: defaultSession.start_date ?? today,
      start_time: "10:00:00",
      end_time: "13:00:00",
      max_marks: 80,
      min_marks: 27,
    });
    setMessage("Timetable entry created.");
    await load();
  }

  async function addDefaultCandidate() {
    if (!defaultSession) return;
    setMessage(null);
    const sequence = (state?.candidates.length ?? 0) + 1;
    await createExamCandidate({
      session: defaultSession.id,
      program: defaultProgram?.id ?? null,
      roll_number: `DEMO2026${String(sequence).padStart(3, "0")}`,
      enrollment_number: `ENR-${String(sequence).padStart(3, "0")}`,
      full_name: `Demo Student ${sequence}`,
      status: "regular",
    });
    setMessage("Exam candidate created.");
    await load();
  }

  async function assignDefaultSeat() {
    if (!defaultTimetable || !defaultRoom || !unseatedCandidate) return;
    setMessage(null);
    const sequence = state?.seats.length ? state.seats.length + 1 : 1;
    await createSeatAssignment({ timetable_entry: defaultTimetable.id, room: defaultRoom.id, candidate: unseatedCandidate.id, seat_label: `A-${sequence}`, row_number: 1, column_number: sequence, sequence });
    setMessage(`Seat assigned to ${unseatedCandidate.roll_number}.`);
    await load();
  }

  async function assignDefaultInvigilator() {
    if (!defaultTimetable || !defaultRoom) return;
    setMessage(null);
    await createInvigilationAssignment({ timetable_entry: defaultTimetable.id, room: defaultRoom.id, staff_name: `Demo Invigilator ${(state?.invigilation.length ?? 0) + 1}`, designation: "Assistant Professor", role: "invigilator" });
    setMessage("Invigilator assigned.");
    await load();
  }

  if (loading) return <PageShell><p className="text-sm text-slate-600">Loading exam management...</p></PageShell>;
  if (error || !state) return <PageShell><ErrorBox message={error ?? "Exam management data unavailable."} onRetry={load} /></PageShell>;

  return (
    <PageShell>
      <div className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Optional module · local operational foundation</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-950">Exam management</h1>
          <p className="mt-2 text-sm text-slate-600">Local exam sessions, centres, rooms, timetable, candidates, seating, and invigilation assignments.</p>
        </div>
        <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/modules">Module configuration</Link>
      </div>

      {message ? <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <Metric label="Readiness" value={`${state.summary.readiness_percentage}%`} helper={state.summary.modules.exam_management_enabled ? "Exam module enabled" : "Module disabled"} />
        <Metric label="Timetable" value={String(state.summary.counts.timetable_entries ?? 0)} helper="Scheduled paper slots" />
        <Metric label="Candidates" value={String(state.summary.counts.candidates ?? 0)} helper={`${state.summary.counts.seat_assignments ?? 0} seats assigned`} />
        <Metric label="Rooms" value={String(state.summary.counts.rooms ?? 0)} helper={`${state.summary.counts.room_capacity ?? 0} total capacity`} />
      </section>

      {state.summary.missing_steps.length ? <section className="mt-6 rounded-3xl border border-amber-200 bg-amber-50 p-6"><h2 className="font-semibold text-amber-950">Readiness gaps</h2><ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-amber-900">{state.summary.missing_steps.map((item) => <li key={item}>{item}</li>)}</ul></section> : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={submitSession}>
          <h2 className="text-lg font-semibold text-slate-950">Create exam session</h2>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <Input label="Name" value={sessionForm.name} onChange={(value) => setSessionForm((old) => ({ ...old, name: value }))} />
            <Input label="Academic year" value={sessionForm.academic_year} onChange={(value) => setSessionForm((old) => ({ ...old, academic_year: value }))} />
            <Input label="Start date" type="date" value={sessionForm.start_date} onChange={(value) => setSessionForm((old) => ({ ...old, start_date: value }))} />
            <Input label="End date" type="date" value={sessionForm.end_date} onChange={(value) => setSessionForm((old) => ({ ...old, end_date: value }))} />
          </div>
          <button className="mt-4 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Create session</button>
        </form>

        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={submitCentre}>
          <h2 className="text-lg font-semibold text-slate-950">Create exam centre</h2>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <Input label="Code" value={centreForm.code} onChange={(value) => setCentreForm((old) => ({ ...old, code: value }))} />
            <Input label="Name" value={centreForm.name} onChange={(value) => setCentreForm((old) => ({ ...old, name: value }))} />
            <div className="md:col-span-2"><Input label="Address" value={centreForm.address} onChange={(value) => setCentreForm((old) => ({ ...old, address: value }))} /></div>
          </div>
          <button className="mt-4 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Create centre</button>
        </form>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-5">
        <ActionCard title="Room" helper={defaultCentre ? `Under ${defaultCentre.name}` : "Create a centre first."} button="Add room" disabled={!defaultCentre} onClick={addDefaultRoom} />
        <ActionCard title="Timetable" helper={defaultSession ? `For ${defaultSession.name}` : "Create a session first."} button="Add paper slot" disabled={!defaultSession} onClick={addDefaultTimetable} />
        <ActionCard title="Candidate" helper={defaultSession ? `For ${defaultSession.name}` : "Create a session first."} button="Add candidate" disabled={!defaultSession} onClick={addDefaultCandidate} />
        <ActionCard title="Seating" helper={unseatedCandidate ? `Next: ${unseatedCandidate.roll_number}` : "All visible candidates seated."} button="Assign seat" disabled={!defaultTimetable || !defaultRoom || !unseatedCandidate} onClick={assignDefaultSeat} />
        <ActionCard title="Invigilation" helper={defaultRoom ? `Room ${defaultRoom.room_number}` : "Create room and timetable first."} button="Assign invigilator" disabled={!defaultTimetable || !defaultRoom} onClick={assignDefaultInvigilator} />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <ListCard title="Exam sessions" rows={state.sessions.map((item) => ({ key: item.id, title: item.name, meta: `${item.academic_year} · ${item.timetable_count ?? 0} papers · ${item.candidate_count ?? 0} candidates`, status: item.status }))} />
        <ListCard title="Centres and rooms" rows={state.centres.map((item) => ({ key: item.id, title: item.name, meta: `${item.code} · ${item.room_count ?? 0} rooms`, status: item.is_active ? "active" : "inactive" })).concat(state.rooms.map((item) => ({ key: item.id, title: `Room ${item.room_number}`, meta: `${item.centre_name} · capacity ${item.capacity}`, status: item.is_active ? "active" : "inactive" })))} />
        <ListCard title="Timetable" rows={state.timetable.map((item) => ({ key: item.id, title: `${item.paper_code} · ${item.paper_title}`, meta: `${item.exam_date} · ${item.start_time.slice(0, 5)}-${item.end_time.slice(0, 5)} · ${item.seat_count ?? 0} seats`, status: item.paper_type }))} />
        <ListCard title="Invigilation" rows={state.invigilation.map((item) => ({ key: item.id, title: item.staff_name, meta: `${item.paper_code} · Room ${item.room_number} · ${item.designation || "Staff"}`, status: item.role }))} />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-950">Candidates and seating</h2>
        <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Roll number</th><th className="px-4 py-3">Student</th><th className="px-4 py-3">Program</th><th className="px-4 py-3">Seat</th><th className="px-4 py-3">Status</th></tr></thead>
            <tbody className="divide-y divide-slate-200">
              {state.candidates.map((candidate) => {
                const seat = state.seats.find((item) => item.candidate === candidate.id);
                return <tr key={candidate.id}><td className="px-4 py-3 font-medium text-slate-900">{candidate.roll_number}</td><td className="px-4 py-3 text-slate-700">{candidate.full_name}</td><td className="px-4 py-3 text-slate-600">{candidate.program_name || "—"}</td><td className="px-4 py-3 text-slate-600">{seat ? `${seat.room_number} / ${seat.seat_label}` : "Not assigned"}</td><td className="px-4 py-3"><StatusBadge value={candidate.status} /></td></tr>;
              })}
              {!state.candidates.length ? <tr><td className="px-4 py-6 text-slate-500" colSpan={5}>No exam candidates found.</td></tr> : null}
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
function ActionCard({ title, helper, button, onClick, disabled }: { title: string; helper: string; button: string; onClick?: () => void; disabled?: boolean }) { return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="font-semibold text-slate-950">{title}</h2><p className="mt-2 min-h-10 text-sm text-slate-600">{helper}</p><button className="mt-4 rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50" disabled={disabled} onClick={onClick}>{button}</button></div>; }
function ListCard({ title, rows }: { title: string; rows: Array<{ key: string; title: string; meta: string; status: string }> }) { return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="text-lg font-semibold text-slate-950">{title}</h2><div className="mt-4 space-y-3">{rows.length ? rows.map((row) => <div className="rounded-2xl border border-slate-200 p-4" key={row.key}><div className="flex items-start justify-between gap-3"><div><p className="font-medium text-slate-900">{row.title}</p><p className="mt-1 text-sm text-slate-500">{row.meta}</p></div><StatusBadge value={row.status} /></div></div>) : <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No records yet.</p>}</div></div>; }
function ErrorBox({ message, onRetry }: { message: string; onRetry: () => void }) { return <div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-red-800"><h1 className="text-lg font-semibold">Exam management unavailable</h1><p className="mt-2 text-sm">{message}</p><button className="mt-4 rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={onRetry}>Retry</button></div>; }
