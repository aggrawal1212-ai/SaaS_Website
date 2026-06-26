import { expect, test } from "@playwright/test";
import { expectBasicAccessibility } from "./helpers/accessibility-smoke";
import { gotoAndAssert, requestAndAssert, sampleInstitutionTypeTenantSlugs } from "./helpers/navigation";

const sampleSlugs = sampleInstitutionTypeTenantSlugs();

function htmlRoutesFor(slug: string): string[] {
  return [
    `/${slug}`,
    `/${slug}/pages`,
    `/${slug}/pages/about`,
    `/${slug}/pages/academics`,
    `/${slug}/pages/admissions`,
    `/${slug}/pages/public-information-rti`,
    `/${slug}/pages/policies`,
    `/${slug}/pages/notices-circulars`,
    `/${slug}/pages/tenders-recruitment`,
    `/${slug}/pages/naac-nirf-aqar`,
    `/${slug}/admissions`,
    `/${slug}/notices`,
    `/${slug}/documents`,
    `/${slug}/gallery`,
    `/${slug}/contact`,
    `/${slug}/disclosures`,
    `/${slug}/search?q=admissions`,
    `/${slug}/search?q=admissions&source_type=invalid`,
  ];
}

const headerLinks = [
  [/home/i, (slug: string) => `/${slug}`],
  [/admissions/i, (slug: string) => `/${slug}/admissions`],
  [/ugc disclosures|disclosures/i, (slug: string) => `/${slug}/disclosures`],
  [/notices/i, (slug: string) => `/${slug}/notices`],
  [/documents/i, (slug: string) => `/${slug}/documents`],
  [/gallery/i, (slug: string) => `/${slug}/gallery`],
  [/contact/i, (slug: string) => `/${slug}/contact`],
] as const;

test.describe("institution-type sample website smoke", () => {
  test("sample-site slug list is configured", async () => {
    expect(sampleSlugs.length).toBeGreaterThanOrEqual(7);
  });

  for (const slug of sampleSlugs) {
    test(`${slug} public route set renders without hidden 404/500`, async ({ page }) => {
      for (const path of htmlRoutesFor(slug)) {
        await gotoAndAssert(page, path);
        await expect(page.locator("body")).toContainText(/admission|notice|document|gallery|contact|institution|college|university/i);
        await expectBasicAccessibility(page);
      }
      await requestAndAssert(page, `/${slug}/robots.txt`, /Sitemap:/i);
      await requestAndAssert(page, `/${slug}/sitemap.xml`, new RegExp(`/${slug}`));
    });

    test(`${slug} header keeps visitor links under the tenant slug`, async ({ page }) => {
      await gotoAndAssert(page, `/${slug}`);
      for (const [name, expectedHref] of headerLinks) {
        const link = page.getByRole("link", { name }).first();
        await expect(link, `${String(name)} should be visible for ${slug}.`).toBeVisible();
        await expect(link).toHaveAttribute("href", expectedHref(slug));
      }
    });
  }
});
