#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const requiredFiles = [
  "src/components/EditorFeedback.tsx",
  "src/app/dashboard/website/branding/branding-designer-client.tsx",
  "src/app/dashboard/website/pages/structured-pages-client.tsx",
  "src/app/dashboard/website/navigation/navigation-footer-client.tsx",
];

const checks = [
  {
    file: "src/app/dashboard/website/branding/branding-designer-client.tsx",
    tokens: ["validateBrandingForm", "EditorValidationSummary", "FieldError", "looksLikeEmail", "looksLikeHexColor"],
  },
  {
    file: "src/app/dashboard/website/pages/structured-pages-client.tsx",
    tokens: ["validatePageForm", "EditorValidationSummary", "FieldError", "confirmEditorAction", "looksLikeSlug"],
  },
  {
    file: "src/app/dashboard/website/navigation/navigation-footer-client.tsx",
    tokens: ["confirmEditorAction", "confirmMessage", "EditorAlert"],
  },
];

const failures = [];
for (const relPath of requiredFiles) {
  if (!fs.existsSync(path.join(root, relPath))) failures.push(`Missing expected editor file: ${relPath}`);
}
for (const check of checks) {
  const abs = path.join(root, check.file);
  const text = fs.existsSync(abs) ? fs.readFileSync(abs, "utf8") : "";
  for (const token of check.tokens) {
    if (!text.includes(token)) failures.push(`${check.file} is missing editor-completion token: ${token}`);
  }
}

if (failures.length) {
  console.error("Editor completion audit failed:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}
console.log("Editor completion audit passed.");
