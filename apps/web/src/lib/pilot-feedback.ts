export type PilotFeedbackSectionId =
  | "operator-prep"
  | "platform-onboarding"
  | "master-admin-login"
  | "start-website"
  | "sample-editing"
  | "public-site"
  | "overall-readiness";

export interface PilotFeedbackChecklistItem {
  id: string;
  section: PilotFeedbackSectionId;
  label: string;
  expected: string;
}

export interface PilotFeedbackSection {
  id: PilotFeedbackSectionId;
  title: string;
  audience: "operator" | "superadmin" | "institution admin" | "public visitor";
  goal: string;
  route?: string;
}

export const PILOT_FEEDBACK_STORAGE_KEY = "hei-saas-local-pilot-feedback-v1";

export const PILOT_FEEDBACK_SECTIONS: PilotFeedbackSection[] = [
  {
    id: "operator-prep",
    title: "Local preparation",
    audience: "operator",
    route: "/dashboard/platform/pilot-readiness",
    goal: "Confirm local services, sample tenants, readiness report and browser-smoke commands are understandable before the pilot starts.",
  },
  {
    id: "platform-onboarding",
    title: "Superadmin onboarding",
    audience: "superadmin",
    route: "/dashboard/platform/tenants",
    goal: "Verify that the superadmin can choose institution type, allowed website features and the login access code without confusion.",
  },
  {
    id: "master-admin-login",
    title: "University-admin login",
    audience: "institution admin",
    route: "/auth/login",
    goal: "Verify that the master admin understands email, password and institution access-code entry.",
  },
  {
    id: "start-website",
    title: "Start Website choice",
    audience: "institution admin",
    route: "/dashboard/website/setup",
    goal: "Verify that the admin understands the difference between editing a complete sample website and creating a blank/custom site.",
  },
  {
    id: "sample-editing",
    title: "Sample replacement guidance",
    audience: "institution admin",
    route: "/dashboard/website",
    goal: "Verify that sample-content warnings, mark-reviewed buttons and editor links are clear enough for a non-technical admin.",
  },
  {
    id: "public-site",
    title: "Public website tour",
    audience: "public visitor",
    route: "/sample-state-university",
    goal: "Verify that homepage, pages, admissions, notices, documents, gallery, contact, disclosures and search feel complete and easy to navigate.",
  },
  {
    id: "overall-readiness",
    title: "Pilot decision",
    audience: "operator",
    goal: "Decide whether the local build is ready for a real pilot demonstration or needs another local polish cycle.",
  },
];

export const PILOT_FEEDBACK_CHECKLIST: PilotFeedbackChecklistItem[] = [
  {
    id: "prep-commands-clear",
    section: "operator-prep",
    label: "Readiness commands are easy to run",
    expected: "Operator can prepare sample tenants and read the pilot-readiness report without searching through old chats.",
  },
  {
    id: "prep-no-deployment-confusion",
    section: "operator-prep",
    label: "Local-only scope is clear",
    expected: "The demo does not ask the operator to configure production providers, domains or deployment credentials.",
  },
  {
    id: "onboarding-institution-type-clear",
    section: "platform-onboarding",
    label: "Institution type selection is clear",
    expected: "Superadmin can explain why the selected institution type changes the recommended sample website and feature access.",
  },
  {
    id: "onboarding-features-clear",
    section: "platform-onboarding",
    label: "Feature selection is understandable",
    expected: "Superadmin can give only relevant website-builder features and avoid enabling future ERP modules.",
  },
  {
    id: "onboarding-code-clear",
    section: "platform-onboarding",
    label: "Access-code handoff is understandable",
    expected: "Superadmin knows the institution code must be shared with the university admin and is required at login.",
  },
  {
    id: "login-code-field-clear",
    section: "master-admin-login",
    label: "Access-code login field is visible",
    expected: "University admin can log in with email, password and institution code without needing platform support.",
  },
  {
    id: "starter-mode-choice-clear",
    section: "start-website",
    label: "Sample-vs-blank choice is clear",
    expected: "University admin understands when to edit the sample website and when to start from a blank/custom setup.",
  },
  {
    id: "sample-apply-result-clear",
    section: "start-website",
    label: "Sample apply result is clear",
    expected: "After applying a sample, the admin sees what pages, notices, documents and gallery items were created.",
  },
  {
    id: "sample-warning-actionable",
    section: "sample-editing",
    label: "Sample warnings are actionable",
    expected: "Admin can identify which sample content must be reviewed, replaced or marked reviewed.",
  },
  {
    id: "edit-links-clear",
    section: "sample-editing",
    label: "Editor links are easy to find",
    expected: "Admin can reach page, homepage, document and gallery editors from the guidance flow.",
  },
  {
    id: "public-header-simple",
    section: "public-site",
    label: "Public header is usable",
    expected: "Visitors can find Home, Admissions, Notices, Documents, Gallery, Contact, Disclosures and Search without menu clutter.",
  },
  {
    id: "public-routes-complete",
    section: "public-site",
    label: "Public sample routes feel complete",
    expected: "The institution sample site looks like a real HEI website, even where files/images are placeholders.",
  },
  {
    id: "scope-remains-website-builder",
    section: "overall-readiness",
    label: "Scope remains website-builder only",
    expected: "No one expects Student ERP, LMS, Hostel, Library, Exam Management or full Admission workflow during this pilot.",
  },
  {
    id: "ready-for-real-pilot",
    section: "overall-readiness",
    label: "Ready for real institution pilot",
    expected: "Remaining issues are minor enough that a controlled pilot can be demonstrated locally.",
  },
];

export const PILOT_FEEDBACK_COPY_TEMPLATE = `Local pilot feedback summary

1. Demo date/time:
2. Reviewer/institution:
3. Overall decision: Ready / Needs fixes / Blocked
4. Biggest blocker:
5. UI confusion points:
6. Missing website-builder content:
7. Routes that failed:
8. Commands that failed:
9. Scope confusion, if any:
10. Next local fixes requested:
`;

export function buildPilotFeedbackMarkdown(values: Record<string, boolean>, notes: Record<string, string>, summary: string) {
  const lines = ["# Local Pilot Feedback", "", `Overall summary: ${summary.trim() || "Not recorded"}`, ""];
  for (const section of PILOT_FEEDBACK_SECTIONS) {
    const items = PILOT_FEEDBACK_CHECKLIST.filter((item) => item.section === section.id);
    lines.push(`## ${section.title}`);
    lines.push(`Audience: ${section.audience}`);
    if (section.route) lines.push(`Route: ${section.route}`);
    lines.push("");
    for (const item of items) {
      lines.push(`- [${values[item.id] ? "x" : " "}] ${item.label}`);
      if (notes[item.id]?.trim()) lines.push(`  - Note: ${notes[item.id].trim()}`);
    }
    lines.push("");
  }
  return lines.join("\n");
}
