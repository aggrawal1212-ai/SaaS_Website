#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const specPath = path.join(root, "e2e", "content-manager-dashboard.smoke.spec.ts");
const packagePath = path.join(root, "package.json");
const helperPath = path.join(root, "e2e", "helpers", "navigation.ts");

const requiredRoutes = [
  "/dashboard/website",
  "/dashboard/website/branding",
  "/dashboard/website/homepage",
  "/dashboard/website/homepage/sections",
  "/dashboard/website/pages",
  "/dashboard/website/navigation",
  "/dashboard/public-content",
  "/dashboard/documents",
  "/dashboard/gallery",
  "/dashboard/disclosures",
  "/dashboard/admissions",
];

const failures = [];

if (!fs.existsSync(specPath)) {
  failures.push("Missing content manager dashboard smoke spec.");
} else {
  const spec = fs.readFileSync(specPath, "utf8");
  for (const route of requiredRoutes) {
    if (!spec.includes(route)) failures.push(`content-manager-dashboard.smoke.spec.ts missing route: ${route}`);
  }
  for (const token of [
    "loginAsTenantAdminIfProvided",
    "expectBasicAccessibility",
    "not.toContainText(deniedCopy)",
    "not.toContainText(implementationCopy)",
  ]) {
    if (!spec.includes(token)) failures.push(`content-manager-dashboard.smoke.spec.ts missing token: ${token}`);
  }
}

const pkg = JSON.parse(fs.readFileSync(packagePath, "utf8"));
for (const scriptName of ["e2e:content-manager", "e2e:local-acceptance", "audit:content-manager-e2e"]){
  if (!pkg.scripts?.[scriptName]) failures.push(`package.json missing script: ${scriptName}`);
}

const helper = fs.readFileSync(helperPath, "utf8");
for (const token of ["E2E_TENANT_ADMIN_EMAIL", "E2E_TENANT_ADMIN_PASSWORD", "loginAsTenantAdminIfProvided", "loginWithCredentials"]){
  if (!helper.includes(token)) failures.push(`navigation helper missing token: ${token}`);
}

if (failures.length) {
  console.error("Content manager E2E audit failed:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

console.log("Content manager E2E audit passed.");
