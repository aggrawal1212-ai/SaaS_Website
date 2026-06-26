import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export type RecordStatus = "active" | "inactive" | "archived";
export type ProgramLevel = "ug" | "pg" | "diploma" | "certificate" | "phd" | "other";
export type ProgramMode = "regular" | "distance" | "online" | "hybrid";
export type ProfileType = "administration" | "faculty" | "staff" | "committee_member" | "officer" | "other";
export type CommitteeType = "governance" | "statutory" | "grievance" | "anti_ragging" | "icc" | "iqac" | "finance" | "academic" | "other";

export interface DepartmentItem {
  id: string;
  name: string;
  slug: string;
  code: string;
  description: string;
  status: RecordStatus | string;
  created_at: string;
  updated_at: string;
}

export interface ProgramItem {
  id: string;
  department: string | null;
  department_name: string;
  name: string;
  code: string;
  level: ProgramLevel | string;
  duration_text: string;
  mode: ProgramMode | string;
  status: RecordStatus | string;
  created_at: string;
  updated_at: string;
}

export interface PeopleProfileItem {
  id: string;
  user: string | null;
  department: string | null;
  department_name: string;
  full_name: string;
  photo_file: string | null;
  photo_file_name: string;
  email: string;
  phone: string;
  designation: string;
  bio: string;
  profile_type: ProfileType | string;
  status: RecordStatus | string;
  created_at: string;
  updated_at: string;
}

export interface CommitteeItem {
  id: string;
  code: string;
  name: string;
  description: string;
  committee_type: CommitteeType | string;
  status: RecordStatus | string;
  member_count: number;
  members: CommitteeMemberItem[];
  created_at: string;
  updated_at: string;
}

export interface CommitteeMemberItem {
  id: string;
  committee: string;
  committee_name: string;
  person: string;
  person_name: string;
  person_designation: string;
  role_in_committee: string;
  sequence: number;
  created_at: string;
  updated_at: string;
}

export interface AcademicCalendarItem {
  id: string;
  academic_year: string;
  title: string;
  notes: string;
  file_asset: string | null;
  file_name: string;
  created_at: string;
  updated_at: string;
}

export interface FeeComponent {
  head: string;
  amount_inr: number | string;
}

