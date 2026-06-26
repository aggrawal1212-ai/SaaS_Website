#!/usr/bin/env node
import fs from "node:fs";

const failures = [];

function read(path) {
  if (!fs.existsSync(path)) {
    failures.push(`Missing required file: ${path}`);
    return "";
  }
  return fs.readFileSync(path, "utf8");
}

const dockerfile = read("Dockerfile");
const dockerignore = read(".dockerignore");
const packageJson = JSON.parse(read("package.json") || "{}");
const playwrightConfig = read("playwright.config.ts");

function isLoopbackUrl(value) {
  if (!value) return false;
  try {
    const url = new URL(value);
    return ["127.0.0.1", "localhost", "0.0.0.0"].includes(url.hostname);
  } catch {
    return false;
  }
}

const runningInDocker = fs.existsSync("/.dockerenv") || process.env.E2E_DOCKER === "1";
if (runningInDocker && process.env.E2E_SKIP_WEB_SERVER && isLoopbackUrl(process.env.E2E_BASE_URL)) {
  failures.push("Docker Compose E2E must not use localhost/127.0.0.1 as E2E_BASE_URL when E2E_SKIP_WEB_SERVER=1; use E2E_DOCKER_BASE_URL or http://web:3000.");
}

if (!/FROM\s+mcr\.microsoft\.com\/playwright:v1\.51\.1-(?:noble|jammy)/.test(dockerfile)) {
  failures.push("Dockerfile must use the Playwright browser image matching package-lock Playwright 1.51.1.");
}
if (!/COPY\s+package\.json\s+package-lock\.json\s+\.\//.test(dockerfile)) {
  failures.push("Dockerfile must copy package-lock.json with package.json for deterministic npm ci installs.");
}
if (!/RUN\s+npm\s+ci/.test(dockerfile)) {
  failures.push("Dockerfile must run npm ci instead of npm install.");
}
if (!/--hostname[\s\S]*0\.0\.0\.0/.test(dockerfile)) {
  failures.push("Dockerfile dev command must bind Next.js to 0.0.0.0 for Docker networking.");
}
for (const ignoredPath of ["node_modules", ".next", "playwright-report", "test-results"]) {
  const pattern = new RegExp(`(^|\\n)${ignoredPath.replace(".", "\\.")}(\\n|$)`);
  if (!pattern.test(dockerignore)) failures.push(`.dockerignore must exclude ${ignoredPath}.`);
}
if (!packageJson.scripts?.["e2e:local-acceptance"]?.includes("audit:playwright-docker")) {
  failures.push("e2e:local-acceptance must run audit:playwright-docker before Playwright suites.");
}
if (!/E2E_DOCKER_BASE_URL/.test(playwrightConfig)) {
  failures.push("playwright.config.ts must support E2E_DOCKER_BASE_URL for Docker-internal Playwright runs.");
}
if (!/isLoopbackUrl/.test(playwrightConfig) || !/http:\/\/web:3000/.test(playwrightConfig)) {
  failures.push("playwright.config.ts must prevent Docker E2E runs from using localhost/127.0.0.1 when reusing the web service.");
}
if (!/skipWebServer/.test(playwrightConfig)) {
  failures.push("playwright.config.ts must respect E2E_SKIP_WEB_SERVER for Docker Compose E2E runs.");
}

if (failures.length) {
  console.error("Playwright Docker audit failed:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

console.log("Playwright Docker audit passed.");
