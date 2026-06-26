import { NextRequest, NextResponse } from "next/server";
import { tenantSlugFromHost } from "./lib/tenant";

const PUBLIC_FILE = /\.[a-zA-Z0-9]+$/;
const PLATFORM_PATHS = new Set(["auth", "dashboard"]);

const LEGACY_DASHBOARD_PATHS: Record<string, string> = {
  "/dashboard/master_data": "/dashboard/master-data",
  "/dashboard/master_data/imports": "/dashboard/master-data/imports",
  "/dashboard/public_content": "/dashboard/public-content",
  "/dashboard/site_settings": "/dashboard/site-settings",
  "/dashboard/user_roles": "/dashboard/users",
  "/dashboard/sub_admins": "/dashboard/users/sub-admins",
  "/dashboard/website/homepage_sections": "/dashboard/website/homepage/sections",
};

function normalizeLegacyDashboardPath(pathname: string): string | null {
  if (LEGACY_DASHBOARD_PATHS[pathname]) return LEGACY_DASHBOARD_PATHS[pathname];
  const normalized = pathname.replace("/dashboard/master_data/", "/dashboard/master-data/").replace("/dashboard/public_content/", "/dashboard/public-content/").replace("/dashboard/site_settings/", "/dashboard/site-settings/");
  return normalized !== pathname ? normalized : null;
}


function apiBaseUrl(): string {
  return (
    process.env.INTERNAL_API_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

function hostnameFromRequest(request: NextRequest): string {
  return request.headers.get("host")?.split(":")[0].toLowerCase() ?? "";
}

function isLocalOrPlatformRoot(hostname: string): boolean {
  if (!hostname) return true;
  if (hostname === "localhost" || hostname === "127.0.0.1" || hostname === "0.0.0.0") return true;
  const platformBase = (process.env.NEXT_PUBLIC_PLATFORM_BASE_DOMAIN ?? "heiplatform.local").toLowerCase();
  return hostname === platformBase;
}

async function resolveTenantSlugForCustomHost(request: NextRequest): Promise<string | null> {
  const host = request.headers.get("host") ?? "";
  try {
    const response = await fetch(`${apiBaseUrl()}/api/v1/public/resolve-host/?host=${encodeURIComponent(host)}`, {
      headers: {
        "X-Public-Host": host,
        "X-Public-Proto": request.nextUrl.protocol.replace(":", "") || "https",
      },
      cache: "no-store",
    });
    if (!response.ok) return null;
    const payload = (await response.json()) as { tenant?: { slug?: string } };
    return typeof payload.tenant?.slug === "string" && payload.tenant.slug ? payload.tenant.slug : null;
  } catch {
    return null;
  }
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const normalizedDashboardPath = normalizeLegacyDashboardPath(pathname);
  if (normalizedDashboardPath) {
    const url = request.nextUrl.clone();
    url.pathname = normalizedDashboardPath;
    return NextResponse.redirect(url);
  }
  const isSeoFile = pathname === "/robots.txt" || pathname === "/sitemap.xml";
  if (
    pathname.startsWith("/_next") ||
    pathname.startsWith("/api") ||
    pathname === "/favicon.ico" ||
    (PUBLIC_FILE.test(pathname) && !isSeoFile)
  ) {
    return NextResponse.next();
  }

  const firstSegment = pathname.split("/").filter(Boolean)[0] ?? "";
  if (PLATFORM_PATHS.has(firstSegment)) return NextResponse.next();

  const hostname = hostnameFromRequest(request);
  if (isLocalOrPlatformRoot(hostname)) return NextResponse.next();

  const tenantSlug = tenantSlugFromHost(request.headers.get("host") ?? "") ?? await resolveTenantSlugForCustomHost(request);
  if (!tenantSlug) return NextResponse.next();

  if (pathname === `/${tenantSlug}` || pathname.startsWith(`/${tenantSlug}/`)) {
    return NextResponse.next();
  }

  const url = request.nextUrl.clone();
  url.pathname = `/${tenantSlug}${pathname === "/" ? "" : pathname}`;
  return NextResponse.rewrite(url);
}

export const config = {
  matcher: ["/((?!_next/static|_next/image).*)"],
};
