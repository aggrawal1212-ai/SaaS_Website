import { expect, test } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { gotoAndAssert, loginIfCredentialsProvided } from "./helpers/navigation";

test.describe("authenticated dashboard smoke", () => {
  test("dashboard and welcome route render for configured test user", async ({ page }) => {
    const loggedIn = await loginIfCredentialsProvided(page);
    test.skip(!loggedIn, "Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD to run authenticated dashboard smoke tests.");

    await gotoAndAssert(page, "/dashboard");
    await expectBasicAccessibility(page);
    await gotoAndAssert(page, "/dashboard/welcome");
    await expect(page.getByRole("heading", { name: /welcome|getting started|onboarding/i }).first()).toBeVisible();
    await expectBasicAccessibility(page);
  });
});