export interface FeeStructureItem {
  id: string;
  program: string;
  program_name: string;
  program_code: string;
  academic_year: string;
  components: FeeComponent[];
  total_amount_inr: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface DepartmentPayload {
  name: string;
  slug: string;
  code?: string;
  description?: string;
  status?: RecordStatus;
}

export interface ProgramPayload {
  department?: string | null;
  name: string;
  code: string;
  level?: ProgramLevel;
  duration_text?: string;
  mode?: ProgramMode;
  status?: RecordStatus;
}

export interface PeopleProfilePayload {
  user?: string | null;
  department?: string | null;
  full_name: string;
  photo_file?: string | null;
  email?: string;
  phone?: string;
  designation?: string;
  bio?: string;
  profile_type?: ProfileType;
  status?: RecordStatus;
}

export interface CommitteePayload {
  code: string;
  name: string;
  description?: string;
  committee_type?: CommitteeType;
  status?: RecordStatus;
}

export interface CommitteeMemberPayload {
  committee: string;
  person: string;
  role_in_committee?: string;
  sequence?: number;
}

export interface AcademicCalendarPayload {
  academic_year: string;
  title?: string;
  notes?: string;
  file_asset?: string | null;
}

export interface FeeStructurePayload {
  program: string;
  academic_year: string;
  components?: FeeComponent[];
  total_amount_inr?: string | number;
  notes?: string;
}

async function fetchList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export function fetchDepartments(): Promise<DepartmentItem[]> {
  return fetchList<DepartmentItem>("/api/v1/departments/");
}

export function createDepartment(payload: DepartmentPayload): Promise<DepartmentItem> {
  return authenticatedFetch<DepartmentItem>("/api/v1/departments/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateDepartment(id: string, payload: Partial<DepartmentPayload>): Promise<DepartmentItem> {
  return authenticatedFetch<DepartmentItem>(`/api/v1/departments/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteDepartment(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/departments/${id}/`, { method: "DELETE" });
}

export function fetchPrograms(): Promise<ProgramItem[]> {
  return fetchList<ProgramItem>("/api/v1/programs/");
}

export function createProgram(payload: ProgramPayload): Promise<ProgramItem> {
  return authenticatedFetch<ProgramItem>("/api/v1/programs/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateProgram(id: string, payload: Partial<ProgramPayload>): Promise<ProgramItem> {
  return authenticatedFetch<ProgramItem>(`/api/v1/programs/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteProgram(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/programs/${id}/`, { method: "DELETE" });
}

export function fetchPeopleProfiles(): Promise<PeopleProfileItem[]> {
  return fetchList<PeopleProfileItem>("/api/v1/people/");
}

export function createPeopleProfile(payload: PeopleProfilePayload): Promise<PeopleProfileItem> {
  return authenticatedFetch<PeopleProfileItem>("/api/v1/people/", { method: "POST", body: JSON.stringify(payload) });
}

export function updatePeopleProfile(id: string, payload: Partial<PeopleProfilePayload>): Promise<PeopleProfileItem> {
  return authenticatedFetch<PeopleProfileItem>(`/api/v1/people/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deletePeopleProfile(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/people/${id}/`, { method: "DELETE" });
}

export function fetchCommittees(): Promise<CommitteeItem[]> {
  return fetchList<CommitteeItem>("/api/v1/committees/");
}

export function createCommittee(payload: CommitteePayload): Promise<CommitteeItem> {
  return authenticatedFetch<CommitteeItem>("/api/v1/committees/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateCommittee(id: string, payload: Partial<CommitteePayload>): Promise<CommitteeItem> {
  return authenticatedFetch<CommitteeItem>(`/api/v1/committees/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteCommittee(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/committees/${id}/`, { method: "DELETE" });
}

export function fetchCommitteeMembers(): Promise<CommitteeMemberItem[]> {
  return fetchList<CommitteeMemberItem>("/api/v1/committee-members/");
}

export function createCommitteeMember(payload: CommitteeMemberPayload): Promise<CommitteeMemberItem> {
  return authenticatedFetch<CommitteeMemberItem>("/api/v1/committee-members/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateCommitteeMember(id: string, payload: Partial<CommitteeMemberPayload>): Promise<CommitteeMemberItem> {
  return authenticatedFetch<CommitteeMemberItem>(`/api/v1/committee-members/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteCommitteeMember(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/committee-members/${id}/`, { method: "DELETE" });
}

export function fetchAcademicCalendars(): Promise<AcademicCalendarItem[]> {
  return fetchList<AcademicCalendarItem>("/api/v1/academic-calendars/");
}

export function createAcademicCalendar(payload: AcademicCalendarPayload): Promise<AcademicCalendarItem> {
  return authenticatedFetch<AcademicCalendarItem>("/api/v1/academic-calendars/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateAcademicCalendar(id: string, payload: Partial<AcademicCalendarPayload>): Promise<AcademicCalendarItem> {
  return authenticatedFetch<AcademicCalendarItem>(`/api/v1/academic-calendars/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteAcademicCalendar(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/academic-calendars/${id}/`, { method: "DELETE" });
}

export function fetchFeeStructures(): Promise<FeeStructureItem[]> {
  return fetchList<FeeStructureItem>("/api/v1/fee-structures/");
}

export function createFeeStructure(payload: FeeStructurePayload): Promise<FeeStructureItem> {
  return authenticatedFetch<FeeStructureItem>("/api/v1/fee-structures/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateFeeStructure(id: string, payload: Partial<FeeStructurePayload>): Promise<FeeStructureItem> {
  return authenticatedFetch<FeeStructureItem>(`/api/v1/fee-structures/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteFeeStructure(id: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/fee-structures/${id}/`, { method: "DELETE" });
}
