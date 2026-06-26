import { existsSync } from "node:fs";
import { defineConfig, devices } from "@playwright/test";

const ci = Boolean(process.env.CI);
const skipWebServer = Boolean(process.env.E2E_SKIP_WEB_SERVER);
const runningInDocker = existsSync("/.dockerenv") || process.env.E2E_DOCKER === "1";

function isLoopbackUrl(value: string | undefined): boolean {
  if (!value) return false;
  try {
    const url = new URL(value);
    return ["127.0.0.1", "localhost", "0.0.0.0"].includes(url.hostname);
  } catch {
    return false;
  }
}

function resolveBaseUrl(): string {
  const dockerBaseUrl = process.env.E2E_DOCKER_BASE_URL || "http://web:3000";
  const configuredBaseUrl = process.env.E2E_BASE_URL;

  if (runningInDocker && skipWebServer) {
    if (!configuredBaseUrl || isLoopbackUrl(configuredBaseUrl)) {
      return dockerBaseUrl;
    }
    return configuredBaseUrl;
  }

  return configuredBaseUrl || "http://127.0.0.1:3000";
}

const baseURL = resolveBaseUrl();
const webServerCommand = process.env.E2E_WEB_SERVER_COMMAND || "sh -c \"rm -rf .next/dev && npm run dev -- --hostname 0.0.0.0\"";

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: { timeout: 7_500 },
  fullyParallel: true,
  forbidOnly: ci,
  retries: ci ? 1 : 0,
  workers: ci ? 2 : undefined,
  outputDir: "test-results",
  reporter: ci ? [["list"], ["html", { outputFolder: "playwright-report", open: "never" }], ["junit", { outputFile: "test-results/results.xml" }]] : [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    navigationTimeout: 20_000,
  },
  projects: [
    {
      name: "chromium-desktop",
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "mobile-chrome",
      use: { ...devices["Pixel 5"] },
    },
  ],
  webServer: skipWebServer
    ? undefined
    : {
        command: webServerCommand,
        url: baseURL,
        reuseExistingServer: !ci,
        timeout: 120_000,
      },
});
