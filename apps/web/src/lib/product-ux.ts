export interface DashboardArea {
  key: string;
  title: string;
  href: string;
  group: "start" | "build" | "govern" | "advanced";
  description: string;
  nextStep: string;
  primary?: boolean;
  requiredAllPermissions?: string[];
  requiredAnyPermissions?: string[];
  requiredFeatureSurfaces?: string[];
  subAdminAreaKeys?: string[];
  hiddenForScopedSubAdmins?: boolean;
}

export const DASHBOARD_AREAS: DashboardArea[] = [
  {
    key: "start-website",
    title: "Start Website",
    href: "/dashboard/website/setup",
    group: "start",
    description: "Choose a complete sample website or build the public site from a blank structure.",
    nextStep: "Use this first for a new institution website.",
    primary: true,
    requiredAnyPermissions: ["website.configure"],
    hiddenForScopedSubAdmins: true,
  },
  {
    key: "branding",
    title: "Branding",
    href: "/dashboard/website/branding",
    group: "build",
    description: "Configure logo, colours, typography, header style, footer tone and public visual identity.",
    nextStep: "Set the visual identity before launch review.",
    requiredAnyPermissions: ["website.configure", "website.theme.manage", "tenant.update_theme"],
    subAdminAreaKeys: ["branding"],
  },
  {
    key: "homepage",
    title: "Homepage",
    href: "/dashboard/website/homepage/sections",
    group: "build",
    description: "Edit the homepage sections shown on the public website.",
    nextStep: "Edit content blocks after setup creates starter sections.",
    requiredAnyPermissions: ["website.homepage.manage"],
    subAdminAreaKeys: ["homepage"],
  },
  {
    key: "pages",
    title: "Pages",
    href: "/dashboard/website/pages",
    group: "build",
    description: "Create and edit public pages such as About, Administration, Departments, IQAC, RTI and Contact.",
    nextStep: "Keep important pages as draft until reviewed.",
    requiredAnyPermissions: ["website.pages.create", "website.pages.edit", "website.pages.review"],
    subAdminAreaKeys: ["pages", "all_pages", "admissions_information", "departments", "compliance"],
  },
  {
    key: "departments-people",
    title: "Departments and People",
    href: "/dashboard/master-data",
    group: "build",
    description: "Maintain department and people directory records for public display.",
    nextStep: "Add records manually or import them from a prepared sheet.",
    requiredAnyPermissions: ["academics.manage_departments", "academics.manage_programs", "people.manage_profiles"],
    subAdminAreaKeys: ["departments"],
  },
  {
    key: "notices-events",
    title: "Notices and Events",
    href: "/dashboard/public-content",
    group: "build",
    description: "Manage notices, events, page snippets and public contact entries.",
    nextStep: "Publish only final notices intended for visitors.",
    requiredAnyPermissions: ["website.notices.manage", "notices.create", "notifications.view", "notifications.update"],
    subAdminAreaKeys: ["notices", "admissions_information", "communication_gateway"],
  },
  {
    key: "admissions-information",
    title: "Admissions Information",
    href: "/dashboard/admissions",
    group: "build",
    description: "Maintain public admissions notices, dates, brochure links and contact information only.",
    nextStep: "Keep this informational; do not create applicant workflows here.",
    requiredFeatureSurfaces: ["admissions_information"],
    requiredAnyPermissions: ["website.pages.edit", "website.notices.manage", "website.documents.manage"],
    subAdminAreaKeys: ["admissions_information"],
  },
  {
    key: "media-library",
    title: "Media Library",
    href: "/dashboard/media",
    group: "build",
    description: "Manage public documents, media files and gallery images.",
    nextStep: "Upload files once, then attach them to pages or disclosures.",
    requiredAnyPermissions: ["website.documents.manage", "documents.upload", "gallery.manage"],
    subAdminAreaKeys: ["media", "gallery", "admissions_information", "compliance", "notices"],
  },
  {
    key: "menus-footer",
    title: "Menus and Footer",
    href: "/dashboard/website/navigation",
    group: "build",
    description: "Build menus, quick links and footer links for the public website.",
    nextStep: "Check links after pages and documents are ready.",
    requiredAnyPermissions: ["website.navigation.manage", "website.footer.manage"],
    subAdminAreaKeys: ["navigation"],
  },
  {
    key: "compliance-disclosures",
    title: "Compliance and Disclosures",
    href: "/dashboard/disclosures",
    group: "govern",
    description: "Maintain public disclosure pages and supporting documents.",
    nextStep: "Complete mandatory disclosures before launch.",
    requiredFeatureSurfaces: ["accreditation_disclosures"],
    requiredAnyPermissions: ["disclosures.view", "disclosures.create", "disclosures.edit", "website.compliance.view", "website.compliance.edit"],
    subAdminAreaKeys: ["compliance"],
  },
  {
    key: "sub-admins",
    title: "Sub-admins",
    href: "/dashboard/users/sub-admins",
    group: "govern",
    description: "Create staff logins with access limited to selected website areas and pages.",
    nextStep: "Use this instead of sharing the main administrator login.",
    requiredAnyPermissions: ["users.view", "users.invite", "users.update"],
    hiddenForScopedSubAdmins: true,
  },
  {
    key: "launch-centre",
    title: "Launch Centre",
    href: "/dashboard/website/launch",
    group: "govern",
    description: "Manage launch controls for the public website.",
    nextStep: "Launch only after the required items are reviewed.",
    primary: true,
    requiredAnyPermissions: ["website.health.view", "website.pages.publish", "website.compliance.publish"],
    subAdminAreaKeys: ["health", "review"],
  },
  {
    key: "activity-log",
    title: "Activity Log",
    href: "/dashboard/audit",
    group: "govern",
    description: "Review who changed content, documents, disclosures, access settings and launch status.",
    nextStep: "Use this when checking accountability or tracing edits.",
    requiredAnyPermissions: ["audit.view_tenant"],
    hiddenForScopedSubAdmins: true,
  },
];

