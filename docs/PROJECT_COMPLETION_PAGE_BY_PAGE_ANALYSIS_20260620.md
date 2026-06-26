# SaaS Website Builder — Detailed Page-by-Page Completion Analysis

Date: 2026-06-20  
Source analysed: `saas_website_source_20260620_l8_part15_final_public_smoke_handoff.zip`  
Current implementation phase started from this analysis: **L8 Part 16 — dashboard route-scope guard hardening**

## 1. Scope baseline used for this review

This review treats the product as a **SaaS Website Builder for Indian Higher Education Institutions (HEIs)**. The immediate completion target is a local-first, pilot-ready website-builder platform, not a full ERP.

In scope for completion:

- Platform superuser institution onboarding.
- Institution hierarchy/type selection.
- Platform-selected website-builder feature access.
- Unique access-code policy for institution administrators.
- Institution master-admin website setup.
- Editable sample website and blank/custom website start paths.
- Public website builder: branding, homepage, pages, navigation, footer, documents, gallery, notices, contact, disclosures and informational admissions.
- Scoped sub-admin creation and object-scope enforcement.
- Local validation scripts and browser smoke coverage.

Out of current completion scope:

- Full admissions ERP or applicant workflow.
- Exam management ERP.
- Payment gateway production flow.
- Student/faculty ERP.
- LMS, hostel, library transaction, placement, alumni, grievance and inventory workflows.
- Production deployment/provider work unless explicitly resumed.

## 2. Executive conclusion

The project is substantially built as a local-first HEI website-builder. The strongest completed parts are platform onboarding, hierarchy feature selection, website setup, public rendering, sample sites, route-level public pages, sub-admin object-scope enforcement and public visual polish.

The project is not yet fully complete. The main remaining work is not large feature invention; it is **product completion hardening**:

1. Complete route/context protection consistently across all dashboard working pages.
2. Make dashboard navigation fully feature-aware and sub-admin-aware at the frontend level, not only backend-enforced.
3. Finish UX and validation gaps inside editor pages: stronger form validation, cleaner success/error states, delete confirmations, preview flows and empty states.
4. Separate or hide out-of-scope future ERP/payment/admission-workflow surfaces so they do not confuse the local website-builder product.
5. Run full Docker acceptance and browser walkthrough on Windows local environment.
6. Fix only real failures observed in the local run.

## 3. Source-level checks performed in this analysis

Performed in sandbox:

- ZIP opened and inspected.
- Frontend route inventory generated from `apps/web/src/app/**/page.tsx`.
- Dashboard route guard coverage inspected.
- Backend apps, URL modules, tests and management commands inspected.
- Existing working-page copy audit reviewed.
- Phase 16 patch added and validated:
  - dashboard route-scope audit passes;
  - working-page copy audit passes;
  - frontend TS/TSX files parse successfully;
  - backend Python files compile successfully.

Not performed in sandbox:

- Docker Compose execution.
- Django database migrations/tests against PostgreSQL.
- Full `npm run typecheck` with installed project dependencies.
- Playwright browser execution.

Those require the user's local Docker/Windows environment.

## 4. Frontend route inventory and completion status

Legend:

- **Complete**: implemented and aligned with current website-builder scope.
- **Near complete**: usable, but needs final local validation or minor hardening.
- **Partial**: real implementation exists, but important completion work remains.
- **Internal**: intentionally diagnostic/platform/internal.
- **Future/out of scope**: present as scaffold or explicit future module; should not be treated as part of the current website-builder completion.
- **Needs guard**: page existed without a top-level tenant/platform route-context wrapper before Phase 16.
- **Guarded in Phase 16**: fixed in the first implementation patch created from this report.

### 4.1 Public and marketing pages

| Route | Status | Assessment | Remaining work |
|---|---:|---|---|
| `/` | Near complete | Public SaaS landing page exists and is visually polished. It explains the website-builder product and links to activation/login. | Final copy review for pricing/pilot wording before real presentation. |
| `/activation-request` | Partial | Activation request form and status lookup exist. | Decide if self-service activation is enabled in local/pilot mode; improve platform review flow after request submission. |
| `/auth/login` | Near complete | Clean login, access code support and OTP field exist. | Local test all user types: platform superuser, institution admin, sub-admin, invalid access code. |
| `/auth/forgot-password` | Near complete | Password reset request page exists. | Local email backend behavior must be confirmed. |
| `/auth/reset-password` | Near complete | Reset confirmation page exists. | Test token flow from email link; add clearer expired-token copy if needed. |

### 4.2 Public institution website pages

