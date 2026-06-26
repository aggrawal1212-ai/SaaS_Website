/**
 * Typed fetch wrapper for the platform API.
 *
 * Tenant identity is resolved server-side from the request host or, during
 * local testing, from the authenticated user's active membership or an
 * explicit tenant-slug header that is verified server-side against membership.
 */
function getApiBaseUrl(): string {
  if (typeof window === "undefined") {
    return process.env.INTERNAL_API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  }

  const configured = process.env.NEXT_PUBLIC_API_URL;
  if (configured && configured !== "auto") return configured;

  const host = window.location.hostname;
  if (host === "web") return "http://api:8000";
  if (host === "localhost" || host === "127.0.0.1" || host === "0.0.0.0") return "http://localhost:8000";

  return process.env.NEXT_PUBLIC_API_URL && process.env.NEXT_PUBLIC_API_URL !== "auto"
    ? process.env.NEXT_PUBLIC_API_URL
    : "http://localhost:8000";
}

export type QueryParams = Record<string, string | number | boolean | null | undefined>;

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: unknown,
  ) {
    super(extractErrorMessage(status, body));
  }
}

function extractErrorMessage(status: number, body: unknown): string {
  if (typeof body === "string" && body.trim()) {
    return sanitizeApiErrorString(status, body);
  }
  if (body && typeof body === "object") {
    const maybeDetail = (body as { detail?: unknown }).detail;
    if (typeof maybeDetail === "string" && maybeDetail.trim()) return maybeDetail;
    const maybeError = (body as { error?: unknown }).error;
    if (typeof maybeError === "string" && maybeError.trim()) return maybeError;

    const fieldErrors = flattenApiErrors(body);
    if (fieldErrors.length > 0) {
      return fieldErrors.slice(0, 6).join(" ");
    }
  }
  return `API request failed with status ${status}`;
}

function sanitizeApiErrorString(status: number, value: string): string {
  const text = value.trim();
  const looksLikeHtml = /<html[\s>]|<!doctype html|<body[\s>]|<pre[\s>]|<script[\s>]/i.test(text);
  const looksLikeDjangoDebug = /you.re seeing this error because you have .*debug\s*=\s*true|django/i.test(text) && /settings file|traceback|urlpatterns|status code/i.test(text);
  if (looksLikeHtml || looksLikeDjangoDebug) {
    if (status === 404) return "This dashboard page or API endpoint is not available yet. Use Dashboard to return to the main workspace.";
    if (status >= 500) return "The server returned a technical error. Please retry after saving your work, or ask the platform administrator to check the API logs.";
    return `The server returned a non-JSON response with status ${status}. Please retry from the dashboard.`;
  }
  return text.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").slice(0, 600);
}

function flattenApiErrors(value: unknown, prefix = ""): string[] {
  if (typeof value === "string" && value.trim()) {
    return [`${prefix ? `${labelizeApiField(prefix)}: ` : ""}${value.trim()}`];
  }
  if (Array.isArray(value)) {
    return value.flatMap((item) => flattenApiErrors(item, prefix));
  }
  if (value && typeof value === "object") {
    return Object.entries(value as Record<string, unknown>).flatMap(([key, nested]) => {
      const nextPrefix = prefix ? `${prefix}.${key}` : key;
      return flattenApiErrors(nested, nextPrefix);
    });
  }
  return [];
}

function labelizeApiField(value: string): string {
  return value
    .replace(/\./g, " → ")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function buildUrl(path: string, query?: QueryParams): string {
  const url = new URL(path.startsWith("http") ? path : `${getApiBaseUrl()}${path}`);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

export interface ApiFetchOptions extends RequestInit {
  token?: string | null;
  query?: QueryParams;
  next?: { revalidate?: number | false; tags?: string[] };
}

export async function apiFetch<T>(
  path: string,
  options: ApiFetchOptions = {},
): Promise<T> {
  const { token, query, ...init } = options;
  const headers = new Headers(init.headers);

  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(buildUrl(path, query), {
    ...init,
    headers,
    cache: init.cache ?? "no-store",
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const body = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text().catch(() => "");

  if (!response.ok) {
    throw new ApiError(response.status, body);
  }
  return body as T;
}

export function listResults<T>(payload: T[] | PaginatedResponse<T>): T[] {
  return Array.isArray(payload) ? payload : payload.results;
}
