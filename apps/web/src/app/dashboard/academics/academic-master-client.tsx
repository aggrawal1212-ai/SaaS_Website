"use client";

import Link from "next/link";
import { type FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import { hasPermission } from "../../../lib/permissions";
import { StatusBadge } from "../../../components/StatusBadge";
import {
  createAcademicCalendar,
  createCommittee,
  createCommitteeMember,
  createDepartment,
  createFeeStructure,
  createPeopleProfile,
  createProgram,
  deleteAcademicCalendar,
  deleteCommittee,
  deleteCommitteeMember,
  deleteDepartment,
  deleteFeeStructure,
  deletePeopleProfile,
  deleteProgram,
  fetchAcademicCalendars,
  fetchCommitteeMembers,
  fetchCommittees,
  fetchDepartments,
  fetchFeeStructures,
  fetchPeopleProfiles,
  fetchPrograms,
  updateAcademicCalendar,
  updateCommittee,
  updateCommitteeMember,
  updateDepartment,
  updateFeeStructure,
  updatePeopleProfile,
  updateProgram,
  type AcademicCalendarItem,
  type AcademicCalendarPayload,
  type CommitteeItem,
  type CommitteeMemberItem,
  type CommitteeMemberPayload,
  type CommitteePayload,
  type CommitteeType,
  type DepartmentItem,
  type DepartmentPayload,
  type FeeComponent,
  type FeeStructureItem,
  type FeeStructurePayload,
  type PeopleProfileItem,
  type PeopleProfilePayload,
  type ProfileType,
  type ProgramItem,
  type ProgramLevel,
  type ProgramMode,
  type ProgramPayload,
  type RecordStatus,
} from "../../../lib/academic-master-admin";

type ActiveTab = "departments" | "programs" | "people" | "committees" | "members" | "calendars" | "fees";
type Message = { type: "success" | "error"; text: string } | null;

type DepartmentForm = Required<DepartmentPayload>;
type ProgramForm = Required<Omit<ProgramPayload, "department">> & { department: string };
type PeopleForm = Required<Omit<PeopleProfilePayload, "user" | "department" | "photo_file">> & { user: string; department: string; photo_file: string };
type CommitteeForm = Required<CommitteePayload>;
type CommitteeMemberForm = Required<CommitteeMemberPayload>;
type CalendarForm = Required<Omit<AcademicCalendarPayload, "file_asset">> & { file_asset: string };
type FeeForm = Required<Omit<FeeStructurePayload, "components" | "total_amount_inr">> & { total_amount_inr: string; components_json: string };

const INPUT_CLASS = "w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-blue-500 disabled:cursor-not-allowed disabled:bg-slate-100";
const TEXTAREA_CLASS = `${INPUT_CLASS} min-h-24`;
const EMPTY_DEPARTMENT: DepartmentForm = { name: "", slug: "", code: "", description: "", status: "active" };
const EMPTY_PROGRAM: ProgramForm = { department: "", name: "", code: "", level: "ug", duration_text: "", mode: "regular", status: "active" };
const EMPTY_PERSON: PeopleForm = { user: "", department: "", full_name: "", photo_file: "", email: "", phone: "", designation: "", bio: "", profile_type: "faculty", status: "active" };
const EMPTY_COMMITTEE: CommitteeForm = { code: "", name: "", description: "", committee_type: "other", status: "active" };
const EMPTY_MEMBER: CommitteeMemberForm = { committee: "", person: "", role_in_committee: "", sequence: 0 };
const EMPTY_CALENDAR: CalendarForm = { academic_year: "", title: "", notes: "", file_asset: "" };
const EMPTY_FEE: FeeForm = { program: "", academic_year: "", components_json: "[]", total_amount_inr: "0.00", notes: "" };

const STATUS_OPTIONS: Array<{ value: RecordStatus; label: string }> = [
  { value: "active", label: "Active" },
  { value: "inactive", label: "Inactive" },
  { value: "archived", label: "Archived" },
];

const PROGRAM_LEVELS: Array<{ value: ProgramLevel; label: string }> = [
  { value: "ug", label: "UG" },
  { value: "pg", label: "PG" },
  { value: "diploma", label: "Diploma" },
  { value: "certificate", label: "Certificate" },
  { value: "phd", label: "PhD" },
  { value: "other", label: "Other" },
];

const PROGRAM_MODES: Array<{ value: ProgramMode; label: string }> = [
  { value: "regular", label: "Regular" },
  { value: "distance", label: "Distance" },
  { value: "online", label: "Online" },
  { value: "hybrid", label: "Hybrid" },
];

const PROFILE_TYPES: Array<{ value: ProfileType; label: string }> = [
  { value: "administration", label: "Administration" },
  { value: "faculty", label: "Faculty" },
  { value: "staff", label: "Staff" },
  { value: "committee_member", label: "Committee member" },
  { value: "officer", label: "Officer" },
  { value: "other", label: "Other" },
];

const COMMITTEE_TYPES: Array<{ value: CommitteeType; label: string }> = [
  { value: "governance", label: "Governance" },
  { value: "statutory", label: "Statutory" },
  { value: "grievance", label: "Grievance" },
  { value: "anti_ragging", label: "Anti-ragging" },
  { value: "icc", label: "ICC" },
  { value: "iqac", label: "IQAC" },
  { value: "finance", label: "Finance" },
  { value: "academic", label: "Academic" },
  { value: "other", label: "Other" },
];

export function AcademicMasterClient() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("departments");
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [programs, setPrograms] = useState<ProgramItem[]>([]);
  const [people, setPeople] = useState<PeopleProfileItem[]>([]);
  const [committees, setCommittees] = useState<CommitteeItem[]>([]);
  const [members, setMembers] = useState<CommitteeMemberItem[]>([]);
  const [calendars, setCalendars] = useState<AcademicCalendarItem[]>([]);
  const [fees, setFees] = useState<FeeStructureItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [search, setSearch] = useState("");

  const [departmentForm, setDepartmentForm] = useState<DepartmentForm>(EMPTY_DEPARTMENT);
  const [editingDepartmentId, setEditingDepartmentId] = useState<string | null>(null);
  const [programForm, setProgramForm] = useState<ProgramForm>(EMPTY_PROGRAM);
  const [editingProgramId, setEditingProgramId] = useState<string | null>(null);
  const [personForm, setPersonForm] = useState<PeopleForm>(EMPTY_PERSON);
  const [editingPersonId, setEditingPersonId] = useState<string | null>(null);
  const [committeeForm, setCommitteeForm] = useState<CommitteeForm>(EMPTY_COMMITTEE);
  const [editingCommitteeId, setEditingCommitteeId] = useState<string | null>(null);
  const [memberForm, setMemberForm] = useState<CommitteeMemberForm>(EMPTY_MEMBER);
  const [editingMemberId, setEditingMemberId] = useState<string | null>(null);
  const [calendarForm, setCalendarForm] = useState<CalendarForm>(EMPTY_CALENDAR);
  const [editingCalendarId, setEditingCalendarId] = useState<string | null>(null);
  const [feeForm, setFeeForm] = useState<FeeForm>(EMPTY_FEE);
  const [editingFeeId, setEditingFeeId] = useState<string | null>(null);

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  const canManageDepartments = hasPermission(currentUser, "academics.manage_departments");
  const canManagePrograms = hasPermission(currentUser, "academics.manage_programs");
  const canManageCalendar = hasPermission(currentUser, "academics.manage_calendar");
  const canManagePeople = hasPermission(currentUser, "people.manage_profiles");
  const canManageCommittees = hasPermission(currentUser, "committees.manage");
  const canManageAny = canManageDepartments || canManagePrograms || canManageCalendar || canManagePeople || canManageCommittees;

  const filteredDepartments = useSearch(departments, search, (item) => [item.name, item.code, item.slug, item.status]);
  const filteredPrograms = useSearch(programs, search, (item) => [item.name, item.code, item.department_name, item.level, item.mode, item.status]);
  const filteredPeople = useSearch(people, search, (item) => [item.full_name, item.designation, item.department_name, item.profile_type, item.email, item.phone]);
  const filteredCommittees = useSearch(committees, search, (item) => [item.name, item.code, item.committee_type, item.status]);
  const filteredMembers = useSearch(members, search, (item) => [item.committee_name, item.person_name, item.person_designation, item.role_in_committee]);
  const filteredCalendars = useSearch(calendars, search, (item) => [item.academic_year, item.title, item.notes]);
  const filteredFees = useSearch(fees, search, (item) => [item.program_name, item.program_code, item.academic_year, item.notes]);

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setMessage(null);
      try {
        const user = await fetchCurrentUser();
        const [departmentRows, programRows, peopleRows, committeeRows, memberRows, calendarRows, feeRows] = await Promise.all([
          fetchDepartments(),
          fetchPrograms(),
          fetchPeopleProfiles(),
          fetchCommittees(),
          fetchCommitteeMembers(),
          fetchAcademicCalendars(),
          fetchFeeStructures(),
        ]);
        if (!mounted) return;
        setCurrentUser(user);
        setDepartments(departmentRows);
        setPrograms(programRows);
        setPeople(peopleRows);
        setCommittees(committeeRows);
        setMembers(memberRows);
        setCalendars(calendarRows);
        setFees(feeRows);
      } catch (error) {
        if (!mounted) return;
        if (error instanceof ApiError && error.status === 401) {
          window.location.href = "/auth/login";
          return;
        }
        setMessage({ type: "error", text: errorMessage(error) });
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, []);

  function setSuccess(text: string) {
    setMessage({ type: "success", text });
  }

  async function reloadAcademics() {
    const [departmentRows, programRows, peopleRows, committeeRows, memberRows, calendarRows, feeRows] = await Promise.all([
      fetchDepartments(), fetchPrograms(), fetchPeopleProfiles(), fetchCommittees(), fetchCommitteeMembers(), fetchAcademicCalendars(), fetchFeeStructures(),
    ]);
    setDepartments(departmentRows);
    setPrograms(programRows);
    setPeople(peopleRows);
    setCommittees(committeeRows);
    setMembers(memberRows);
    setCalendars(calendarRows);
    setFees(feeRows);
  }

  async function handleDepartmentSubmit(event: FormEvent) {
    event.preventDefault();
    await save(() => editingDepartmentId ? updateDepartment(editingDepartmentId, departmentForm) : createDepartment(departmentForm), async () => {
      resetDepartment();
      await reloadAcademics();
      setSuccess("Department saved.");
    });
  }

  async function handleProgramSubmit(event: FormEvent) {
    event.preventDefault();
    const payload: ProgramPayload = { ...programForm, department: programForm.department || null };
    await save(() => editingProgramId ? updateProgram(editingProgramId, payload) : createProgram(payload), async () => {
      resetProgram();
      await reloadAcademics();
      setSuccess("Program saved.");
    });
  }

  async function handlePersonSubmit(event: FormEvent) {
    event.preventDefault();
    const payload: PeopleProfilePayload = {
      ...personForm,
      user: personForm.user || null,
      department: personForm.department || null,
      photo_file: personForm.photo_file || null,
    };
    await save(() => editingPersonId ? updatePeopleProfile(editingPersonId, payload) : createPeopleProfile(payload), async () => {
      resetPerson();
      await reloadAcademics();
      setSuccess("People profile saved.");
    });
  }

  async function handleCommitteeSubmit(event: FormEvent) {
    event.preventDefault();
    await save(() => editingCommitteeId ? updateCommittee(editingCommitteeId, committeeForm) : createCommittee(committeeForm), async () => {
      resetCommittee();
      await reloadAcademics();
      setSuccess("Committee saved.");
    });
  }

  async function handleMemberSubmit(event: FormEvent) {
    event.preventDefault();
    const payload: CommitteeMemberPayload = { ...memberForm, sequence: Number(memberForm.sequence || 0) };
    await save(() => editingMemberId ? updateCommitteeMember(editingMemberId, payload) : createCommitteeMember(payload), async () => {
      resetMember();
      await reloadAcademics();
      setSuccess("Committee member saved.");
    });
  }

  async function handleCalendarSubmit(event: FormEvent) {
    event.preventDefault();
    const payload: AcademicCalendarPayload = { ...calendarForm, file_asset: calendarForm.file_asset || null };
    await save(() => editingCalendarId ? updateAcademicCalendar(editingCalendarId, payload) : createAcademicCalendar(payload), async () => {
      resetCalendar();
      await reloadAcademics();
      setSuccess("Academic calendar saved.");
    });
  }

  async function handleFeeSubmit(event: FormEvent) {
    event.preventDefault();
    let components: FeeComponent[];
    try {
      components = parseFeeComponents(feeForm.components_json);
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
      return;
    }
    const payload: FeeStructurePayload = {
      program: feeForm.program,
      academic_year: feeForm.academic_year,
      total_amount_inr: feeForm.total_amount_inr,
      notes: feeForm.notes,
      components,
    };
    await save(() => editingFeeId ? updateFeeStructure(editingFeeId, payload) : createFeeStructure(payload), async () => {
      resetFee();
      await reloadAcademics();
      setSuccess("Fee structure saved.");
    });
  }

  async function save(action: () => Promise<unknown>, after: () => Promise<void>) {
    setSaving(true);
    setMessage(null);
    try {
      await action();
      await after();
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function removeRecord(label: string, action: () => Promise<void>) {
    const confirmed = window.confirm(`Delete ${label}? This cannot be undone.`);
    if (!confirmed) return;
    await save(action, async () => {
      await reloadAcademics();
      setSuccess(`${label} deleted.`);
    });
  }

  function resetDepartment() { setEditingDepartmentId(null); setDepartmentForm(EMPTY_DEPARTMENT); }
  function resetProgram() { setEditingProgramId(null); setProgramForm(EMPTY_PROGRAM); }
  function resetPerson() { setEditingPersonId(null); setPersonForm(EMPTY_PERSON); }
  function resetCommittee() { setEditingCommitteeId(null); setCommitteeForm(EMPTY_COMMITTEE); }
  function resetMember() { setEditingMemberId(null); setMemberForm(EMPTY_MEMBER); }
  function resetCalendar() { setEditingCalendarId(null); setCalendarForm(EMPTY_CALENDAR); }
  function resetFee() { setEditingFeeId(null); setFeeForm(EMPTY_FEE); }

  if (loading) {
    return <Shell><Panel><p className="text-sm font-medium text-slate-600">Loading academic master data...</p></Panel></Shell>;
  }

  return (
    <Shell>
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Academic master data</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{tenant?.name ?? "Tenant"}</h1>
            <p className="mt-2 text-sm text-slate-600">Manage the structured records that feed UGC disclosures and future ERP modules.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard">
              Dashboard
            </Link>
            {tenant ? <Link className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" href={`/${tenant.slug}`}>Public site</Link> : null}
          </div>
        </div>
      </header>

      {message ? (
        <div className={`mt-6 rounded-2xl border p-4 text-sm ${message.type === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-800"}`}>
          {message.text}
        </div>
      ) : null}

      {!canManageAny ? (
        <div className="mt-6 rounded-3xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
          Your account can view this page only if it has academic, people, or committee management permissions.
        </div>
      ) : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <MetricCard label="Departments" value={departments.length} />
        <MetricCard label="Programs" value={programs.length} />
        <MetricCard label="People profiles" value={people.length} />
        <MetricCard label="Committees" value={committees.length} />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-2">
            <TabButton active={activeTab === "departments"} onClick={() => setActiveTab("departments")}>Departments</TabButton>
            <TabButton active={activeTab === "programs"} onClick={() => setActiveTab("programs")}>Programs</TabButton>
            <TabButton active={activeTab === "people"} onClick={() => setActiveTab("people")}>People</TabButton>
            <TabButton active={activeTab === "committees"} onClick={() => setActiveTab("committees")}>Committees</TabButton>
            <TabButton active={activeTab === "members"} onClick={() => setActiveTab("members")}>Committee members</TabButton>
            <TabButton active={activeTab === "calendars"} onClick={() => setActiveTab("calendars")}>Academic calendar</TabButton>
            <TabButton active={activeTab === "fees"} onClick={() => setActiveTab("fees")}>Fee structures</TabButton>
          </div>
          <input className={`${INPUT_CLASS} lg:max-w-sm`} placeholder="Search current section..." value={search} onChange={(event) => setSearch(event.target.value)} />
        </div>
      </section>

      {activeTab === "departments" ? (
        <TwoColumnLayout
          form={<DepartmentFormView form={departmentForm} setForm={setDepartmentForm} onSubmit={handleDepartmentSubmit} onReset={resetDepartment} saving={saving} canManage={canManageDepartments} editing={Boolean(editingDepartmentId)} />}
          list={<DepartmentList rows={filteredDepartments} canManage={canManageDepartments} onEdit={(row) => { setEditingDepartmentId(row.id); setDepartmentForm({ name: row.name, slug: row.slug, code: row.code, description: row.description, status: row.status as RecordStatus }); }} onDelete={(row) => removeRecord(row.name, () => deleteDepartment(row.id))} />}
        />
      ) : null}

      {activeTab === "programs" ? (
        <TwoColumnLayout
          form={<ProgramFormView form={programForm} setForm={setProgramForm} departments={departments} onSubmit={handleProgramSubmit} onReset={resetProgram} saving={saving} canManage={canManagePrograms} editing={Boolean(editingProgramId)} />}
          list={<ProgramList rows={filteredPrograms} canManage={canManagePrograms} onEdit={(row) => { setEditingProgramId(row.id); setProgramForm({ department: row.department ?? "", name: row.name, code: row.code, level: row.level as ProgramLevel, duration_text: row.duration_text, mode: row.mode as ProgramMode, status: row.status as RecordStatus }); }} onDelete={(row) => removeRecord(row.name, () => deleteProgram(row.id))} />}
        />
      ) : null}

      {activeTab === "people" ? (
        <TwoColumnLayout
          form={<PeopleFormView form={personForm} setForm={setPersonForm} departments={departments} onSubmit={handlePersonSubmit} onReset={resetPerson} saving={saving} canManage={canManagePeople} editing={Boolean(editingPersonId)} />}
          list={<PeopleList rows={filteredPeople} canManage={canManagePeople} onEdit={(row) => { setEditingPersonId(row.id); setPersonForm({ user: row.user ?? "", department: row.department ?? "", full_name: row.full_name, photo_file: row.photo_file ?? "", email: row.email, phone: row.phone, designation: row.designation, bio: row.bio, profile_type: row.profile_type as ProfileType, status: row.status as RecordStatus }); }} onDelete={(row) => removeRecord(row.full_name, () => deletePeopleProfile(row.id))} />}
        />
      ) : null}

      {activeTab === "committees" ? (
        <TwoColumnLayout
          form={<CommitteeFormView form={committeeForm} setForm={setCommitteeForm} onSubmit={handleCommitteeSubmit} onReset={resetCommittee} saving={saving} canManage={canManageCommittees} editing={Boolean(editingCommitteeId)} />}
          list={<CommitteeList rows={filteredCommittees} canManage={canManageCommittees} onEdit={(row) => { setEditingCommitteeId(row.id); setCommitteeForm({ code: row.code, name: row.name, description: row.description, committee_type: row.committee_type as CommitteeType, status: row.status as RecordStatus }); }} onDelete={(row) => removeRecord(row.name, () => deleteCommittee(row.id))} />}
        />
      ) : null}

      {activeTab === "members" ? (
        <TwoColumnLayout
          form={<CommitteeMemberFormView form={memberForm} setForm={setMemberForm} committees={committees} people={people} onSubmit={handleMemberSubmit} onReset={resetMember} saving={saving} canManage={canManageCommittees} editing={Boolean(editingMemberId)} />}
          list={<CommitteeMemberList rows={filteredMembers} canManage={canManageCommittees} onEdit={(row) => { setEditingMemberId(row.id); setMemberForm({ committee: row.committee, person: row.person, role_in_committee: row.role_in_committee, sequence: row.sequence }); }} onDelete={(row) => removeRecord(`${row.person_name} in ${row.committee_name}`, () => deleteCommitteeMember(row.id))} />}
        />
      ) : null}

      {activeTab === "calendars" ? (
        <TwoColumnLayout
          form={<CalendarFormView form={calendarForm} setForm={setCalendarForm} onSubmit={handleCalendarSubmit} onReset={resetCalendar} saving={saving} canManage={canManageCalendar} editing={Boolean(editingCalendarId)} />}
          list={<CalendarList rows={filteredCalendars} canManage={canManageCalendar} onEdit={(row) => { setEditingCalendarId(row.id); setCalendarForm({ academic_year: row.academic_year, title: row.title, notes: row.notes, file_asset: row.file_asset ?? "" }); }} onDelete={(row) => removeRecord(row.academic_year, () => deleteAcademicCalendar(row.id))} />}
        />
      ) : null}

      {activeTab === "fees" ? (
        <TwoColumnLayout
          form={<FeeFormView form={feeForm} setForm={setFeeForm} programs={programs} onSubmit={handleFeeSubmit} onReset={resetFee} saving={saving} canManage={canManagePrograms} editing={Boolean(editingFeeId)} />}
          list={<FeeList rows={filteredFees} canManage={canManagePrograms} onEdit={(row) => { setEditingFeeId(row.id); setFeeForm({ program: row.program, academic_year: row.academic_year, components_json: JSON.stringify(row.components ?? [], null, 2), total_amount_inr: row.total_amount_inr, notes: row.notes }); }} onDelete={(row) => removeRecord(`${row.program_name} ${row.academic_year}`, () => deleteFeeStructure(row.id))} />}
        />
      ) : null}
    </Shell>
  );
}

function DepartmentFormView({ form, setForm, onSubmit, onReset, saving, canManage, editing }: { form: DepartmentForm; setForm: (form: DepartmentForm) => void; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit department" : "Create department"}><form className="space-y-4" onSubmit={onSubmit}>
    <Input label="Name" required disabled={!canManage || saving} value={form.name} onChange={(value) => setForm({ ...form, name: value, slug: editing ? form.slug : slugify(value) })} />
    <Input label="Slug" required disabled={!canManage || saving} value={form.slug} onChange={(value) => setForm({ ...form, slug: slugify(value) })} />
    <Input label="Code" disabled={!canManage || saving} value={form.code} onChange={(value) => setForm({ ...form, code: value.toUpperCase() })} />
    <TextArea label="Description" disabled={!canManage || saving} value={form.description} onChange={(value) => setForm({ ...form, description: value })} />
    <Select label="Status" disabled={!canManage || saving} value={form.status} options={STATUS_OPTIONS} onChange={(value) => setForm({ ...form, status: value as RecordStatus })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function ProgramFormView({ form, setForm, departments, onSubmit, onReset, saving, canManage, editing }: { form: ProgramForm; setForm: (form: ProgramForm) => void; departments: DepartmentItem[]; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit program" : "Create program"}><form className="space-y-4" onSubmit={onSubmit}>
    <Input label="Program name" required disabled={!canManage || saving} value={form.name} onChange={(value) => setForm({ ...form, name: value })} />
    <Input label="Code" required disabled={!canManage || saving} value={form.code} onChange={(value) => setForm({ ...form, code: value.toUpperCase() })} />
    <Select label="Department" disabled={!canManage || saving} value={form.department} options={[{ value: "", label: "No department" }, ...departments.map((item) => ({ value: item.id, label: `${item.name}${item.code ? ` (${item.code})` : ""}` }))]} onChange={(value) => setForm({ ...form, department: value })} />
    <div className="grid gap-4 md:grid-cols-2"><Select label="Level" disabled={!canManage || saving} value={form.level} options={PROGRAM_LEVELS} onChange={(value) => setForm({ ...form, level: value as ProgramLevel })} /><Select label="Mode" disabled={!canManage || saving} value={form.mode} options={PROGRAM_MODES} onChange={(value) => setForm({ ...form, mode: value as ProgramMode })} /></div>
    <Input label="Duration" placeholder="3 Years / 2 Years" disabled={!canManage || saving} value={form.duration_text} onChange={(value) => setForm({ ...form, duration_text: value })} />
    <Select label="Status" disabled={!canManage || saving} value={form.status} options={STATUS_OPTIONS} onChange={(value) => setForm({ ...form, status: value as RecordStatus })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function PeopleFormView({ form, setForm, departments, onSubmit, onReset, saving, canManage, editing }: { form: PeopleForm; setForm: (form: PeopleForm) => void; departments: DepartmentItem[]; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit people profile" : "Create people profile"}><form className="space-y-4" onSubmit={onSubmit}>
    <Input label="Full name" required disabled={!canManage || saving} value={form.full_name} onChange={(value) => setForm({ ...form, full_name: value })} />
    <Input label="Designation" disabled={!canManage || saving} value={form.designation} onChange={(value) => setForm({ ...form, designation: value })} />
    <div className="grid gap-4 md:grid-cols-2"><Input label="Email" type="email" disabled={!canManage || saving} value={form.email} onChange={(value) => setForm({ ...form, email: value })} /><Input label="Phone" disabled={!canManage || saving} value={form.phone} onChange={(value) => setForm({ ...form, phone: value })} /></div>
    <Select label="Department" disabled={!canManage || saving} value={form.department} options={[{ value: "", label: "No department" }, ...departments.map((item) => ({ value: item.id, label: item.name }))]} onChange={(value) => setForm({ ...form, department: value })} />
    <div className="grid gap-4 md:grid-cols-2"><Select label="Profile type" disabled={!canManage || saving} value={form.profile_type} options={PROFILE_TYPES} onChange={(value) => setForm({ ...form, profile_type: value as ProfileType })} /><Select label="Status" disabled={!canManage || saving} value={form.status} options={STATUS_OPTIONS} onChange={(value) => setForm({ ...form, status: value as RecordStatus })} /></div>
    <TextArea label="Bio" disabled={!canManage || saving} value={form.bio} onChange={(value) => setForm({ ...form, bio: value })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function CommitteeFormView({ form, setForm, onSubmit, onReset, saving, canManage, editing }: { form: CommitteeForm; setForm: (form: CommitteeForm) => void; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit committee" : "Create committee"}><form className="space-y-4" onSubmit={onSubmit}>
    <Input label="Name" required disabled={!canManage || saving} value={form.name} onChange={(value) => setForm({ ...form, name: value })} />
    <Input label="Code" required disabled={!canManage || saving} value={form.code} onChange={(value) => setForm({ ...form, code: value.toUpperCase().replace(/\s+/g, "_") })} />
    <Select label="Committee type" disabled={!canManage || saving} value={form.committee_type} options={COMMITTEE_TYPES} onChange={(value) => setForm({ ...form, committee_type: value as CommitteeType })} />
    <TextArea label="Description" disabled={!canManage || saving} value={form.description} onChange={(value) => setForm({ ...form, description: value })} />
    <Select label="Status" disabled={!canManage || saving} value={form.status} options={STATUS_OPTIONS} onChange={(value) => setForm({ ...form, status: value as RecordStatus })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function CommitteeMemberFormView({ form, setForm, committees, people, onSubmit, onReset, saving, canManage, editing }: { form: CommitteeMemberForm; setForm: (form: CommitteeMemberForm) => void; committees: CommitteeItem[]; people: PeopleProfileItem[]; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit committee member" : "Add committee member"}><form className="space-y-4" onSubmit={onSubmit}>
    <Select label="Committee" required disabled={!canManage || saving} value={form.committee} options={[{ value: "", label: "Select committee" }, ...committees.map((item) => ({ value: item.id, label: item.name }))]} onChange={(value) => setForm({ ...form, committee: value })} />
    <Select label="Person" required disabled={!canManage || saving} value={form.person} options={[{ value: "", label: "Select person" }, ...people.map((item) => ({ value: item.id, label: `${item.full_name}${item.designation ? ` — ${item.designation}` : ""}` }))]} onChange={(value) => setForm({ ...form, person: value })} />
    <Input label="Role in committee" disabled={!canManage || saving} value={form.role_in_committee} onChange={(value) => setForm({ ...form, role_in_committee: value })} />
    <Input label="Sequence" type="number" disabled={!canManage || saving} value={String(form.sequence)} onChange={(value) => setForm({ ...form, sequence: Number(value || 0) })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function CalendarFormView({ form, setForm, onSubmit, onReset, saving, canManage, editing }: { form: CalendarForm; setForm: (form: CalendarForm) => void; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit academic calendar" : "Create academic calendar"}><form className="space-y-4" onSubmit={onSubmit}>
    <Input label="Academic year" placeholder="2026-27" required disabled={!canManage || saving} value={form.academic_year} onChange={(value) => setForm({ ...form, academic_year: value })} />
    <Input label="Title" disabled={!canManage || saving} value={form.title} onChange={(value) => setForm({ ...form, title: value })} />
    <TextArea label="Notes" disabled={!canManage || saving} value={form.notes} onChange={(value) => setForm({ ...form, notes: value })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function FeeFormView({ form, setForm, programs, onSubmit, onReset, saving, canManage, editing }: { form: FeeForm; setForm: (form: FeeForm) => void; programs: ProgramItem[]; onSubmit: (event: FormEvent) => void; onReset: () => void; saving: boolean; canManage: boolean; editing: boolean }) {
  return <Panel title={editing ? "Edit fee structure" : "Create fee structure"}><form className="space-y-4" onSubmit={onSubmit}>
    <Select label="Program" required disabled={!canManage || saving} value={form.program} options={[{ value: "", label: "Select program" }, ...programs.map((item) => ({ value: item.id, label: `${item.name} (${item.code})` }))]} onChange={(value) => setForm({ ...form, program: value })} />
    <Input label="Academic year" placeholder="2026-27" required disabled={!canManage || saving} value={form.academic_year} onChange={(value) => setForm({ ...form, academic_year: value })} />
    <Input label="Total amount INR" type="number" disabled={!canManage || saving} value={form.total_amount_inr} onChange={(value) => setForm({ ...form, total_amount_inr: value })} />
    <TextArea label="Components JSON" disabled={!canManage || saving} value={form.components_json} onChange={(value) => setForm({ ...form, components_json: value })} />
    <TextArea label="Notes" disabled={!canManage || saving} value={form.notes} onChange={(value) => setForm({ ...form, notes: value })} />
    <FormActions saving={saving} canManage={canManage} editing={editing} onReset={onReset} />
  </form></Panel>;
}

function DepartmentList({ rows, canManage, onEdit, onDelete }: { rows: DepartmentItem[]; canManage: boolean; onEdit: (row: DepartmentItem) => void; onDelete: (row: DepartmentItem) => void }) {
  return <RecordList title="Departments" empty="No departments found.">{rows.map((row) => <RecordCard key={row.id} title={row.name} meta={`${row.code || "No code"} · ${row.slug}`} status={row.status} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function ProgramList({ rows, canManage, onEdit, onDelete }: { rows: ProgramItem[]; canManage: boolean; onEdit: (row: ProgramItem) => void; onDelete: (row: ProgramItem) => void }) {
  return <RecordList title="Programs" empty="No programs found.">{rows.map((row) => <RecordCard key={row.id} title={row.name} meta={`${row.code} · ${row.department_name || "No department"} · ${row.level}/${row.mode}`} status={row.status} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function PeopleList({ rows, canManage, onEdit, onDelete }: { rows: PeopleProfileItem[]; canManage: boolean; onEdit: (row: PeopleProfileItem) => void; onDelete: (row: PeopleProfileItem) => void }) {
  return <RecordList title="People profiles" empty="No people profiles found.">{rows.map((row) => <RecordCard key={row.id} title={row.full_name} meta={`${row.designation || "No designation"} · ${row.department_name || "No department"} · ${row.profile_type}`} status={row.status} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function CommitteeList({ rows, canManage, onEdit, onDelete }: { rows: CommitteeItem[]; canManage: boolean; onEdit: (row: CommitteeItem) => void; onDelete: (row: CommitteeItem) => void }) {
  return <RecordList title="Committees" empty="No committees found.">{rows.map((row) => <RecordCard key={row.id} title={row.name} meta={`${row.code} · ${row.committee_type} · ${row.member_count ?? 0} members`} status={row.status} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function CommitteeMemberList({ rows, canManage, onEdit, onDelete }: { rows: CommitteeMemberItem[]; canManage: boolean; onEdit: (row: CommitteeMemberItem) => void; onDelete: (row: CommitteeMemberItem) => void }) {
  return <RecordList title="Committee members" empty="No committee members found.">{rows.map((row) => <RecordCard key={row.id} title={row.person_name} meta={`${row.committee_name} · ${row.role_in_committee || "Member"} · Sequence ${row.sequence}`} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function CalendarList({ rows, canManage, onEdit, onDelete }: { rows: AcademicCalendarItem[]; canManage: boolean; onEdit: (row: AcademicCalendarItem) => void; onDelete: (row: AcademicCalendarItem) => void }) {
  return <RecordList title="Academic calendars" empty="No academic calendars found.">{rows.map((row) => <RecordCard key={row.id} title={row.academic_year} meta={row.title || row.notes || "Calendar record"} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function FeeList({ rows, canManage, onEdit, onDelete }: { rows: FeeStructureItem[]; canManage: boolean; onEdit: (row: FeeStructureItem) => void; onDelete: (row: FeeStructureItem) => void }) {
  return <RecordList title="Fee structures" empty="No fee structures found.">{rows.map((row) => <RecordCard key={row.id} title={`${row.program_name} — ${row.academic_year}`} meta={`${row.program_code} · ₹${row.total_amount_inr}`} canManage={canManage} onEdit={() => onEdit(row)} onDelete={() => onDelete(row)} />)}</RecordList>;
}

function Shell({ children }: { children: ReactNode }) { return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>; }
function Panel({ title, children }: { title?: string; children: ReactNode }) { return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">{title ? <h2 className="mb-5 text-xl font-semibold text-slate-950">{title}</h2> : null}{children}</div>; }
function TwoColumnLayout({ form, list }: { form: ReactNode; list: ReactNode }) { return <section className="mt-6 grid gap-6 lg:grid-cols-[0.85fr_1.15fr]">{form}{list}</section>; }
function MetricCard({ label, value }: { label: string; value: number }) { return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold text-slate-950">{value}</p></div>; }
function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) { return <button className={`rounded-xl px-4 py-2 text-sm font-semibold ${active ? "bg-blue-700 text-white" : "border border-slate-300 text-slate-700 hover:border-blue-400 hover:text-blue-700"}`} onClick={onClick}>{children}</button>; }
function FormActions({ saving, canManage, editing, onReset }: { saving: boolean; canManage: boolean; editing: boolean; onReset: () => void }) { return <div className="flex flex-wrap gap-3"><button className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400" disabled={!canManage || saving} type="submit">{saving ? "Saving..." : editing ? "Update" : "Create"}</button><button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" disabled={saving} type="button" onClick={onReset}>Reset</button></div>; }
function Input({ label, value, onChange, type = "text", placeholder, required = false, disabled = false }: { label: string; value: string; onChange: (value: string) => void; type?: string; placeholder?: string; required?: boolean; disabled?: boolean }) { return <label className="block"><span className="mb-1 block text-sm font-medium text-slate-700">{label}</span><input className={INPUT_CLASS} disabled={disabled} placeholder={placeholder} required={required} type={type} value={value} onChange={(event) => onChange(event.target.value)} /></label>; }
function TextArea({ label, value, onChange, disabled = false }: { label: string; value: string; onChange: (value: string) => void; disabled?: boolean }) { return <label className="block"><span className="mb-1 block text-sm font-medium text-slate-700">{label}</span><textarea className={TEXTAREA_CLASS} disabled={disabled} value={value} onChange={(event) => onChange(event.target.value)} /></label>; }
function Select({ label, value, options, onChange, disabled = false, required = false }: { label: string; value: string; options: Array<{ value: string; label: string }>; onChange: (value: string) => void; disabled?: boolean; required?: boolean }) { return <label className="block"><span className="mb-1 block text-sm font-medium text-slate-700">{label}</span><select className={INPUT_CLASS} disabled={disabled} required={required} value={value} onChange={(event) => onChange(event.target.value)}>{options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>; }
function RecordList({ title, empty, children }: { title: string; empty: string; children: ReactNode }) { const items = Array.isArray(children) ? children.filter(Boolean) : children; return <Panel title={title}>{Array.isArray(items) && items.length === 0 ? <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">{empty}</p> : <div className="space-y-3">{children}</div>}</Panel>; }
function RecordCard({ title, meta, status, canManage, onEdit, onDelete }: { title: string; meta: string; status?: string | boolean; canManage: boolean; onEdit: () => void; onDelete: () => void }) { return <div className="rounded-2xl border border-slate-200 p-4"><div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between"><div><p className="font-medium text-slate-950">{title}</p><p className="mt-1 text-sm text-slate-500">{meta}</p>{status !== undefined ? <div className="mt-2"><StatusBadge value={status} /></div> : null}</div>{canManage ? <div className="flex gap-2"><button className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" onClick={onEdit}>Edit</button><button className="rounded-xl border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50" onClick={onDelete}>Delete</button></div> : null}</div></div>; }

function useSearch<T>(rows: T[], query: string, fields: (row: T) => Array<string | number | boolean | null | undefined>): T[] {
  return useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return rows;
    return rows.filter((row) => fields(row).some((value) => String(value ?? "").toLowerCase().includes(normalized)));
  }, [rows, query, fields]);
}

function slugify(value: string): string {
  return value.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 128);
}

function parseFeeComponents(value: string): FeeComponent[] {
  const parsed = JSON.parse(value || "[]");
  if (!Array.isArray(parsed)) throw new Error("Components JSON must be an array.");
  return parsed.map((row) => ({ head: String(row.head ?? ""), amount_inr: row.amount_inr ?? 0 })).filter((row) => row.head.trim());
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Request failed.";
}
