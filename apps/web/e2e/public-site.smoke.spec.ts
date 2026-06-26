import { expect, test } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { demoTenantSlug, gotoAndAssert, requestAndAssert } from "./helpers/navigation";

const htmlPublicRoutes = [
  `/${demoTenantSlug}`,
  `/${demoTenantSlug}/pages`,
  `/${demoTenantSlug}/pages/about`,
  `/${demoTenantSlug}/admissions`,
  `/${demoTenantSlug}/notices`,
  `/${demoTenantSlug}/documents`,
  `/${demoTenantSlug}/gallery`,
  `/${demoTenantSlug}/contact`,
  `/${demoTenantSlug}/disclosures`,
  `/${demoTenantSlug}/search?q=admission`,
  `/${demoTenantSlug}/search?q=admission&source_type=invalid`,
];

const requiredHeaderLinks = [
  [/home/i, `/${demoTenantSlug}`],
  [/admissions/i, `/${demoTenantSlug}/admissions`],
  [/ugc disclosures|disclosures/i, `/${demoTenantSlug}/disclosures`],
  [/notices/i, `/${demoTenantSlug}/notices`],
  [/documents/i, `/${demoTenantSlug}/documents`],
  [/gallery/i, `/${demoTenantSlug}/gallery`],
  [/contact/i, `/${demoTenantSlug}/contact`],
] as const;

test.describe("public website smoke", () => {
  test("marketing homepage exposes activation and admin entry points", async ({ page }) => {
    await gotoAndAssert(page, "/", /HEI|SaaS|Platform/i);
    await expect(page.getByRole("link", { name: /admin login/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /request activation/i })).toBeVisible();
    await expectBasicAccessibility(page);
  });

  test("demo tenant public HTML routes return success, not hidden 404s", async ({ page }) => {
    for (const path of htmlPublicRoutes) {
      await gotoAndAssert(page, path);
      await expectBasicAccessibility(page);
    }
  });

  test("demo tenant machine-readable public routes return success", async ({ page }) => {
    await requestAndAssert(page, `/${demoTenantSlug}/robots.txt`, /Sitemap:/i);
    await requestAndAssert(page, `/${demoTenantSlug}/sitemap.xml`, new RegExp(`/${demoTenantSlug}`));
  });

  test("public header exposes core visitor links under the active tenant slug", async ({ page }) => {
    await gotoAndAssert(page, `/${demoTenantSlug}`);
    for (const [name, expectedHref] of requiredHeaderLinks) {
      const link = page.getByRole("link", { name }).first();
      await expect(link, `${String(name)} should be visible on the public header.`).toBeVisible();
      await expect(link).toHaveAttribute("href", expectedHref);
    }
  });

  test("demo tenant public header remains usable on mobile", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await gotoAndAssert(page, `/${demoTenantSlug}`);
    const menu = page.locator('summary[aria-label="Open primary navigation menu"]');
    await expect(menu).toBeVisible();
    await menu.click();
    await expect(page.getByRole("link", { name: /admissions/i }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: /ugc disclosures|disclosures/i }).first()).toBeVisible();
    await expectBasicAccessibility(page);
  });

  test("public skip link is keyboard reachable", async ({ page }) => {
    await gotoAndAssert(page, `/${demoTenantSlug}/notices`);
    await page.keyboard.press("Tab");
    const skipLink = page.getByRole("link", { name: /skip to main content/i });
    await expect(skipLink).toBeFocused();
    await expect(skipLink).toHaveAttribute("href", "#main-content");
  });

});
