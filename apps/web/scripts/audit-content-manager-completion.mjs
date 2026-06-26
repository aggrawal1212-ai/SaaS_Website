#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const checks = [
  {
    file: "src/app/dashboard/public-content/public-content-client.tsx",
    tokens: ["validatePageForm", "validateNoticeForm", "validateContactForm", "EditorValidationSummary", "FieldError", "confirmEditorAction"],
  },
  {
    file: "src/app/dashboard/gallery/gallery-management-client.tsx",
    tokens: ["validateAlbumForm", "validateImageForm", "EditorValidationSummary", "FieldError", "confirmEditorAction", "tenantSlug"],
  },
  {
    file: "src/app/dashboard/admissions/admissions-information-client.tsx",
    tokens: ["validateAdmissionsForm", "EditorValidationSummary", "FieldError", "confirmEditorAction", "looksLikeEmail"],
  },
  {
    file: "src/app/dashboard/disclosures/[itemId]/disclosure-detail-client.tsx",
    tokens: ["validateDraft", "EditorValidationSummary", "FieldError", "confirmEditorAction", "document_label"],
  },
  {
    file: "src/app/dashboard/documents/document-management-client.tsx",
    tokens: ["EditorAlert", "confirmEditorAction", "metadataTitle.length", "replacementReason.length"],
  },
  {
    file: "src/app/dashboard/website/homepage/sections/homepage-section-editor-client.tsx",
    tokens: ["validateSectionForm", "EditorValidationSummary", "FieldError", "confirmEditorAction", "No JSON editing"],
  },
];

const failures = [];
for (const check of checks) {
  const abs = path.join(root, check.file);
  if (!fs.existsSync(abs)) {
    failures.push(`Missing content manager file: ${check.file}`);
    continue;
  }
  const text = fs.readFileSync(abs, "utf8");
  for (const token of check.tokens) {
    if (!text.includes(token)) failures.push(`${check.file} missing token: ${token}`);
  }
}

if (failures.length) {
  console.error("Content manager completion audit failed:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

console.log("Content manager completion audit passed.");