export const ADVANCED_DASHBOARD_AREAS: DashboardArea[] = [
  {
    key: "platform-onboarding",
    title: "Institution Onboarding",
    href: "/dashboard/platform/tenants",
    group: "advanced",
    description: "Create institutions, master-admin login credentials, selected feature access and institution access codes.",
    nextStep: "Use this for every new institution.",
  },
  {
    key: "advanced-users",
    title: "Advanced Users and Roles",
    href: "/dashboard/users",
    group: "advanced",
    description: "Manage advanced users and roles.",
    nextStep: "Use only when Sub-admins is insufficient.",
    requiredAnyPermissions: ["users.view", "users.invite", "users.update"],
    hiddenForScopedSubAdmins: true,
  },
  {
    key: "approval-queue",
    title: "Approval Queue",
    href: "/dashboard/workflow",
    group: "advanced",
    description: "Review content approval work before publication.",
    nextStep: "Use when checker-maker review is required.",
    requiredAnyPermissions: ["website.pages.review", "website.pages.publish", "website.compliance.view"],
    subAdminAreaKeys: ["review"],
  },
  {
    key: "feature-library",
    title: "Feature Library",
    href: "/dashboard/website/features",
    group: "advanced",
    description: "View the website areas available to this institution.",
    nextStep: "Use after the main website structure is stable.",
    requiredAnyPermissions: ["tenant.view_settings", "website.view"],
    hiddenForScopedSubAdmins: true,
  },
  {
    key: "tenant-health",
    title: "Tenant Health",
    href: "/dashboard/observability",
    group: "advanced",
    description: "Review operational health after launch.",
    nextStep: "Use for technical support review.",
    requiredAnyPermissions: ["website.health.view"],
    subAdminAreaKeys: ["health"],
  },
  {
    key: "platform-support",
    title: "Support Operations",
    href: "/dashboard/platform/support",
    group: "advanced",
    description: "Platform support view for institution health and support notes.",
    nextStep: "Use only for platform-side support.",
  },
  {
    key: "platform-billing",
    title: "Billing Operations",
    href: "/dashboard/platform/billing",
    group: "advanced",
    description: "Platform billing view for plans, invoices and usage.",
    nextStep: "Use only for platform-side billing.",
  },
  {
    key: "platform-security",
    title: "Security and Privacy",
    href: "/dashboard/platform/security",
    group: "advanced",
    description: "Platform security and privacy administration.",
    nextStep: "Use only for platform-side security review.",
  },
  {
    key: "site-settings",
    title: "Advanced Site Settings",
    href: "/dashboard/site-settings",
    group: "advanced",
    description: "Advanced presentation and navigation settings.",
    nextStep: "Use only when standard editors are not enough.",
    requiredAnyPermissions: ["website.configure", "tenant.update_theme"],
    hiddenForScopedSubAdmins: true,
  },
];

