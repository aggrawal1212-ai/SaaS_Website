import { expect, type Page } from "@playwright/test";

export const demoTenantSlug = process.env.E2E_PUBLIC_TENANT_SLUG || "demo";
export const adminEmail = process.env.E2E_ADMIN_EMAIL || "platform-admin@example.com";
export const adminPassword = process.env.E2E_ADMIN_PASSWORD || "Demo@12345";
export const tenantAdminEmail = process.env.E2E_TENANT_ADMIN_EMAIL || "demo-admin@example.com";
export const tenantAdminPassword = process.env.E2E_TENANT_ADMIN_PASSWORD || "Demo@12345";

export function sampleInstitutionTypeTenantSlugs(): string[] {
  const configured = process.env.E2E_SAMPLE_TENANT_SLUGS || "";
  const slugs = configured
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  if (slugs.length > 0) return slugs;
  return [
    "sample-research-institute",
    "sample-central-university",
    "sample-state-university",
    "sample-affiliating-university",
    "sample-non-affiliating-university",
    "sample-deemed-university",
    "sample-government-college",
    "sample-autonomous-college",
    "sample-private-college",
  ];
}

function assertSuccessStatus(status: number, path: string) {
  expect(status, `${path} should return HTTP 2xx/3xx, not 4xx/5xx.`).toBeGreaterThanOrEqual(200);
  expect(status, `${path} should return HTTP 2xx/3xx, not 4xx/5xx.`).toBeLessThan(400);
}

export async function gotoAndAssert(page: Page, path: string, titlePattern?: RegExp) {
  const response = await page.goto(path, { waitUntil: "domcontentloaded" });
  expect(response, `${path} should return an HTTP response.`).not.toBeNull();
  assertSuccessStatus(response!.status(), path);
  await expect(page.locator("body")).toBeVisible();
  if (titlePattern) {
    await expect(page).toHaveTitle(titlePattern);
  }
}

export async function requestAndAssert(
  page: Page,
  path: string,
  expectedContent?: RegExp,
) {
  const response = await page.request.get(path);
  assertSuccessStatus(response.status(), path);
  if (expectedContent) {
    await expect(await response.text(), `${path} should include expected public content.`).toMatch(expectedContent);
  }
}

export async function loginWithCredentials(page: Page, email: string, password: string) {
  if (!email || !password) return false;
  await gotoAndAssert(page, "/auth/login");
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/password/i).fill(password);
  await page.getByRole("button", { name: /login|sign in/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: /dashboard|welcome/i }).first()).toBeVisible();
  return true;
}

export async function loginIfCredentialsProvided(page: Page) {
  return loginWithCredentials(page, adminEmail, adminPassword);
}

export async function loginAsTenantAdminIfProvided(page: Page) {
  return loginWithCredentials(page, tenantAdminEmail, tenantAdminPassword);
}
