export interface PilotWalkthroughStep {
  id: string;
  audience: "platform" | "institution" | "public" | "operator";
  title: string;
  goal: string;
  route?: string;
  checks: string[];
  talkingPoints: string[];
}

export interface PilotSampleRoute {
  label: string;
  slug: string;
  institutionType: string;
  primaryUrl: string;
  routes: string[];
}

export const PILOT_WALKTHROUGH_COMMANDS = {
  prepare: "docker compose run --rm api python manage.py prepare_institution_type_sample_sites --apply",
  readiness: "docker compose run --rm api python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers",
  apiChecks: "docker compose run --rm api python manage.py test tests.local_access.test_l7_local_pilot_readiness --settings=config.settings.test -v 2 --keepdb",
  browserSmoke: "docker compose run --rm web npm run e2e:sample-sites",
  startServices: "docker compose up -d --build api web",
};

export const PILOT_WALKTHROUGH_STEPS: PilotWalkthroughStep[] = [
  {
    id: "prepare-local-demo",
    audience: "operator",
    title: "Prepare the local demonstration data",
    goal: "Confirm Docker services, migrations, platform seed and all institution-type sample websites are ready before opening the browser.",
    route: "/dashboard/platform/pilot-readiness",
    checks: [
      "Run the L7 pilot-readiness command and resolve any critical blocker.",
      "Generate institution-type sample sites with the explicit --apply command.",
      "Open the platform Pilot Readiness page and confirm the sample-site count is complete.",
    ],
    talkingPoints: [
      "The pilot environment is local-first and does not require deployment work.",
      "The report is read-only; it does not silently seed or mutate data.",
      "Sample sites cover common Indian HEI categories for demonstration and testing.",
    ],
  },
  {
    id: "platform-onboarding",
    audience: "platform",
    title: "Show superadmin institution onboarding",
    goal: "Demonstrate that the platform superadmin controls institution type, enabled website-builder features and the institution login access code.",
    route: "/dashboard/platform/tenants",
    checks: [
      "Select institution type before creating the institution.",
      "Select only the website-builder features that should be enabled.",
      "Set the institution access code and preserve it for the master-admin handoff.",
    ],
    talkingPoints: [
      "The superadmin does not grant every feature by default.",
      "Feature access is selected before the master admin begins website setup.",
      "ERP modules remain future-labelled and are not part of this local website-builder pilot.",
    ],
  },
  {
    id: "admin-sample-start",
    audience: "institution",
    title: "Show university admin Start Website choices",
    goal: "Show that the university admin can either edit a complete sample website or create a website from a blank/custom setup.",
    route: "/dashboard/website/setup",
    checks: [
      "Choose Edit a complete sample website.",
      "Preview the recommended blueprint for the selected institution type.",
      "Apply the blueprint and open the public site.",
    ],
    talkingPoints: [
      "This solves the blank-page problem for non-technical university administrators.",
      "Sample content is editable and clearly marked until reviewed or replaced.",
      "Admissions stays informational: links, dates, notices, brochure and contact details only.",
    ],
  },
  {
    id: "admin-review-sample",
    audience: "institution",
    title: "Show sample review and replacement guidance",
    goal: "Demonstrate how the master admin can identify sample content and clear review markers after editing or approving it.",
    route: "/dashboard/website",
    checks: [
      "Open the sample-content warning card after applying a sample website.",
      "Edit one sample page or use Mark reviewed for a content group.",
      "Run the sample acceptance command to confirm markers are closed.",
    ],
    talkingPoints: [
      "The system prevents sample content from being forgotten before a real launch.",
      "Review actions are explicit write actions, not hidden read-side mutations.",
      "Admins can either replace sample data or formally mark it reviewed.",
    ],
  },
  {
    id: "public-site-tour",
    audience: "public",
    title: "Tour the public website",
    goal: "Show the visitor experience across homepage, pages, notices, documents, gallery, admissions, contact, disclosures, search, sitemap and robots.",
    route: "/sample-state-university",
    checks: [
      "Open homepage and primary navigation.",
      "Open admissions, contact and disclosures from the public header.",
      "Search for admissions or notices and confirm no visitor-facing error.",
    ],
    talkingPoints: [
      "The public UI is intentionally simple for students, parents and general visitors.",
      "Mandatory disclosures and contact information are prominent.",
      "The same sample content doubles as test coverage for public routes.",
    ],
  },
];

export const PILOT_SAMPLE_ROUTES: PilotSampleRoute[] = [
  { label: "Research Institute", slug: "sample-research-institute", institutionType: "Research institute", primaryUrl: "/sample-research-institute", routes: ["/pages/about", "/pages/research", "/pages/central-facilities", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=research"] },
  { label: "Central University", slug: "sample-central-university", institutionType: "Central university", primaryUrl: "/sample-central-university", routes: ["/pages/about", "/pages/research", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=admissions"] },
  { label: "State University", slug: "sample-state-university", institutionType: "State university", primaryUrl: "/sample-state-university", routes: ["/pages/about", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=admissions"] },
  { label: "Affiliating University", slug: "sample-affiliating-university", institutionType: "Affiliating university", primaryUrl: "/sample-affiliating-university", routes: ["/pages/about", "/pages/departments", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=circular"] },
  { label: "Non-affiliating University", slug: "sample-non-affiliating-university", institutionType: "Non-affiliating university", primaryUrl: "/sample-non-affiliating-university", routes: ["/pages/about", "/pages/programmes", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=programmes"] },
  { label: "Deemed University", slug: "sample-deemed-university", institutionType: "Deemed university", primaryUrl: "/sample-deemed-university", routes: ["/pages/about", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=research"] },
  { label: "Government College", slug: "sample-government-college", institutionType: "Government college", primaryUrl: "/sample-government-college", routes: ["/pages/about", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=students"] },
  { label: "Autonomous College", slug: "sample-autonomous-college", institutionType: "Autonomous college", primaryUrl: "/sample-autonomous-college", routes: ["/pages/about", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=iqac"] },
  { label: "Private College", slug: "sample-private-college", institutionType: "Private college", primaryUrl: "/sample-private-college", routes: ["/pages/about", "/admissions", "/notices", "/documents", "/gallery", "/contact", "/disclosures", "/search?q=library"] },
];