| Route | Status | Assessment | Remaining work |
|---|---:|---|---|
| `/{tenantSlug}` | Complete / needs local visual review | Public homepage renderer is strong: header, hero, notices, quick actions, metrics, sections and fallback support exist. | Review real sample content in browser for all nine institution types. |
| `/{tenantSlug}/pages` | Complete | Public structured pages index exists with consistent page shell. | Browser test filtering and empty state. |
| `/{tenantSlug}/pages/{slug}` | Near complete | Structured detail renderer supports many HEI page types and fallback states. | Validate all generated blueprint page types; identify any weak renderer fields. |
| `/{tenantSlug}/notices` | Complete | Notice listing with filters/search-style presentation exists. | Confirm categories/status/date formatting with seeded sample data. |
| `/{tenantSlug}/documents` | Complete | Public documents listing exists. | Confirm public/private file flags and download URLs in local browser. |
| `/{tenantSlug}/gallery` | Complete | Gallery listing exists with responsive visual polish. | Confirm image fallback and album grouping with sample content. |
| `/{tenantSlug}/contact` | Complete | Contact page exists with institutional contact cards. | Confirm emails/phones/address rendering for all sample types. |
| `/{tenantSlug}/disclosures` | Complete when Accreditation feature is enabled | Public UGC/disclosure listing exists. | Feature visibility should be validated for tenants without Accreditation selected. |
| `/{tenantSlug}/disclosures/{code}` | Near complete | Public disclosure detail exists with evidence/document presentation and empty-state polish. | Confirm freshness/status labels with real disclosure records. |
| `/{tenantSlug}/admissions` | Complete for informational admissions only | Public admissions information page exists. It does not implement applicant workflow. | Confirm hiding/availability when Admissions feature is disabled; check brochure/notice links. |
| `/{tenantSlug}/search` | Near complete | Public search page exists. | Validate indexing coverage: pages, notices, documents, disclosures and contacts. |
| `/{tenantSlug}/robots.txt` | Complete | Tenant SEO file route exists. | Validate generated host/sitemap URLs locally and before production. |
| `/{tenantSlug}/sitemap.xml` | Complete | Tenant sitemap route exists. | Confirm route includes pages, notices/disclosures as intended. |
| global `not-found.tsx` | Complete | Clean public 404 fallback exists. | Browser smoke already targeted in final public smoke. |

### 4.3 Main dashboard and institution working pages

