import { expect, type Page } from "@playwright/test";

export async function expectBasicAccessibility(page: Page) {
  await expect(page.locator("body")).toBeVisible();
  await expect(page.locator("h1").first(), "Each smoke-tested page should expose one visible H1.").toBeVisible();

  const skipLinkCount = await page.locator('a[href="#main-content"]').count();
  if (skipLinkCount > 0) {
    await expect(page.locator("#main-content"), "Pages with a skip link should expose a main-content target.").toBeVisible();
  }

  const unnamedLinks = await page.locator("a").evaluateAll((links) =>
    links
      .map((link, index) => ({ index, text: link.textContent?.trim() || link.getAttribute("aria-label") || "" }))
      .filter((item) => !item.text),
  );
  expect(unnamedLinks, "All links should have visible text or an aria-label.").toEqual([]);

  const unnamedButtons = await page.locator("button").evaluateAll((buttons) =>
    buttons
      .map((button, index) => ({ index, text: button.textContent?.trim() || button.getAttribute("aria-label") || "" }))
      .filter((item) => !item.text),
  );
  expect(unnamedButtons, "All buttons should have visible text or an aria-label.").toEqual([]);

  const missingAltImages = await page.locator("img").evaluateAll((images) =>
    images
      .map((image, index) => ({ index, src: image.getAttribute("src") || "", alt: image.getAttribute("alt") }))
      .filter((image) => image.alt === null),
  );
  expect(missingAltImages, "Images should use alt text; decorative images should use alt=\"\".").toEqual([]);

  const unlabeledInputs = await page.locator("input, select, textarea").evaluateAll((fields) =>
    fields
      .map((field, index) => {
        const id = field.getAttribute("id");
        const ariaLabel = field.getAttribute("aria-label");
        const ariaLabelledBy = field.getAttribute("aria-labelledby");
        const placeholder = field.getAttribute("placeholder");
        const label = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`)?.textContent?.trim() : "";
        return { index, label: label || ariaLabel || ariaLabelledBy || placeholder || "" };
      })
      .filter((field) => !field.label),
  );
  expect(unlabeledInputs, "Form controls should be labelled or at least expose a placeholder during smoke checks.").toEqual([]);
}
