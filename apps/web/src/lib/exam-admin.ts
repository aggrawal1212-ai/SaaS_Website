import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse } from "./api-client";

export interface ExamsSummary {
  modules: { exam_management_enabled: boolean };
  counts: Record<string, number>;
  session_status_counts: Record<string, number>;
  paper_type_counts: Record<string, number>;
  readiness_percentage: number;
  missing_steps: string[];
}

export interface ExamSessionItem {
  id: string;
  name: string;
  academic_year: string;
  exam_type: string;
  status: string;
  start_date: string | null;
  end_date: string | null;
  timetable_count?: number;
  candidate_count?: number;
}

export interface ExamCentreItem {
  id: string;
  code: string;
  name: string;
  address: string;
  is_active: boolean;
  room_count?: number;
}

export interface ExamRoomItem {
  id: string;
  centre: string;
  centre_code: string;
  centre_name: string;
  room_number: string;
  building: string;
  floor: string;
  capacity: number;
  is_active: boolean;
}

export interface ExamTimetableItem {
  id: string;
  session: string;
  session_name: string;
  program: string | null;
  program_name: string;
  program_code: string;
  course_code: string;
  course_title: string;
  paper_code: string;
  paper_title: string;
  paper_type: string;
  exam_date: string;
  start_time: string;
  end_time: string;
  max_marks: number | null;
  min_marks: number | null;
  seat_count?: number;
  invigilator_count?: number;
}

export interface ExamCandidateItem {
  id: string;
  session: string;
  session_name: string;
  program: string | null;
  program_name: string;
  program_code: string;
  roll_number: string;
  enrollment_number: string;
  full_name: string;
  status: string;
}

export interface SeatAssignmentItem {
  id: string;
  timetable_entry: string;
  paper_code: string;
  paper_title: string;
  room: string;
  room_number: string;
  candidate: string;
  candidate_roll_number: string;
  candidate_name: string;
  seat_label: string;
  row_number: number | null;
  column_number: number | null;
  sequence: number;
}

export interface InvigilationAssignmentItem {
  id: string;
  timetable_entry: string;
  paper_code: string;
  paper_title: string;
  room: string;
  room_number: string;
  staff_name: string;
  designation: string;
  role: string;
}

async function fetchList<T>(path: string): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path);
  return listResults(payload);
}

export function fetchExamsSummary(): Promise<ExamsSummary> {
  return authenticatedFetch<ExamsSummary>("/api/v1/exams/summary/");
}

export function fetchExamSessions(): Promise<ExamSessionItem[]> {
  return fetchList<ExamSessionItem>("/api/v1/exams/sessions/");
}

export function createExamSession(payload: Partial<ExamSessionItem>): Promise<ExamSessionItem> {
  return authenticatedFetch<ExamSessionItem>("/api/v1/exams/sessions/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchExamCentres(): Promise<ExamCentreItem[]> {
  return fetchList<ExamCentreItem>("/api/v1/exams/centres/");
}

export function createExamCentre(payload: { code: string; name: string; address?: string; is_active?: boolean }): Promise<ExamCentreItem> {
  return authenticatedFetch<ExamCentreItem>("/api/v1/exams/centres/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchExamRooms(): Promise<ExamRoomItem[]> {
  return fetchList<ExamRoomItem>("/api/v1/exams/rooms/");
}

export function createExamRoom(payload: { centre: string; room_number: string; building?: string; floor?: string; capacity: number; is_active?: boolean }): Promise<ExamRoomItem> {
  return authenticatedFetch<ExamRoomItem>("/api/v1/exams/rooms/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchExamTimetable(): Promise<ExamTimetableItem[]> {
  return fetchList<ExamTimetableItem>("/api/v1/exams/timetable/");
}

export function createExamTimetableEntry(payload: Partial<ExamTimetableItem>): Promise<ExamTimetableItem> {
  return authenticatedFetch<ExamTimetableItem>("/api/v1/exams/timetable/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchExamCandidates(): Promise<ExamCandidateItem[]> {
  return fetchList<ExamCandidateItem>("/api/v1/exams/candidates/");
}

export function createExamCandidate(payload: Partial<ExamCandidateItem>): Promise<ExamCandidateItem> {
  return authenticatedFetch<ExamCandidateItem>("/api/v1/exams/candidates/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchSeatAssignments(): Promise<SeatAssignmentItem[]> {
  return fetchList<SeatAssignmentItem>("/api/v1/exams/seats/");
}

export function createSeatAssignment(payload: Partial<SeatAssignmentItem>): Promise<SeatAssignmentItem> {
  return authenticatedFetch<SeatAssignmentItem>("/api/v1/exams/seats/", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchInvigilationAssignments(): Promise<InvigilationAssignmentItem[]> {
  return fetchList<InvigilationAssignmentItem>("/api/v1/exams/invigilation/");
}

export function createInvigilationAssignment(payload: Partial<InvigilationAssignmentItem>): Promise<InvigilationAssignmentItem> {
  return authenticatedFetch<InvigilationAssignmentItem>("/api/v1/exams/invigilation/", { method: "POST", body: JSON.stringify(payload) });
}
