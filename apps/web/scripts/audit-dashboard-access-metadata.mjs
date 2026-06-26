#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const dashboardRoot = path.join(root, "src", "app", "dashboard");
const accessFile = path.join(root, "src", "lib", "dashboard-access.ts");
const productUxFile = path.join(root, "src", "lib", "product-ux.ts");

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return walk(full);
    return entry.name === "page.tsx" ? [full] : [];
  });
}

function routeFromPage(file) {
  const rel = path.relative(dashboardRoot, file).replaceAll(path.sep, "/");
  if (rel === "page.tsx") return "/dashboard";
  return `/dashboard/${rel.replace(/\/page\.tsx$/, "")}`;
}

const accessText = fs.readFileSync(accessFile, "utf8");
const routePrefixes = [...accessText.matchAll(/prefix:\s*"(\/dashboard[^"]*)"/g)].map((match) => match[1]);
const violations = [];

for (const file of walk(dashboardRoot)) {
  const route = routeFromPage(file);
  if (route === "/dashboard" || route.startsWith("/dashboard/platform")) continue;
  const matched = routePrefixes.some((prefix) => route === prefix || route.startsWith(`${prefix}/`));
  if (!matched) violations.push(`${route}: missing DASHBOARD_ROUTE_RULES prefix`);
}

const productText = fs.readFileSync(productUxFile, "utf8");
const dashboardAreaBlocks = productText.split("export const DASHBOARD_AREAS")[1]?.split("export const ADVANCED_DASHBOARD_AREAS")[0] ?? "";
const dashboardAreaKeys = [...dashboardAreaBlocks.matchAll(/key:\s*"([^"]+)"/g)].map((match) => match[1]);
for (const key of dashboardAreaKeys) {
  const start = dashboardAreaBlocks.indexOf(`key: "${key}"`);
  const next = dashboardAreaBlocks.indexOf("\n  {", start + 1);
  const block = dashboardAreaBlocks.slice(start, next === -1 ? undefined : next);
  if (!/requiredAnyPermissions|requiredAllPermissions|requiredFeatureSurfaces/.test(block)) {
    violations.push(`DASHBOARD_AREAS.${key}: missing permission or feature-surface metadata`);
  }
}

if (violations.length) {
  console.error("Dashboard access metadata audit failed.");
  for (const item of violations) console.error(`- ${item}`);
  process.exit(1);
}

console.log("Dashboard access metadata audit passed.");
