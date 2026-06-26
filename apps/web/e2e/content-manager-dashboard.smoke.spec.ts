import { expect, test } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { gotoAndAssert, loginAsTenantAdminIfProvided } from "./helpers/navigation";

type ContentManagerRoute = {
  path: string;
  heading: RegExp;
  body: RegExp;
};

const contentManagerRoutes: ContentManagerRoute[] = [
  {
    path: "/dashboard/website",
    heading: /website/i,
    body: /branding|homepage|pages|navigation|launch/i,
  },
  {
    path: "/dashboard/website/branding",
    heading: /branding/i,
    body: /institution|website|colour|seo/i,
  },
  {
    path: "/dashboard/website/homepage",
    heading: /homepage/i,
    body: /hero|notice|section|preview/i,
  },
  {
    path: "/dashboard/website/homepage/sections",
    heading: /section|homepage/i,
    body: /section|content|json|save/i,
  },
  {
    path: "/dashboard/website/pages",
    heading: /page/i,
    body: /title|slug|publish|seo/i,
  },
  {
    path: "/dashboard/website/navigation",
    heading: /navigation|footer/i,
    body: /menu|footer|quick link/i,
  },
  {
    path: "/dashboard/public-content",
    heading: /public content|content/i,
    body: /notice|contact|publish|page/i,
  },
  {
    path: "/dashboard/documents",
    heading: /document|media/i,
    body: /upload|archive|public|replacement/i,
  },
  {
    path: "/dashboard/gallery",
    heading: /gallery/i,
    body: /album|image|caption|public/i,
  },
  {
    path: "/dashboard/disclosures",
    heading: /disclosure/i,
    body: /status|review|public|document/i,
  },
  {
    path: "/dashboard/admissions",
    heading: /admission/i,
    body: /session|overview|important date|brochure|contact/i,
  },
];

const deniedCopy = /not available for your account|not assigned to your account|assigned access|outside your assigned access/i;
const implementationCopy = /docker|django|local testing|handoff|what is done|what is remaining/i;

test.describe("content manager dashboard smoke", () => {
  test("tenant-admin content manager routes render actionable editor screens", async ({ page }) => {
    const loggedIn = await loginAsTenantAdminIfProvided(page);
    test.skip(
      !loggedIn,
      "Set E2E_TENANT_ADMIN_EMAIL/E2E_TENANT_ADMIN_PASSWORD, or E2E_ADMIN_EMAIL/E2E_ADMIN_PASSWORD for a tenant admin, to run content-manager smoke checks.",
    );

    for (const route of contentManagerRoutes) {
      await gotoAndAssert(page, route.path);
      await expect(page.getByRole("heading", { name: route.heading }).first()).toBeVisible();
      await expect(page.locator("body")).toContainText(route.body);
      await expect(page.locator("body")).not.toContainText(deniedCopy);
      await expect(page.locator("body")).not.toContainText(implementationCopy);
      await expectBasicAccessibility(page);
    }
  });
});
