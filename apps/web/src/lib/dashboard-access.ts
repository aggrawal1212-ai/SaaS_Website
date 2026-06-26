import type { CurrentUser } from "./auth";
import type { DashboardArea } from "./product-ux";
import {
  areFeatureSurfacesEnabled,
  hasAllPermissions,
  hasAnyPermission,
  hasAnySubAdminArea,
  isObjectScopedSubAdmin,
} from "./permissions";

export interface DashboardAccessRule {
  title: string;
  requiredAllPermissions?: string[];
  requiredAnyPermissions?: string[];
  requiredFeatureSurfaces?: string[];
  subAdminAreaKeys?: string[];
  hiddenForScopedSubAdmins?: boolean;
}

export interface DashboardRouteRule extends DashboardAccessRule {
  prefix: string;
}

export const DASHBOARD_ROUTE_RULES: DashboardRouteRule[] = [
  {
    prefix: "/dashboard/welcome",
    title: "Welcome",
    requiredAnyPermissions: ["website.configure", "tenant.view_settings"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/website/setup",
    title: "Start Website",
    requiredAnyPermissions: ["website.configure"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/website/branding",
    title: "Branding",
    requiredAnyPermissions: ["website.configure", "website.theme.manage", "tenant.update_theme"],
    subAdminAreaKeys: ["branding"],
  },
  {
    prefix: "/dashboard/website/homepage",
    title: "Homepage",
    requiredAnyPermissions: ["website.homepage.manage"],
    subAdminAreaKeys: ["homepage"],
  },
  {
    prefix: "/dashboard/website/pages",
    title: "Website pages",
    requiredAnyPermissions: ["website.pages.create", "website.pages.edit", "website.pages.review"],
    subAdminAreaKeys: ["pages", "all_pages", "admissions_information", "departments", "compliance"],
  },
  {
    prefix: "/dashboard/website/navigation",
    title: "Menus and footer",
    requiredAnyPermissions: ["website.navigation.manage", "website.footer.manage"],
    subAdminAreaKeys: ["navigation"],
  },
  {
    prefix: "/dashboard/website/blocks",
    title: "Reusable blocks",
    requiredAnyPermissions: ["website.blocks.manage", "website.pages.edit"],
    subAdminAreaKeys: ["pages", "all_pages", "homepage"],
  },
  {
    prefix: "/dashboard/website/review",
    title: "Website review",
    requiredAnyPermissions: ["website.pages.review", "website.health.view", "website.compliance.view"],
    subAdminAreaKeys: ["review", "health", "compliance"],
  },
  {
    prefix: "/dashboard/website/launch",
    title: "Launch centre",
    requiredAnyPermissions: ["website.health.view", "website.pages.publish", "website.compliance.publish"],
    subAdminAreaKeys: ["review", "health"],
  },
  {
    prefix: "/dashboard/website/features",
    title: "Feature library",
    requiredAnyPermissions: ["tenant.view_settings", "website.view"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/website",
    title: "Website Builder",
    requiredAnyPermissions: ["website.view", "website.preview", "website.configure"],
  },
  {
    prefix: "/dashboard/public-content",
    title: "Public content",
    requiredAnyPermissions: ["website.notices.manage", "notices.create", "notifications.view", "notifications.update"],
    subAdminAreaKeys: ["notices", "admissions_information", "communication_gateway"],
  },
  {
    prefix: "/dashboard/admissions",
    title: "Admissions information",
    requiredFeatureSurfaces: ["admissions_information"],
    requiredAnyPermissions: ["website.pages.edit", "website.notices.manage", "website.documents.manage"],
    subAdminAreaKeys: ["admissions_information"],
  },
  {
    prefix: "/dashboard/documents",
    title: "Documents",
    requiredAnyPermissions: ["website.documents.manage", "documents.upload", "documents.view_private"],
    subAdminAreaKeys: ["media", "notices", "admissions_information", "compliance"],
  },
  {
    prefix: "/dashboard/media",
    title: "Media Library",
    requiredAnyPermissions: ["website.documents.manage", "documents.upload", "gallery.manage"],
    subAdminAreaKeys: ["media", "gallery", "admissions_information", "compliance", "notices"],
  },
  {
    prefix: "/dashboard/gallery",
    title: "Gallery",
    requiredAnyPermissions: ["gallery.manage", "documents.upload"],
    subAdminAreaKeys: ["gallery", "media"],
  },
  {
    prefix: "/dashboard/disclosures",
    title: "Disclosures",
    requiredFeatureSurfaces: ["accreditation_disclosures"],
    requiredAnyPermissions: ["disclosures.view", "disclosures.create", "disclosures.edit", "website.compliance.view", "website.compliance.edit"],
    subAdminAreaKeys: ["compliance"],
  },
  {
    prefix: "/dashboard/compliance",
    title: "Compliance review",
    requiredFeatureSurfaces: ["accreditation_disclosures"],
    requiredAnyPermissions: ["website.compliance.view", "website.compliance.edit", "website.pages.review"],
    subAdminAreaKeys: ["compliance", "review"],
  },
  {
    prefix: "/dashboard/notifications",
    title: "Notifications",
    requiredFeatureSurfaces: ["communication_gateway"],
    requiredAnyPermissions: ["notifications.view", "notifications.update"],
    subAdminAreaKeys: ["communication_gateway", "notices"],
  },
  {
    prefix: "/dashboard/master-data",
    title: "Departments and people",
    requiredAnyPermissions: ["academics.manage_departments", "academics.manage_programs", "people.manage_profiles"],
    subAdminAreaKeys: ["departments"],
  },
  {
    prefix: "/dashboard/academics",
    title: "Academic master",
    requiredAnyPermissions: ["academics.manage_departments", "academics.manage_programs", "people.manage_profiles"],
    subAdminAreaKeys: ["departments"],
  },
  {
    prefix: "/dashboard/users/sub-admins",
    title: "Sub-admin access",
    requiredAnyPermissions: ["users.view", "users.invite", "users.update"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/users",
    title: "Users and roles",
    requiredAnyPermissions: ["users.view", "users.invite", "users.update"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/audit",
    title: "Activity log",
    requiredAnyPermissions: ["audit.view_tenant"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/workflow",
    title: "Approval queue",
    requiredAnyPermissions: ["website.pages.review", "website.pages.publish", "website.compliance.view"],
    subAdminAreaKeys: ["review"],
  },
  {
    prefix: "/dashboard/site-settings",
    title: "Site settings",
    requiredAnyPermissions: ["website.configure", "tenant.update_theme"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/modules",
    title: "Module configuration",
    requiredAnyPermissions: ["tenant.view_settings", "tenant.manage_modules"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/observability/analytics",
    title: "Public analytics",
    requiredAnyPermissions: ["website.health.view"],
    subAdminAreaKeys: ["health"],
  },
  {
    prefix: "/dashboard/observability",
    title: "Tenant health",
    requiredAnyPermissions: ["website.health.view"],
    subAdminAreaKeys: ["health"],
  },
  {
    prefix: "/dashboard/payments",
    title: "Payments",
    requiredFeatureSurfaces: ["payments"],
    requiredAnyPermissions: ["billing.view", "billing.manage"],
    hiddenForScopedSubAdmins: true,
  },
  {
    prefix: "/dashboard/exams",
    title: "Exam management",
    requiredFeatureSurfaces: ["exam_management"],
    requiredAnyPermissions: ["exams.manage"],
    hiddenForScopedSubAdmins: true,
  },
];

export function canUseArea(user: CurrentUser | null, area: DashboardArea): boolean {
  return accessAllowed(user, area).allowed;
}

export function filterDashboardAreas(user: CurrentUser | null, areas: DashboardArea[]): DashboardArea[] {
  return areas.filter((area) => canUseArea(user, area));
}

export function findRouteRule(pathname: string): DashboardRouteRule | null {
  const normalized = pathname.replace(/\/$/, "") || "/";
  const sorted = [...DASHBOARD_ROUTE_RULES].sort((a, b) => b.prefix.length - a.prefix.length);
  return sorted.find((rule) => normalized === rule.prefix || normalized.startsWith(`${rule.prefix}/`)) ?? null;
}

export function accessAllowed(user: CurrentUser | null, rule: DashboardAccessRule): { allowed: boolean; reason: string } {
  if (!user) return { allowed: false, reason: "Sign in again to continue." };
  if (rule.hiddenForScopedSubAdmins && isObjectScopedSubAdmin(user)) {
    return { allowed: false, reason: "This screen is reserved for institution administrators." };
  }
  if (!areFeatureSurfacesEnabled(user, rule.requiredFeatureSurfaces)) {
    return { allowed: false, reason: "This feature was not enabled for this institution by the platform superuser." };
  }
  if (!hasAllPermissions(user, rule.requiredAllPermissions)) {
    return { allowed: false, reason: "Your current role is missing required access for this screen." };
  }
  if (!hasAnyPermission(user, rule.requiredAnyPermissions)) {
    return { allowed: false, reason: "Your current role does not include this website-management area." };
  }
  if (!hasAnySubAdminArea(user, rule.subAdminAreaKeys)) {
    return { allowed: false, reason: "This screen is outside your assigned sub-admin scope." };
  }
  return { allowed: true, reason: "" };
}
