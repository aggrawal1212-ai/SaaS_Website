#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const srcRoot = path.join(root, "src", "app");

const forbidden = [
  "progress",
  "checklist",
  "setup status",
  "readiness",
  "handoff",
  "score",
  "blocker",
  "recommended fix",
  "local testing",
  "docker",
  "django",
  "sample marker",
  "generated record",
  "what is done",
  "what is remaining",
];

const internalPathParts = [
  "/dashboard/platform/pilot-readiness/",
  "/dashboard/platform/pilot-walkthrough/",
  "/dashboard/platform/pilot-feedback/",
  "/dashboard/platform/security/",
  "/dashboard/platform/support/",
  "/dashboard/platform/billing/",
  "/dashboard/website/launch/",
  "/dashboard/website/review/",
  "/dashboard/observability/",
  "/dashboard/audit/",
];

const outOfScopeFutureClients = [
  "/dashboard/admissions/admissions-readiness-client.tsx",
  "/dashboard/exams/exams-readiness-client.tsx",
  "/dashboard/payments/payment-readiness-client.tsx",
];

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return walk(full);
    return /\.(tsx|ts)$/.test(entry.name) ? [full] : [];
  });
}

function normalize(file) {
  return file.replaceAll(path.sep, "/").replace(root.replaceAll(path.sep, "/"), "");
}

function isAllowedInternal(rel) {
  return internalPathParts.some((part) => rel.includes(part)) || outOfScopeFutureClients.some((part) => rel.endsWith(part));
}

function visibleSnippets(text) {
  const snippets = [];
  const lines = text.split(/\r?\n/);
  lines.forEach((line, index) => {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("import ") || trimmed.startsWith("export type ") || trimmed.startsWith("type ") || trimmed.startsWith("interface ")) return;

    for (const match of trimmed.matchAll(/(["'`])([^"'`]*?[A-Za-z][^"'`]*?)\1/g)) {
      const value = match[2].trim();
      if (value && !value.startsWith("/") && !value.includes("../") && !value.includes("./")) snippets.push({ line: index + 1, value });
    }

    for (const match of trimmed.matchAll(/>([^<>{}][^<>{}]*)</g)) {
      const value = match[1].trim();
      if (value) snippets.push({ line: index + 1, value });
    }
  });
  return snippets;
}

const violations = [];
for (const file of walk(srcRoot)) {
  const rel = normalize(file);
  if (isAllowedInternal(rel)) continue;
  const text = fs.readFileSync(file, "utf8");
  for (const snippet of visibleSnippets(text)) {
    const lower = snippet.value.toLowerCase();
    const terms = forbidden.filter((term) => lower.includes(term));
    if (terms.length) violations.push({ rel, line: snippet.line, terms, value: snippet.value });
  }
}

if (violations.length) {
  console.error("Working-page copy audit failed. Move diagnostic/progress/dev copy to an internal page or docs.");
  for (const item of violations.slice(0, 80)) {
    console.error(`${item.rel}:${item.line}: [${item.terms.join(", ")}] ${item.value}`);
  }
  if (violations.length > 80) console.error(`...and ${violations.length - 80} more.`);
  process.exit(1);
}

console.log("Working-page copy audit passed.");
