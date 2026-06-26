/**
 * Tenant helpers for the white-label public site.
 *
 * The backend is the source of truth for tenant resolution; this helper
 * only derives a display slug for routing on the platform base domain.
 */
const PLATFORM_BASE_DOMAIN =
  process.env.NEXT_PUBLIC_PLATFORM_BASE_DOMAIN ?? "heiplatform.local";

export function tenantSlugFromHost(host: string): string | null {
  const hostname = host.split(":")[0].toLowerCase();
  if (hostname.endsWith(`.${PLATFORM_BASE_DOMAIN}`)) {
    return hostname.slice(0, -(PLATFORM_BASE_DOMAIN.length + 1));
  }
  return null; // custom domains are resolved by the backend
}

export interface Tenant {
  id: string;
  name: string;
  short_name: string;
  slug: string;
  institution_type: string;
  status: string;
}
