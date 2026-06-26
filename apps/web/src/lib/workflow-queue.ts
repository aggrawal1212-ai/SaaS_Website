import { authenticatedFetch } from "./auth";

export interface WorkflowQueueItem {
  id: string;
  code: string;
  title: string;
  section: string;
  section_name: string;
  status: string;
  applicability_status: string;
  allow_not_applicable: boolean;
  current_public_version_number: number | null;
  latest_version_number: number | null;
  draft_version_number: number | null;
  submitted_version_number: number | null;
  approved_version_number: number | null;
  last_reviewed_at: string | null;
  next_review_due_at: string | null;
  updated_at: string;
}

export interface WorkflowQueueResponse {
  summary: Record<string, number>;
  queues: Record<string, WorkflowQueueItem[]>;
  generated_at: string;
}

export function fetchWorkflowQueue(): Promise<WorkflowQueueResponse> {
  return authenticatedFetch<WorkflowQueueResponse>("/api/v1/disclosures/workflow-queue/");
}
