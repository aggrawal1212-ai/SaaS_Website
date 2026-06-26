#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const webRoot = process.cwd();
const failures = [];
const notes = [];

function findRepoRoot(startDir) {
  const candidates = [
    startDir,
    path.resolve(startDir, ".."),
    path.resolve(startDir, "../.."),
    path.resolve(startDir, "../../.."),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(path.join(candidate, "docker-compose.yml")) && fs.existsSync(path.join(candidate, "apps", "web", "package.json"))) {
      return candidate;
    }
  }
  return null;
}

const repoRoot = findRepoRoot(webRoot);

function readFrom(baseDir, relativePath, { required = true } = {}) {
  const absolute = path.join(baseDir, relativePath);
  if (!fs.existsSync(absolute)) {
    if (required) failures.push(`Missing required file: ${relativePath}`);
    return "";
  }
  return fs.readFileSync(absolute, "utf8");
}

function requireRepoContains(relativePath, pattern, description) {
  if (!repoRoot) {
    notes.push(`Skipped repository-root check for ${relativePath}; running inside a web-only container image.`);
    return;
  }
  const content = readFrom(repoRoot, relativePath);
  if (content && !pattern.test(content)) {
    failures.push(`${relativePath} is missing ${description}.`);
  }
}

function requireWebContains(relativePath, pattern, description) {
  const content = readFrom(webRoot, relativePath);
  if (content && !pattern.test(content)) {
    failures.push(`${relativePath} is missing ${description}.`);
  }
}

function requireScript(name, pattern) {
  const packageJsonPath = path.join(webRoot, "package.json");
  const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, "utf8"));
  const script = packageJson.scripts?.[name] || "";
  if (!script) {
    failures.push(`package.json is missing script ${name}.`);
    return;
  }
  if (pattern && !pattern.test(script)) {
    failures.push(`package.json script ${name} does not include expected checks.`);
  }
}

requireRepoContains(
  "apps/api/apps/core/management/commands/seed_local_acceptance.py",
  /platform-admin@example\.com[\s\S]*demo-admin@example\.com[\s\S]*Demo@12345/,
  "deterministic platform and tenant-admin local acceptance credentials",
);
requireRepoContains(
  "docker-compose.yml",
  /E2E_ADMIN_EMAIL:[\s\S]*platform-admin@example\.com[\s\S]*E2E_TENANT_ADMIN_EMAIL:[\s\S]*demo-admin@example\.com/,
  "default E2E credentials for the web container",
);
requireRepoContains(
  "LOCAL_POWERSHELL_COMMANDS.md",
  /seed_local_acceptance[\s\S]*e2e:local-acceptance/,
  "local acceptance seed and final E2E command sequence",
);
requireWebContains(
  "e2e/helpers/navigation.ts",
  /demo-admin@example\.com[\s\S]*Demo@12345/,
  "safe local tenant-admin E2E defaults",
);

requireScript("audit:local-acceptance", /audit-local-acceptance-readiness\.mjs/);
requireScript("e2e:local-acceptance", /audit:working-copy[\s\S]*audit:local-acceptance[\s\S]*e2e:content-manager/);

if (failures.length) {
  console.error("Local acceptance readiness audit failed:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

for (const note of notes) console.log(`Note: ${note}`);
console.log("Local acceptance readiness audit passed.");
