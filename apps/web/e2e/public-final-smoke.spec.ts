import { expect, test, type Page } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { demoTenantSlug, gotoAndAssert, sampleInstitutionTypeTenantSlugs } from "./helpers/navigation";

const representativeSlugs = [demoTenantSlug, ...sampleInstitutionTypeTenantSlugs().slice(0, 3)];

async function firstInternalHref(page: Page, selector: string) {
  const href = await page.locator(selector).first().getAttribute("href");
  expect(href, `Expected at least one public detail link matching ${selector}.`).toBeTruthy();
  return href!;
}

test.describe("final public website smoke review", () => {
  for (const slug of representativeSlugs) {
    test(`${slug} exposes polished public page and disclosure detail routes`, async ({ page }) => {
      await gotoAndAssert(page, `/${slug}/pages`);
      await expectBasicAccessibility(page);
      const pageHref = await firstInternalHref(page, `a[href*="/${slug}/pages/"]`);
      await gotoAndAssert(page, pageHref);
      await expect(page.getByRole("link", { name: /all pages|public home|back/i }).first()).toBeVisible();
      await expectBasicAccessibility(page);

      await gotoAndAssert(page, `/${slug}/disclosures`);
      await expectBasicAccessibility(page);
      const disclosureHref = await firstInternalHref(page, `a[href*="/${slug}/disclosures/"]`);
      await gotoAndAssert(page, disclosureHref);
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
      await expectBasicAccessibility(page);
    });
  }

  test("public not-found page is readable and keyboard-safe", async ({ page }) => {
    const response = await page.goto("/missing-public-page-for-smoke-review", { waitUntil: "domcontentloaded" });
    expect(response, "Missing public route should return a response.").not.toBeNull();
    expect(response!.status(), "Missing public route should return a 404 status.").toBe(404);
    await expect(page.getByRole("heading", { name: /not available|not found/i })).toBeVisible();
    await expectBasicAccessibility(page);
  });

  test("public page without a matching item shows a clean 404 state", async ({ page }) => {
    const response = await page.goto(`/${demoTenantSlug}/pages/not-a-real-public-page`, { waitUntil: "domcontentloaded" });
    expect(response, "Missing public page should return a response.").not.toBeNull();
    expect(response!.status(), "Missing public page should return a 404 status.").toBe(404);
    await expect(page.getByRole("heading", { name: /not available|not found/i })).toBeVisible();
    await expectBasicAccessibility(page);
  });
});
