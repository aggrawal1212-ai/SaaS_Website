import { PUBLIC_PAGE_REVALIDATE_SECONDS } from "./public-site";

export const PUBLIC_SEO_FILE_REVALIDATE_SECONDS = 300;

function apiBaseUrl(): string {
  return (
    process.env.INTERNAL_API_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

function publicHostHeaders(request?: Request): HeadersInit {
  if (!request) return {};
  const headers: Record<string, string> = {};
  const host = request.headers.get("host");
  if (host) headers["X-Public-Host"] = host;
  const forwardedProto = request.headers.get("x-forwarded-proto");
  if (forwardedProto) {
    headers["X-Public-Proto"] = forwardedProto.split(",", 1)[0].trim();
  } else {
    try {
      headers["X-Public-Proto"] = new URL(request.url).protocol.replace(":", "") || "https";
    } catch {
      headers["X-Public-Proto"] = "https";
    }
  }
  return headers;
}

export async function fetchPublicSeoFile(
  tenantSlug: string,
  filename: "robots.txt" | "sitemap.xml",
  request?: Request,
): Promise<Response> {
  const upstreamInit: RequestInit & { next?: { revalidate?: number; tags?: string[] } } = {
    cache: "force-cache",
    headers: publicHostHeaders(request),
    next: {
      revalidate: PUBLIC_SEO_FILE_REVALIDATE_SECONDS,
      tags: [`public:${tenantSlug}`, `public:${tenantSlug}:seo`, `public:${tenantSlug}:${filename}`],
    },
  };
  const upstream = await fetch(`${apiBaseUrl()}/api/v1/public/${encodeURIComponent(tenantSlug)}/${filename}`, upstreamInit);
  const body = await upstream.text();
  const headers = new Headers();
  headers.set("Content-Type", upstream.headers.get("content-type") ?? (filename === "robots.txt" ? "text/plain; charset=utf-8" : "application/xml; charset=utf-8"));
  headers.set("Cache-Control", `public, max-age=${PUBLIC_SEO_FILE_REVALIDATE_SECONDS}, stale-while-revalidate=${PUBLIC_PAGE_REVALIDATE_SECONDS * 5}`);
  const xRobotsTag = upstream.headers.get("x-robots-tag");
  if (xRobotsTag) headers.set("X-Robots-Tag", xRobotsTag);
  return new Response(body, { status: upstream.status, headers });
}