export const PLATFORM_DASHBOARD_AREAS: DashboardArea[] = [
  {
    key: "platform-pilot-feedback",
    title: "Pilot Feedback",
    href: "/dashboard/platform/pilot-feedback",
    group: "advanced",
    description: "Record pilot feedback during platform, institution-admin and public-site review.",
    nextStep: "Use during or after a pilot review.",
    primary: true,
  },
  {
    key: "platform-pilot-walkthrough",
    title: "Pilot Walkthrough",
    href: "/dashboard/platform/pilot-walkthrough",
    group: "advanced",
    description: "Step-by-step demo script for onboarding, institution setup and public website review.",
    nextStep: "Use while demonstrating the product.",
    primary: true,
  },
  {
    key: "platform-pilot-readiness",
    title: "Pilot Readiness",
    href: "/dashboard/platform/pilot-readiness",
    group: "advanced",
    description: "Internal report for sample sites and pilot preparation.",
    nextStep: "Use before a pilot demonstration.",
    primary: true,
  },
  {
    key: "platform-onboarding",
    title: "Institution Onboarding",
    href: "/dashboard/platform/tenants",
    group: "advanced",
    description: "Create institutions, master-admin credentials, feature access and access codes.",
    nextStep: "Use this to create or edit institution access.",
    primary: true,
  },
  {
    key: "platform-support",
    title: "Support Operations",
    href: "/dashboard/platform/support",
    group: "advanced",
    description: "Platform support view for institution health and support notes.",
    nextStep: "Use only for platform-side support.",
  },
  {
    key: "platform-billing",
    title: "Billing Operations",
    href: "/dashboard/platform/billing",
    group: "advanced",
    description: "Platform billing view for plans, invoices and usage.",
    nextStep: "Use only for platform-side billing.",
  },
  {
    key: "platform-security",
    title: "Security and Privacy",
    href: "/dashboard/platform/security",
    group: "advanced",
    description: "Platform security and privacy administration.",
    nextStep: "Use only for platform-side security review.",
  },
];

export const PLATFORM_PRIMARY_DASHBOARD_AREAS: DashboardArea[] = PLATFORM_DASHBOARD_AREAS.filter((area) =>
  ["platform-onboarding"].includes(area.key),
);

export const PLATFORM_INTERNAL_DASHBOARD_AREAS: DashboardArea[] = PLATFORM_DASHBOARD_AREAS.filter((area) =>
  !PLATFORM_PRIMARY_DASHBOARD_AREAS.some((primary) => primary.key === area.key),
);

export const TENANT_ADVANCED_DASHBOARD_AREAS: DashboardArea[] = ADVANCED_DASHBOARD_AREAS.filter(
  (area) => !area.key.startsWith("platform-") && !area.href.startsWith("/dashboard/platform"),
);

export const FUTURE_MODULE_CODES = new Set([
  "ADMISSIONS",
  "EXAM_MANAGEMENT",
  "STUDENT_ERP",
  "FACULTY_ERP",
  "ATTENDANCE",
  "LMS",
  "HOSTEL",
  "LIBRARY",
  "PLACEMENT",
  "ALUMNI_PORTAL",
  "GRIEVANCE",
  "INVENTORY_ASSETS",
]);

export function isFutureModuleCode(code: string): boolean {
  return FUTURE_MODULE_CODES.has(code);
}

export function moduleScopeLabel(code: string, category?: string): string {
  if (code === "ADMISSIONS") return "Future admission management; use public admissions information pages for now";
  if (isFutureModuleCode(code)) return "Future module / not enabled in local website-builder scope";
  if (category === "erp") return "Future ERP module";
  return "Website-builder scope";
}

export const TERMINOLOGY_LOCK = [
  { technical: "Tenant", userFacing: "Institution" },
  { technical: "Schema", userFacing: "Sheet Format" },
  { technical: "Payload", userFacing: "Content" },
  { technical: "JSON", userFacing: "Advanced Developer Format" },
  { technical: "Object Permission", userFacing: "Assigned Access" },
  { technical: "Publish Check", userFacing: "Readiness Check" },
  { technical: "File Asset", userFacing: "Media/File" },
  { technical: "Plan Limit", userFacing: "Plan Usage" },
  { technical: "Data Subject Request", userFacing: "Privacy Request" },
  { technical: "ASVS Control", userFacing: "Security Readiness Check" },
  { technical: "CSP Report", userFacing: "Browser Security Report" },
  { technical: "Dependency Scan", userFacing: "Library Vulnerability Check" },
  { technical: "Handoff Status", userFacing: "Institution Activation Status" },
  { technical: "Starter Data Package", userFacing: "Sample Starter Files" },
  { technical: "Welcome Snapshot", userFacing: "Saved Handoff Checklist" },
];
