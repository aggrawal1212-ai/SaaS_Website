import { expect, test } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { gotoAndAssert, loginIfCredentialsProvided } from "./helpers/navigation";

const platformPaths = [
  "/dashboard/platform/pilot-readiness",
  "/dashboard/platform/pilot-walkthrough",
  "/dashboard/platform/pilot-feedback",
  "/dashboard/platform/tenants",
  "/dashboard/platform/security",
  "/dashboard/platform/billing",
  "/dashboard/platform/support",
];

test.describe("platform admin smoke", () => {
  test("platform operations pages render for configured platform staff user", async ({ page }) => {
    const loggedIn = await loginIfCredentialsProvided(page);
    test.skip(!loggedIn, "Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD for platform-admin smoke checks.");

    for (const path of platformPaths) {
      await gotoAndAssert(page, path);
      await expect(page.locator("body")).toContainText(/platform|tenant|security|billing|support|pilot|walkthrough/i);
      await expectBasicAccessibility(page);
    }
  });
});
