const EXTERNAL_URL_PREFIXES = ["http://", "https://", "mailto:", "tel:"];

const PUBLIC_ROUTE_PREFIXES = [
  "pages",
  "admissions",
  "contact",
  "disclosures",
  "notices",
  "documents",
  "gallery",
  "search",
  "sitemap.xml",
  "robots.txt",
];

function startsWithExternalPrefix(value: string): boolean {
  const lower = value.toLowerCase();
  return EXTERNAL_URL_PREFIXES.some((prefix) => lower.startsWith(prefix));
}

function splitPathSuffix(value: string): { path: string; suffix: string } {
  const match = value.match(/^[^?#]*/);
  const path = match?.[0] ?? "";
  return { path, suffix: value.slice(path.length) };
}

function isKnownPublicRoute(path: string): boolean {
  const clean = path.replace(/^\/+|\/+$/g, "");
  return PUBLIC_ROUTE_PREFIXES.some((prefix) => clean === prefix || clean.startsWith(`${prefix}/`));
}

function pathAfterTenantPrefix(path: string, tenantSlug: string): string | null {
  const clean = path.replace(/^\/+|\/+$/g, "");
  if (!clean) return null;
  const parts = clean.split("/");
  const first = parts[0];
  const rest = parts.slice(1).join("/");
  if (first === tenantSlug) return rest || "";
  if (rest && isKnownPublicRoute(rest)) return rest;
  return null;
}

export function normalizePublicHref(rawHref: string | null | undefined, tenantSlug: string): string {
  const value = (rawHref ?? "").trim();
  if (!value) return `/${tenantSlug}`;
  if (startsWithExternalPrefix(value) || value.startsWith("#")) return value;

  const { path, suffix } = splitPathSuffix(value);
  const cleanPath = path.replace(/^\/+|\/+$/g, "");
  if (!cleanPath) return `/${tenantSlug}${suffix}`;

  const tenantRelativePath = pathAfterTenantPrefix(cleanPath, tenantSlug);
  if (tenantRelativePath !== null) {
    return tenantRelativePath ? `/${tenantSlug}/${tenantRelativePath}${suffix}` : `/${tenantSlug}${suffix}`;
  }

  if (isKnownPublicRoute(cleanPath)) {
    return `/${tenantSlug}/${cleanPath}${suffix}`;
  }

  return value.startsWith("/") ? value : `/${value}`;
}
