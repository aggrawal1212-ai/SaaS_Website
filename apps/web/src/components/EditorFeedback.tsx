import type { ReactNode } from "react";

export type EditorAlertTone = "success" | "error" | "warning" | "info";

const alertToneClasses: Record<EditorAlertTone, string> = {
  success: "border-emerald-200 bg-emerald-50 text-emerald-800",
  error: "border-red-200 bg-red-50 text-red-800",
  warning: "border-amber-200 bg-amber-50 text-amber-800",
  info: "border-blue-200 bg-blue-50 text-blue-800",
};

export interface FieldIssue {
  field: string;
  message: string;
}

export function EditorAlert({ tone, title, children }: { tone: EditorAlertTone; title?: string; children: ReactNode }) {
  return (
    <div className={`rounded-2xl border p-4 text-sm shadow-sm ${alertToneClasses[tone]}`} role={tone === "error" ? "alert" : "status"}>
      {title ? <p className="font-semibold">{title}</p> : null}
      <div className={title ? "mt-1 leading-6" : "leading-6"}>{children}</div>
    </div>
  );
}

export function EditorValidationSummary({ issues }: { issues: FieldIssue[] }) {
  if (!issues.length) return null;
  return (
    <EditorAlert tone="error" title="Fix these fields before continuing">
      <ul className="mt-2 list-disc space-y-1 pl-5">
        {issues.map((issue) => (
          <li key={`${issue.field}-${issue.message}`}>{issue.message}</li>
        ))}
      </ul>
    </EditorAlert>
  );
}

export function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return <span className="mt-1 block text-xs font-medium text-red-600">{message}</span>;
}

export function hasValue(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === "string") return value.trim().length > 0;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === "object") return Object.keys(value as Record<string, unknown>).length > 0;
  return true;
}

export function looksLikeEmail(value: string): boolean {
  if (!value.trim()) return true;
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

export function looksLikeHexColor(value: string): boolean {
  return /^#[0-9a-fA-F]{6}$/.test(value.trim());
}

export function looksLikeSlug(value: string): boolean {
  return /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value.trim());
}

export function normalizeEditorError(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

export function confirmEditorAction(message: string): boolean {
  if (typeof window === "undefined") return true;
  return window.confirm(message);
}
