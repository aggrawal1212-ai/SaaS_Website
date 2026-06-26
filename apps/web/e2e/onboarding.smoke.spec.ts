import { expect, test } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { gotoAndAssert } from "./helpers/navigation";

test.describe("public onboarding smoke", () => {
  test("activation-request form is reachable and labelled", async ({ page }) => {
    await gotoAndAssert(page, "/activation-request", /Activation|Request|HEI/i);
    await expect(page.getByRole("heading", { name: /activation|pilot|request/i })).toBeVisible();
    await expectBasicAccessibility(page);

    const institutionField = page.getByLabel(/institution|college|university/i).first();
    await expect(institutionField).toBeVisible();
    await expect(page.getByRole("button", { name: /submit|send|request/i })).toBeVisible();
  });
});