| Route | Status | Assessment | Remaining work |
|---|---:|---|---|
| `/dashboard` | Near complete | Clean action-first dashboard for platform or institution context. | Needs feature-aware and sub-admin-aware tile filtering. |
| `/dashboard/welcome` | Near complete | First-login welcome exists. | Validate real onboarding handoff flow and remove any remaining nonessential internal language if observed. |
| `/dashboard/website` | Near complete; guarded in Phase 16 | Website builder workspace exists. | Feature-aware display and editor-entry validation still needed. |
| `/dashboard/website/setup` | Complete | Start Website wizard exists, including sample-vs-blank choice. | Test all nine institution subtypes locally after seed. |
| `/dashboard/website/branding` | Near complete; guarded in Phase 16 | Branding editor exists with media picker and visual configuration. | Confirm logo/favicon upload and preview with public header. |
| `/dashboard/website/homepage` | Near complete; guarded in Phase 16 | Homepage preview exists. | Confirm preview reflects section edits and public rendering. |
| `/dashboard/website/homepage/sections` | Near complete; guarded in Phase 16 | Homepage section editor exists. | Improve validation for section-specific fields and reordering edge cases if found. |
| `/dashboard/website/pages` | Near complete; guarded in Phase 16 | Structured page builder exists with preview/readiness/workflow concepts. | Biggest editor-hardening target: page-type field validation, draft/publish UX and unsupported-field fallback review. |
| `/dashboard/website/navigation` | Near complete; guarded in Phase 16 | Navigation/footer/quick-link editor exists. | Validate broken-link prevention and ordering after many links. |
| `/dashboard/website/blocks` | Partial; guarded in Phase 16 | Reusable blocks exist. | Decide whether reusable blocks are required for local completion or should remain advanced-only. |
| `/dashboard/website/features` | Internal/advanced; guarded in Phase 16 | Feature catalog/admin visibility exists. | Keep as advanced; do not expose to ordinary editors. |
| `/dashboard/website/review` | Internal/advanced; guarded in Phase 16 | Review/readiness area exists. | Keep as internal advanced page; avoid making this a public progress panel. |
| `/dashboard/website/launch` | Internal/advanced; guarded in Phase 16 | Launch centre exists. | Needs local browser validation; production launch parts remain out of scope. |
| `/dashboard/public-content` | Near complete; guarded in Phase 16 | Notices/events/page snippets/contact entries management exists. | Validate event/public-page relationship and public exposure behavior. |
| `/dashboard/documents` | Near complete; guarded in Phase 16 | Document/media file manager exists. | Local upload/download/replace lifecycle testing required. |
| `/dashboard/media` | Near complete | Media dashboard exists and was already guarded. | Confirm relationship with `/dashboard/documents` is clear; reduce duplication if confusing. |
| `/dashboard/gallery` | Near complete; guarded in Phase 16 | Gallery manager exists. | Validate upload + public album display. |
| `/dashboard/disclosures` | Near complete; guarded in Phase 16 | Disclosure manager exists. | Validate workflow: draft, attach documents, submit, approve, publish. |
| `/dashboard/disclosures/{itemId}` | Near complete; guarded in Phase 16 | Disclosure item detail exists. | Validate page-scoped sub-admin restrictions and evidence lifecycle. |
| `/dashboard/admissions` | Complete for informational admissions | Admissions information editor exists and is correctly not a full admission ERP. | Ensure the old admissions ERP readiness page remains hidden/out-of-scope. |
| `/dashboard/academics` | Partial; guarded in Phase 16 | Academic master data editor exists for public website directory/program data. | Needed for better public pages, but it must stay as public-directory data, not ERP. |
| `/dashboard/master-data` | Partial; guarded in Phase 16 | Configurable import/schema support exists. | Validate sample XLSX/CSV import/export locally. |
| `/dashboard/master-data/imports` | Partial; guarded in Phase 16 | Import history exists. | Validate failed import error report and rollback. |
| `/dashboard/master-data/imports/{batchId}` | Partial; guarded in Phase 16 | Import batch detail exists. | Validate with real failed/successful batch examples. |
| `/dashboard/users` | Near complete; guarded in Phase 16 | Full user/role management exists. | For local website-builder completion, prefer sub-admin page and keep this advanced. |
| `/dashboard/users/sub-admins` | Near complete; guarded in Phase 16 | Scoped sub-admin access UI exists and backend object-scope enforcement is implemented. | Needs UI filtering by logged-in user's own scope; validate with real sub-admin login. |
| `/dashboard/audit` | Near complete; guarded in Phase 16 | Activity log exists. | Validate audit entries for all important content operations. |
| `/dashboard/notifications` | Partial; guarded in Phase 16 | Notification centre exists. | Keep limited to communication/public notice hooks; no bulk messaging workflow yet. |
| `/dashboard/workflow` | Partial/advanced; guarded in Phase 16 | Approval queue exists. | Decide if checker-maker workflow is required for local completion or advanced optional. |
| `/dashboard/compliance` | Partial/advanced; guarded in Phase 16 | Compliance review dashboard exists. | Useful but should remain advanced/internal unless Accreditation feature enabled. |
| `/dashboard/observability` | Internal/advanced; guarded in Phase 16 | Tenant health page exists. | Keep advanced; not ordinary editor page. |
| `/dashboard/observability/analytics` | Internal/advanced; guarded in Phase 16 | Public analytics page exists. | Needs real analytics data after local browsing. |
| `/dashboard/site-settings` | Partial/advanced; guarded in Phase 16 | Domain/theme/navigation settings exist. | Domain verification/production fields must not block local completion. |
| `/dashboard/modules` | Internal/advanced | Tenant module configuration exists with local scope warnings. | Keep hidden from institution admins except platform/support use. |
| `/dashboard/exams` | Future/out of scope | Explicit future module notice exists. | Do not implement until website-builder completion is done. |
| `/dashboard/payments` | Future/out of scope | Explicit future module notice exists. | Do not implement production payments now. |

### 4.4 Platform/internal pages

| Route | Status | Assessment | Remaining work |
|---|---:|---|---|
| `/dashboard/platform/tenants` | Near complete | Platform onboarding, hierarchy, feature selection and access-code policy exist. | Highest priority local walkthrough page after guard hardening. |
| `/dashboard/platform/pilot-readiness` | Internal | Local readiness report page exists. | Use for developer/admin review only. |
| `/dashboard/platform/pilot-walkthrough` | Internal; guarded in Phase 16 | Demo walkthrough page exists. | Should remain platform-only. |
| `/dashboard/platform/pilot-feedback` | Internal | Pilot feedback package exists. | Browser-local only; no backend persistence unless needed later. |
| `/dashboard/platform/support` | Production/platform scaffold | Support operations exists. | Keep internal; not required for local website-builder completion. |
| `/dashboard/platform/billing` | Production/platform scaffold | Billing operations exists. | Keep internal; production billing later. |
| `/dashboard/platform/security` | Production/platform scaffold | Security/privacy dashboard exists. | Keep internal; production hardening later. |

