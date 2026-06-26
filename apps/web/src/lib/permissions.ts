import type { CurrentUser } from "./auth";

/**
 * Frontend permission check mirroring backend RBAC codes (e.g.
 * "disclosures.publish"). This only controls UI affordances; the
 * backend independently enforces every permission.
 */
export function hasPermission(user: CurrentUser | null, code: string): boolean {
  if (!user) return false;
  return user.permissions.includes(code);
}

export function hasAnyPermission(user: CurrentUser | null, codes: string[] | undefined): boolean {
  if (!codes || codes.length === 0) return true;
  if (!user) return false;
  return codes.some((code) => user.permissions.includes(code));
}

export function hasAllPermissions(user: CurrentUser | null, codes: string[] | undefined): boolean {
  if (!codes || codes.length === 0) return true;
  if (!user) return false;
  return codes.every((code) => user.permissions.includes(code));
}

export function isFeatureSurfaceEnabled(user: CurrentUser | null, surfaceKey: string): boolean {
  if (!surfaceKey) return true;
  if (!user?.feature_access) return true;
  const surfaces = user.feature_access.surfaces ?? [];
  const surface = surfaces.find((item) => item.key === surfaceKey);
  return surface ? Boolean(surface.enabled) : false;
}

export function areFeatureSurfacesEnabled(user: CurrentUser | null, surfaceKeys: string[] | undefined): boolean {
  if (!surfaceKeys || surfaceKeys.length === 0) return true;
  return surfaceKeys.every((key) => isFeatureSurfaceEnabled(user, key));
}

export function isObjectScopedSubAdmin(user: CurrentUser | null): boolean {
  return Boolean(user?.subadmin_scope?.is_object_scoped);
}

export function hasSubAdminArea(user: CurrentUser | null, areaKey: string): boolean {
  if (!isObjectScopedSubAdmin(user)) return true;
  return Boolean(user?.subadmin_scope?.allowed_area_keys?.includes(areaKey));
}

export function hasAnySubAdminArea(user: CurrentUser | null, areaKeys: string[] | undefined): boolean {
  if (!areaKeys || areaKeys.length === 0) return true;
  if (!isObjectScopedSubAdmin(user)) return true;
  const allowed = new Set(user?.subadmin_scope?.allowed_area_keys ?? []);
  return areaKeys.some((areaKey) => allowed.has(areaKey));
}
