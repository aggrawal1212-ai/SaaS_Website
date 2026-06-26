#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const dashboardRoot = path.join(root, "src", "app", "dashboard");

const allowedUnguarded = new Set([
  "page.tsx", // DashboardClient handles both platform and tenant contexts.
]);

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return walk(full);
    return entry.name === "page.tsx" ? [full] : [];
  });
}

function normalize(file) {
  return path.relative(dashboardRoot, file).replaceAll(path.sep, "/");
}

const violations = [];
for (const file of walk(dashboardRoot)) {
  const rel = normalize(file);
  if (allowedUnguarded.has(rel)) continue;
  const text = fs.readFileSync(file, "utf8");
  const expectedMode = rel.startsWith("platform/") ? "platform" : "tenant";
  if (!text.includes("RouteScopeGuard")) {
    violations.push(`${rel}: missing RouteScopeGuard`);
    continue;
  }
  if (!text.includes(`mode="${expectedMode}"`)) {
    violations.push(`${rel}: expected RouteScopeGuard mode=\"${expectedMode}\"`);
  }
}

if (violations.length) {
  console.error("Dashboard route-scope audit failed.");
  for (const item of violations) console.error(`- ${item}`);
  process.exit(1);
}

console.log("Dashboard route-scope audit passed.");