## 5. Backend module completion status

| Backend app | Status | Assessment | Remaining work |
|---|---:|---|---|
| `accounts` | Near complete | Custom user, JWT auth, password reset, invitations, 2FA backend, sub-admin profiles and access code login support exist. | Add/verify frontend account-security UI later; fully test access-code cases. |
| `tenants` | Near complete | Tenant creation, onboarding profile, institution type, activation requests, domains and settings exist. | Complete local walkthrough; defer production domain workflow. |
| `modules` | Near complete | Feature catalog, hierarchy profile, tenant module summary and out-of-scope blocking exist. | Frontend dashboard needs stronger feature-aware filtering. |
| `website_config` | Strong / near complete | Website config, presets, setup wizard, homepage sections, structured pages, review/readiness and sample site generation exist. | Finish editor-hardening and local browser validation. |
| `public_site` | Strong / near complete | Public homepage/pages/notices/documents/gallery/contact/disclosures rendering and SEO routes exist. | Validate every sample tenant route after local seed. |
| `documents` | Strong but broad | Uploads, categories, direct upload scaffolding, derivatives, jobs, lifecycle and provider logic exist. | For local completion, test simple upload/download/replace; defer provider operations. |
| `disclosures` | Strong but complex | Compliance catalog, disclosure items, workflow, evidence and public disclosure routes exist. | Validate workflows and UI for normal institution staff. |
| `academics` / `people` / `committees` | Partial but useful | Department/program/profile/committee data can support public pages. | Keep public-directory scope clear; import/export must be tested. |
| `admissions` | Out-of-current-scope backend | Full admissions workflow backend exists. | Do not expose as active product now; current admissions must remain informational. |
| `payments` | Out-of-current-scope backend | Payment/billing scaffold exists. | Production gateway/contracts/webhooks deferred. |
| `exams` | Out-of-current-scope backend | Exam scaffold exists. | Deferred until website-builder is complete. |
| `audit` | Near complete | Audit logs and export exist. | Verify events for every important admin action. |
| `notifications` | Partial | Notification records and API exist. | Keep to public communication hooks; no bulk gateway now. |
| `observability` | Internal/advanced | Health/analytics/support operations exist. | Use after local public site browsing generates analytics. |
| `security` | Production scaffold | CSP/dependency/security closeout code exists. | Production hardening later. |
| `search` | Near complete | Public search service exists. | Validate indexing coverage with generated sample content. |

## 6. Major risks and gaps

### 6.1 Dashboard feature visibility gap

Backend has hierarchy-aware feature access and sub-admin object-scope enforcement, but the frontend dashboard still needs stronger feature-aware filtering. The dashboard should not show optional areas such as admissions/disclosures/communication surfaces when platform selection disables them. Sub-admins also need a tighter frontend menu based on assigned access, even though backend enforcement already protects data.

### 6.2 Route-context gap fixed in Phase 16

Before Phase 16, many dashboard routes relied on client/API failures rather than a common tenant/platform screen guard. Phase 16 wraps all ordinary dashboard pages with `RouteScopeGuard` and adds an audit script to prevent regression.

### 6.3 Editor completion gap

The core website pages are implemented, but several editors still need final completion review:

- strong field validation;
- confirmation before destructive actions;
- consistent save/publish messages;
- clearer draft/review/publish state transitions;
- better display of backend validation errors;
- local test with realistic sample records.

### 6.4 Out-of-scope scaffold risk

The codebase still contains production/future scaffold for payments, exams, admissions workflow, observability, billing and security. Some is useful later, but it should remain hidden/internal. The current completion path should not expand these features.

### 6.5 Local acceptance is still mandatory

The source-level checks are passing, but the final confidence level depends on actual local Docker execution with migrations, seeds, API checks, TypeScript typecheck and Playwright browser tests.

## 7. Recommended completion order

1. Route and page-access hardening. **Started in Phase 16.**
2. Feature-aware dashboard and sub-admin-aware navigation.
3. Core website editor hardening: pages, homepage, navigation, branding, documents, gallery, notices, disclosures and admissions information.
4. Public site route validation for all nine sample institution types.
5. Local full acceptance and browser walkthrough.
6. Patch only observed failures.
7. Prepare pilot/demo package.
8. Only then revisit production/deployment/provider work.

