# Future Production SaaS Plan: Multi-Tenant University Website Builder

**Project:** SaaS Website Builder for Higher Education Institutions  
**Purpose:** Convert the current local-first MVP into a secure, scalable, production SaaS platform that can serve multiple universities/colleges, each with its own configurable public website, master admin, sub-admins, media library, compliance disclosures, and launch workflow.



---

# Actual Source Audit and Progress Update — 2026-06-14

Source audited: `saas_website_source_20260614_120558.zip`

This section corrects and updates the production plan based on the latest uploaded source, not assumptions from earlier chats. The source currently contains production work through P4 Part 8 before this response, and this response adds P4 Part 9.

## A. Baseline Validation from Latest Source

Validated successfully before further coding:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Observed baseline before P4 Part 9:

```text
P4 import/export checks: 35 tests OK
P2 tenant hardening checks: 33 tests OK
P3 authentication and RBAC checks: 71 tests OK
```

Observed validation after P4 Part 9:

```text
P4 import/export checks: 38 tests OK
P2 tenant hardening checks: 33 tests OK
P3 authentication and RBAC checks: 71 tests OK
```

The latest source includes the expected P4 files for document/disclosure import, import lifecycle, import retention cleanup, P2/P3/P4 validation scripts, and current P3 migrations.

## B. Completion Status by Production Phase

| Phase | Current status | Completion estimate | Notes |
|---|---:|---:|---|
| P0 — Baseline audit | Completed for local-first productionization | 100% for current scope | Audit command, inventories/scripts/tests are present. |
| P1 — Product UX terminology | Completed for current dashboard scope | 90–95% | More UX copy cleanup may still appear during later feature work. |
| P2 — Tenant isolation hardening | Substantially completed | 80–85% | API direct-ID tests pass. Cloud storage isolation and signed private URLs remain P7/P10 work. |
| P3 — Auth/RBAC/sub-admin enforcement | Completed to acceptable local-first state | 80–85% | Password reset, invitation, email verification, session revocation, suspend/restore, 2FA scaffold, and object-permission closeout are present. 2FA secret encryption remains P10. |
| P4 — Import/export productionization | Functionally near-complete for current model set after P4 Part 9 | 85–90% | XLSX preview/import/export, documents/disclosures, rollback, UI wizard, retention cleanup, page inventory export, and audit export are implemented. Dedicated course/syllabus import remains blocked by missing Course/Syllabus models. |
| P5 — Public rendering/templates/search/accessibility | Not started beyond existing MVP/public-search foundation | 10–20% | Next major phase. Needs renderer audit, empty states, accessibility, route tests, and template hardening. |
| P6 — Compliance engine | Partially scaffolded | 20–30% | Disclosure workflow exists, but checklist ownership, due dates, review governance, compliance readiness, and public disclosure polish remain. |
| P7 — Media/document lifecycle | Partially scaffolded | 20–30% | Media manager and document categories exist. Cloud storage, malware scanning, image processing, document versioning, expiry/review governance remain. |
| P8 — Launch/domain/SEO | Partially scaffolded | 15–25% | Launch centre and tenant settings exist. Custom domain verification, SSL workflow, sitemap, robots, canonical SEO controls remain. |
| P9 — Observability/audit/analytics/support | Partially scaffolded | 15–25% | Audit log exists and now has XLSX export. Structured logs, metrics, tenant health, analytics, support console remain. |
| P10 — Security/privacy hardening | Early scaffold only | 10–15% | P2/P3 tests help, but ASVS mapping, CSP, rate limits, KMS/secrets, privacy workflows, backup restore, vulnerability scanning remain. |
| P11 — Deployment/CI/CD | Mostly remaining | 5–10% | Docker files exist, but production-grade CI/CD, staging/prod separation, managed DB/storage, backup restore and rollback are not complete. |
| P12 — Testing strategy | Partially implemented | 25–35% | Backend targeted tests are good. Frontend tests, E2E, accessibility, load, backup-restore and security tests remain. |
| P13 — Pricing/subscription/SaaS ops | Mostly remaining | 5–10% | Payments app exists, but subscription plan/limits/SaaS billing console remain product work. |
| P14 — Pilot onboarding | Not started | 0–5% | Requires production-like system and pilot institution workflow. |
| P15 — Production launch/continuous improvement | Not started | 0–5% | Depends on P5–P14. |

## C. What Has Been Completed Since the Older Production Plan

The attached plan originally listed native XLSX import/export as a must-have backlog item. That has now advanced significantly. Completed P4 slices now include:

1. XLSX master-data sample, preview, import, export.
2. Saved import-batch reports.
3. Row/sheet/column-level validation.
4. Programmes and fee structures import/export.
5. Committees/cells and facilities import/export.
6. Documents and disclosures import/export foundation.
7. Disclosure-document mapping with tenant ownership safeguards.
8. Import mutation logs, reconciliation summaries, JSON error reports.
9. Conservative rollback for created records.
10. Frontend import wizard and batch detail UI.
11. Import history filtering, pagination, grouped issues, rollback details.
12. Retention cleanup command and preview-batch deletion safeguards.
13. Page inventory export in the master-data workbook.
14. Tenant-scoped audit log XLSX export.

## D. Missing or Deferred Items Found in Completed/Partially Completed Phases

These should remain explicitly tracked so the project does not overstate completion:

### P2 deferred items

- True production media isolation still needs cloud object storage, private buckets, signed URLs, and storage policy tests.
- Database-level tenant constraints are partly present through unique constraints, but a full tenant-owned model constraint audit should be repeated before production.

### P3 deferred items

- TOTP 2FA is a scaffold. Production needs encrypted/KMS-backed secret storage.
- Refresh-token rotation/session hardening should be reviewed under P10 against the final deployment model.
- Rate limiting for auth endpoints remains P10 work.

### P4 deferred items

- Dedicated Course/Syllabus import/export is not implemented because the latest source has no separate Course/Syllabus domain model. Programmes are supported.
- Rollback safely deletes created records but does not revert updated records. This is intentional to avoid destructive/incorrect restoration.
- A dedicated generated-page review workflow is not yet present; generated pages can be inspected through normal page/admin flows and mutation logs.
- Frontend audit-log export action is not yet wired, though the backend export endpoint now exists.

### P5/P6/P7 boundary items

- Public disclosure pages exist in foundation form, but the compliance engine still needs ownership, due dates, readiness scoring, stale-document warnings, and stronger public presentation.
- Public templates need a systematic renderer and accessibility audit before claiming professional production readiness.
- Media/document lifecycle needs versioning, expiry/review dates, malware scanning, MIME hardening, and image processing.

## E. Corrected Immediate Roadmap

The next safe development path is:

1. Finish P4 closeout reporting and keep P4 known limitations documented.
2. Start P5 Part 1 with a public-rendering audit and route/template gap map.
3. Add public route tests and empty-state/accessibility hardening before heavy template redesign.
4. Then proceed into P5 specialized academic renderers.

Do not jump directly to deployment, billing, or production launch. The original plan correctly states the product is still not production SaaS until public rendering, compliance, media lifecycle, launch/domain/SEO, observability, security/privacy, CI/CD, and pilot validation are completed.


---

## 1. Product Direction

This product must remain focused. It is **not** an ERP, LMS, examination system, or student portal in its main form. It is a **multi-tenant university website configuration platform**.

The core user journey is:

1. Platform Super Admin creates a university tenant.
2. Super Admin creates the first Master Admin login for that institution.
3. Master Admin configures branding, homepage, menus, pages, media, disclosures, departments, faculty/staff profiles, and launch settings.
4. Master Admin creates Sub-admins and assigns them specific areas.
5. Sub-admins manage only the pages/modules assigned to them.
6. Master Admin reviews readiness and launches the public website.
7. The public website remains fast, accessible, searchable, compliant, and maintainable.

The production SaaS must make website-building simple for academics and non-technical administrators while giving enough power for technical users and developers.

---

## 2. Current Local MVP Baseline

The current local-first MVP already contains a strong foundation:

- Multi-tenant backend structure.
- Tenant onboarding foundation.
- Master Admin website setup wizard.
- Academic feature catalogue.
- Page builder with professional academic page types.
- Master-data CSV workflow.
- Department/faculty public rendering.
- Homepage preview/readiness.
- No-code homepage section editor.
- No-code navigation, footer, and quick-link builder.
- No-code branding designer.
- Media manager and asset picker integration.
- Sub-admin access workflow.
- Launch centre.
- Audit trail and activity dashboard.
- Local smoke tests and local MVP documentation.

This is sufficient for serious local manual testing and demonstration. It is not sufficient for production SaaS.

---

## 3. Production Principles

The production version must satisfy these principles.

### 3.1 Simplicity for academic users

Every common task must have a no-code flow. JSON must remain only as an advanced developer option.

The UI should use simple labels:

- Website Setup
- Branding
- Homepage
- Pages
- Departments and People
- Notices
- Media Library
- Menus and Footer
- Sub-admins
- Launch Centre
- Activity Log

Avoid internal terms such as tenant, schema, payload, JSON, endpoint, serializer, or object permission in user-facing screens.

### 3.2 Strong multi-tenancy

No university should be able to access another university’s data. Every query, upload, page, audit log, and media asset must be tenant-scoped.

### 3.3 Security by design

Security must be treated as a release gate, not a later patch.

### 3.4 Compliance by design

UGC public self-disclosure, website accessibility, privacy, auditability, and content lifecycle rules should be built into the product workflow.

### 3.5 Production operations

The platform must be observable, recoverable, backed up, monitored, and deployable with repeatable CI/CD.

---

## 4. External Compliance and Standards Baseline

Use these as engineering reference points:

1. **UGC Public Self-Disclosure:** Higher Education Institutions need a functional website with public information available without login barriers and with search/disclosure structure.  
   Reference: UGC public self-disclosure guidelines.

2. **GIGW 3.0:** Accessibility, usability, content lifecycle, security, and quality expectations for Indian government/public websites and apps.  
   Reference: Guidelines for Indian Government Websites and Apps 3.0.

3. **Digital Personal Data Protection Act, 2023:** Production SaaS must handle personal data with purpose limitation, consent/notice discipline, security safeguards, breach response, and deletion/retention discipline.  
   Reference: Digital Personal Data Protection Act, 2023.

4. **OWASP ASVS 5.0:** Use this as the structured application security verification checklist for authentication, session management, access control, validation, API protection, logging, file upload, and configuration.  
   Reference: OWASP Application Security Verification Standard 5.0.

---

## 5. Recommended Team Structure

Treat the project as a full team, even if implementation happens through a small group.

### 5.1 Product and domain team

**Product Owner / Domain Lead**
- Defines the HEI website-builder vision.
- Approves academic terminology.
- Reviews university-facing workflows.
- Decides which modules are core and which are optional.

**Academic Compliance Analyst**
- Maps UGC, NAAC, NIRF, AISHE, RTI, IQAC, anti-ragging, grievance, recruitment, tender, and disclosure requirements.
- Maintains compliance page templates.
- Reviews generated website readiness checks.

**UX Writer**
- Converts technical labels into academic-administration language.
- Creates help text, samples, and tooltips.

### 5.2 Engineering team

**Backend Lead**
- Django/DRF architecture.
- Multi-tenancy enforcement.
- RBAC and object permissions.
- API versioning.
- Background jobs.
- Data import/export.

**Frontend Lead**
- Next.js dashboard.
- No-code builders.
- Public website templates.
- Accessibility and responsive design.

**DevOps / Cloud Engineer**
- Production deployment.
- Database, storage, CDN, DNS.
- Monitoring, logging, backup, disaster recovery.
- CI/CD and environment management.

**Security Engineer**
- Threat modelling.
- Access-control review.
- OWASP ASVS mapping.
- File upload security.
- Secrets management.
- Penetration testing coordination.

**QA Engineer**
- Manual testing.
- Automated E2E tests.
- Regression checklist.
- Tenant isolation testing.
- Accessibility and browser testing.

### 5.3 Operations team

**Customer Onboarding Manager**
- Helps universities configure their first site.
- Prepares training videos and admin guides.

**Support Engineer**
- Handles bugs, password/reset issues, media upload issues, domain issues, and launch support.

---

## 6. Production Roadmap Overview

The roadmap is dependency-based, not calendar-based. Do not move to a later phase until the acceptance criteria of the current phase are passed.

---

# Phase P0: Baseline Freeze and Technical Audit

## Goal

Freeze the current local MVP as the baseline and document its real state before production work starts.

## Work Items

### Backend
- Run all existing tests.
- Check migrations from a clean database.
- Review all tenant-scoped models.
- List all endpoints and permission classes.
- Identify unprotected or weakly protected APIs.
- Identify APIs still relying on implicit tenant assumptions.

### Frontend
- List all dashboard routes.
- List all public routes.
- Check that each major route has a clear user purpose.
- Identify duplicated, confusing, or hidden screens.

### Documentation
- Prepare a source-code map.
- Prepare API inventory.
- Prepare route inventory.
- Prepare known-risk register.

## Acceptance Criteria

- Clean setup works from a fresh clone.
- All migrations apply from zero.
- Existing local smoke test passes.
- API and route inventory exists.
- Known-risk register exists.

---

# Phase P1: Product UX Simplification and Terminology Lock

## Goal

Make the product understandable for a university administrator.

## Work Items

### Dashboard Information Architecture
Reorganize dashboard into these main groups:

1. Start Website
2. Branding
3. Homepage
4. Pages
5. Departments and People
6. Notices and Events
7. Media Library
8. Menus and Footer
9. Compliance and Disclosures
10. Sub-admins
11. Launch Centre
12. Activity Log

### Language Cleanup
Replace technical labels:

- Tenant → Institution
- Schema → Sheet Format
- Payload → Content
- JSON → Advanced Developer Format
- Object Permission → Assigned Access
- Publish Check → Readiness Check
- File Asset → Media/File

### Help System
Add:
- Inline help text.
- Sample previews.
- “What this section does” panels.
- Empty-state guidance.
- First-time setup checklist.

## Acceptance Criteria

- A non-technical master admin can understand the dashboard without training.
- No major flow requires JSON.
- Every empty screen tells the user what to do next.
- Technical settings are hidden under advanced sections.

---

# Phase P2: Production Multi-Tenancy Hardening

## Goal

Make tenant isolation reliable enough for production SaaS.

## Work Items

### Backend Tenant Enforcement
- Add tenant-aware base queryset mixins.
- Add tenant isolation tests for every tenant-owned model.
- Block cross-tenant object access by ID.
- Block cross-tenant media access.
- Block cross-tenant audit log access.
- Ensure tenant is resolved consistently from authenticated membership, not only request headers.

### Database Constraints
- Add database-level constraints where possible.
- Add unique constraints scoped by institution.
- Validate slug uniqueness strategy.
- Validate domain/subdomain uniqueness.

### File Storage Isolation
- Store files under tenant-specific paths.
- Prevent guessing another institution’s media path.
- Add signed/private file URL support for restricted assets.

### Public Site Tenant Resolution
- Resolve public website by domain/subdomain/slug.
- Add fallback rules.
- Add clear error pages for inactive/maintenance sites.

## Acceptance Criteria

- Automated tests prove cross-tenant access is blocked.
- Media URLs cannot expose another institution’s assets.
- Public site lookup works by slug and later by domain.
- Tenant-specific slugs/domains are unique and predictable.

---

# Phase P3: Identity, Authentication, RBAC, and Sub-admin Enforcement

## Goal

Make login, admin creation, and permission enforcement production-safe.

## Work Items

### Authentication
- Secure password policy.
- Password reset by email.
- Email verification.
- Optional two-factor authentication for Super Admin and Master Admin.
- Session expiry.
- Refresh-token rotation or equivalent secure session management.
- Account lockout or rate limiting for brute force.

### Super Admin Flow
- Create institution.
- Create Master Admin.
- Send invite email.
- Reset/resend invitation.
- Suspend institution.
- Impersonation only with strong audit trail, if added.

### Master Admin Flow
- Create sub-admin.
- Assign areas/pages/departments/media.
- Revoke access.
- Disable user.
- View user activity.

### Permission Enforcement
Enforce object-level permissions for:

- Pages
- Homepage sections
- Notices
- Media files
- Documents
- Departments
- Faculty/staff records
- Gallery
- Navigation/footer
- Compliance disclosures

### Security Tests
- Permission bypass tests.
- Cross-tenant tests.
- Direct-ID access tests.
- Sub-admin negative tests.

## Acceptance Criteria

- A sub-admin sees only assigned objects.
- A sub-admin cannot publish unless publish access is granted.
- Master Admin can revoke access immediately.
- Super Admin actions are audited.
- Password reset and invitation flow work end-to-end.

---

# Phase P4: Data Import/Export and Master Data Productionization

## Goal

Turn the current CSV master-data workflow into a reliable academic data import system.

## Work Items

### XLSX Support
- Native `.xlsx` download.
- Native `.xlsx` upload.
- Multiple sheets support.
- Column mapping.
- Preview before import.
- Validation errors by row and column.
- Duplicate detection.
- Update vs create mode.
- Dry-run mode.

### Supported Master Data Types
- Departments/schools/centres.
- Faculty.
- Non-teaching staff.
- Officers.
- Programmes.
- Courses/syllabi.
- Committees/cells.
- Facilities.
- Documents and disclosures.

### Import Versioning
- Save each import batch.
- Show who uploaded what.
- Allow rollback for latest import where feasible.
- Show generated pages from import.

### Export
- Export current departments.
- Export faculty/staff.
- Export page inventory.
- Export disclosure checklist.
- Export audit logs.

## Acceptance Criteria

- Master Admin can download `.xlsx`, fill it, preview it, and import it.
- Bad rows do not corrupt good data.
- Import report is saved.
- Generated pages can be reviewed before publishing.
- Import actions are audited.

---

# Phase P5: Public Website Rendering and Academic Template Completion

## Goal

Make the public website look and behave like a professional university website.

## Work Items

### Specialized Renderers
Create polished public renderers for:

- About institution
- Vision/mission
- Authorities
- Organogram
- Department
- Faculty profile
- Staff directory
- Programmes
- Admissions
- Examination
- Academic calendar
- Syllabus
- Research
- IQAC
- NAAC
- NIRF
- AISHE
- RTI
- Anti-ragging
- Grievance
- Committees/cells
- Library
- Hostel/student welfare
- Placement
- Alumni
- Tender
- Recruitment
- Notices/events
- Gallery
- Downloads
- Contact

### Search
- Public search across pages, notices, documents, departments, faculty/staff.
- Filters by category.
- Highlight results.
- Search result page.

### Accessibility
- Keyboard navigation.
- Skip-to-content link.
- Proper heading hierarchy.
- Alt text checks.
- Contrast checks.
- Screen-reader labels.
- Responsive design.

### Performance
- Static rendering/caching where possible.
- CDN for media.
- Image optimization.
- Lazy loading for gallery.
- Page speed checks.

## Acceptance Criteria

- Public website looks complete for a demo university.
- Every generated academic page has a suitable renderer.
- Public search works.
- Basic accessibility checks pass.
- Public pages are fast on normal broadband and mobile.

---

# Phase P6: Compliance and Disclosure Engine

## Goal

Make compliance a first-class product feature.

## Work Items

### UGC Public Self-Disclosure
- Dedicated checklist.
- Page/document mapping.
- Missing item indicators.
- Public disclosure index page.
- Searchable disclosure links.
- Evidence file attachment.

### NAAC/NIRF/AISHE/IQAC
- Template sections.
- Upload evidence.
- Public/non-public visibility.
- Status tracking.
- Last updated date.
- Responsible sub-admin.

### RTI and Statutory Pages
- RTI page template.
- Grievance redressal.
- Anti-ragging.
- Equal opportunity.
- ICC/women cell.
- SC/ST/OBC/minority cell.
- Internal complaint committee.
- Ombudsperson.
- Mandatory committees.

### Compliance Readiness
- Readiness score.
- Missing mandatory items.
- Warnings for outdated documents.
- Public link validation.
- Last updated tracking.

## Acceptance Criteria

- Master Admin can see compliance status at a glance.
- UGC disclosure page can be generated and maintained.
- Compliance items can be assigned to sub-admins.
- Public disclosure pages are searchable and accessible.

---

# Phase P7: Media, Document, and Content Lifecycle Management

## Goal

Make media and documents production-grade.

## Work Items

### Media Storage
- Cloud object storage.
- CDN integration.
- Tenant-specific paths.
- Virus/malware scanning.
- MIME validation.
- File size limits.
- Image dimension validation.

### Image Processing
- Thumbnails.
- WebP/AVIF conversion where appropriate.
- Responsive image sizes.
- Alt text required for public images.

### Document Governance
- Document categories.
- Versioning.
- Replace file while preserving URL where possible.
- Expiry/review date.
- Public/private/restricted status.
- Document owner.
- Audit logs.

### Media Picker Integration
- Branding.
- Homepage.
- Pages.
- Notices.
- Gallery.
- Disclosures.
- Faculty/staff profiles.

## Acceptance Criteria

- Unsafe files are rejected.
- Public images have alt text.
- Documents show title, type, size, and last updated date.
- Replacing a document does not break public pages unnecessarily.
- Media actions are audited.

---

# Phase P8: Launch, Domain, SEO, and Public Operations

## Goal

Make each institution’s website launchable on its own domain.

## Work Items

### Domain Management
- Custom domain request.
- DNS instruction screen.
- Domain verification.
- SSL certificate provisioning.
- www/non-www redirect.
- Subdomain fallback.
- Maintenance mode.

### SEO and Metadata
- Site title.
- Meta description.
- Open Graph image.
- Sitemap.xml.
- Robots.txt.
- Canonical URLs.
- Structured data where suitable.
- No-index mode before launch.

### Public Operations
- Launch checklist.
- Broken link check.
- Unpublished draft check.
- Missing alt text check.
- Missing contact check.
- Outdated disclosure check.
- Public site uptime check.

## Acceptance Criteria

- Custom domain can be connected.
- SSL works.
- Sitemap and robots.txt are generated.
- Launch centre blocks unsafe/incomplete launch.
- Public site can be put under maintenance.

---

# Phase P9: Observability, Audit, Analytics, and Support

## Goal

Make the SaaS operable after launch.

## Work Items

### Observability
- Structured application logs.
- Error tracking.
- API latency metrics.
- Background job metrics.
- Storage usage metrics.
- Tenant-level health dashboard.
- Alerting for critical failures.

### Audit
- Audit all critical admin actions.
- Filter by user, area, risk, date.
- Export audit logs.
- Retention policy.

### Analytics
- Public page views.
- Notice/document download count.
- Search query statistics.
- Broken-link reports.
- Most visited pages.
- Low-content pages.

### Support Tools
- Super Admin institution overview.
- Tenant health score.
- Last login by admins.
- Storage usage.
- Recent errors.
- Support notes.
- Safe admin impersonation only if absolutely required and heavily audited.

## Acceptance Criteria

- Production errors are visible.
- Failed jobs are visible.
- Tenant health can be checked by Super Admin.
- Audit logs are useful for accountability.
- Analytics help universities improve their website.

---

# Phase P10: Security Hardening and Privacy Compliance

## Goal

Make the platform secure enough for real universities.

## Work Items

### Application Security
- OWASP ASVS checklist mapping.
- Input validation.
- API rate limiting.
- CSRF/CORS review.
- Secure cookie configuration.
- Content Security Policy.
- File upload security.
- SSRF protection for URL imports.
- XSS protection in rich content.
- SQL injection test coverage.
- Dependency vulnerability scanning.

### Infrastructure Security
- Secrets manager.
- Separate environments.
- Least privilege cloud IAM.
- Database private networking.
- WAF.
- DDoS protection.
- Backup encryption.
- Storage bucket policies.

### Privacy
- Privacy notice.
- Data processing purpose inventory.
- Retention policy.
- User deletion/deactivation.
- Export personal data where required.
- Breach response workflow.
- Admin access log.
- Sensitive data minimization.

### Testing
- Automated security tests.
- Manual security review.
- External penetration test before production launch.

## Acceptance Criteria

- Critical ASVS controls are mapped and checked.
- No public debug settings.
- No hard-coded secrets.
- File upload attack cases are tested.
- Privacy and retention policies exist.
- Penetration test blockers are fixed before public onboarding.

---

# Phase P11: Deployment Architecture and CI/CD

## Goal

Deploy the product in a repeatable, secure, scalable way.

## Recommended Production Architecture

### Frontend
- Next.js deployed on managed hosting or container platform.
- CDN for static assets.
- Environment-specific API base URL.

### Backend
- Django/DRF in containers.
- Gunicorn/Uvicorn depending on stack.
- Horizontal scaling.
- Health checks.
- Background worker process.

### Database
- Managed PostgreSQL.
- Point-in-time recovery.
- Automated backups.
- Read replica later if needed.

### Cache and Queue
- Redis for cache, rate limiting, and background jobs.
- Celery/RQ/Django-Q style worker depending on chosen stack.

### Storage
- Object storage for media/documents.
- CDN in front of public assets.
- Private signed URLs for restricted assets.

### Monitoring
- Error tracking.
- Metrics.
- Central logs.
- Uptime monitoring.
- Alert notifications.

### CI/CD
- Pull request checks.
- Backend tests.
- Frontend type check.
- Linting.
- Migration check.
- Build test.
- Security scanning.
- Staging deployment.
- Manual production approval.

## Acceptance Criteria

- Deployment is repeatable.
- Rollback process exists.
- Database backups are verified.
- Staging and production are separate.
- CI blocks broken code.

---

# Phase P12: Testing Strategy

## Goal

Move from developer confidence to release confidence.

## Test Layers

### Unit Tests
- Models.
- Serializers.
- Services.
- Permission utilities.

### API Tests
- Tenant isolation.
- RBAC.
- CRUD.
- Import preview.
- Publish checks.
- Launch actions.

### Frontend Tests
- Key component rendering.
- Form validation.
- Route loading.
- Error states.

### End-to-End Tests
Scenarios:

1. Super Admin creates institution.
2. Master Admin logs in.
3. Master Admin runs setup wizard.
4. Master Admin uploads master data.
5. Department pages are generated.
6. Branding is configured.
7. Homepage sections are edited.
8. Media is uploaded.
9. Navigation/footer are configured.
10. Sub-admin is created and assigned one page.
11. Sub-admin edits only assigned page.
12. Master Admin publishes page.
13. Launch centre opens public site.
14. Public visitor searches website.

### Non-Functional Tests
- Accessibility.
- Performance.
- Load testing.
- Security testing.
- Backup restore test.
- Browser/mobile testing.

## Acceptance Criteria

- Release checklist cannot pass without critical E2E scenarios.
- Tenant isolation tests are mandatory.
- Accessibility and security checks are part of release.
- Backup restore is tested before production onboarding.

---

# Phase P13: Pricing, Subscription, and SaaS Operations

## Goal

Prepare the business layer.

## Work Items

### Subscription Plans
Possible plans:

- Starter: small college website.
- Professional: university/large college website.
- Enterprise: custom domain, advanced support, storage, compliance pack.

### Feature Limits
- Number of public pages.
- Storage.
- Admin users.
- Sub-admin users.
- Custom domain.
- Media bandwidth.
- Compliance modules.
- Support level.

### Billing
- Manual billing first.
- Payment gateway later.
- Invoice records.
- Subscription expiry.
- Grace period.
- Account suspension rules.

### Super Admin SaaS Console
- Institution list.
- Plan.
- Status.
- Storage usage.
- Admin count.
- Public site status.
- Last activity.
- Support notes.

## Acceptance Criteria

- Super Admin can manage plans manually.
- Limits are visible before enforcement.
- No university loses data due to plan changes.
- Billing logic is separated from core website editing.

---

# Phase P14: Pilot Onboarding

## Goal

Test production readiness with real institutions before broad rollout.

## Pilot Selection

Use a small number of institutions with different profiles:

- Small college.
- Medium college.
- University department-heavy site.
- Private institution with compliance needs.
- Public/government-style institution.

## Pilot Process

1. Collect current website structure.
2. Configure institution in SaaS.
3. Import departments/faculty/staff.
4. Build homepage.
5. Build compliance pages.
6. Configure menus/footer.
7. Train Master Admin.
8. Train Sub-admins.
9. Run launch readiness.
10. Launch on temporary subdomain.
11. Collect feedback.
12. Fix issues.
13. Move to custom domain.

## Acceptance Criteria

- Master Admin can perform regular updates without developer help.
- Sub-admins can manage assigned areas.
- Public website is accepted by institution.
- Compliance checklist is usable.
- Support issues are documented and resolved.

---

# Phase P15: Production Launch and Continuous Improvement

## Goal

Move from pilot to stable SaaS operations.

## Work Items

### Launch
- Production environment live.
- Backups verified.
- Monitoring enabled.
- Support process ready.
- Documentation ready.
- First paying/official institutions onboarded.

### Continuous Improvement
- Monthly security updates.
- Dependency upgrades.
- Accessibility improvements.
- New academic templates.
- Better analytics.
- AI-assisted content suggestions only after core system is stable.
- Optional multilingual support expansion.

## Acceptance Criteria

- Production onboarding process is repeatable.
- Support team can resolve common issues.
- Engineering team can deploy safely.
- Product feedback is converted into controlled roadmap items.

---

## 7. Production Backlog by Priority

### Must Have Before Production

1. Native `.xlsx` import/export.
2. Strong tenant isolation tests for all tenant-owned APIs.
3. Production authentication and invitation flow.
4. Password reset and email verification.
5. Object-level sub-admin enforcement beyond pages.
6. Cloud media storage with file validation.
7. Custom domain and SSL workflow.
8. Production deployment pipeline.
9. Backup and restore verification.
10. Security hardening and vulnerability scanning.
11. Public search.
12. Public accessibility checks.
13. UGC disclosure checklist completion.
14. Launch centre production hardening.
15. Documentation and onboarding guides.

### Should Have Soon After Production

1. Analytics dashboard.
2. Document versioning.
3. Broken-link crawler.
4. Public sitemap and SEO controls.
5. Better public templates for all academic page types.
6. Support console.
7. Subscription plan management.
8. Import rollback.

### Could Have Later

1. AI-assisted content draft suggestions.
2. Multilingual content workflow.
3. Template marketplace.
4. Advanced design themes.
5. Mobile app for admin updates.
6. Public chatbot/search assistant.
7. API integrations with ERP/LMS if required by specific clients.

---

## 8. Risk Register

| Risk | Severity | Mitigation |
|---|---:|---|
| Cross-tenant data leakage | Critical | Tenant-scoped querysets, direct-ID tests, storage isolation |
| Sub-admin over-permission | High | Object-level permission checks, negative tests |
| Unsafe file upload | High | MIME validation, virus scan, storage isolation, file size limits |
| Poor admin usability | High | No-code flows, help text, samples, user testing |
| Compliance mismatch | High | UGC/GIGW checklist engine, regular compliance review |
| Weak production deployment | High | CI/CD, staging, backups, monitoring |
| Data loss during import | High | Dry-run, row-level validation, import batch logs |
| Slow public website | Medium | Caching, CDN, optimized images |
| Too many features causing confusion | Medium | Feature presets, progressive disclosure |
| Production cost growth | Medium | Usage monitoring, plan limits, storage/bandwidth tracking |

---

## 9. Definition of Production Ready

The product should be considered production-ready only when all of these are true:

1. A fresh production environment can be deployed from source using documented steps.
2. A Super Admin can create a new institution without developer intervention.
3. Master Admin invitation, login, password reset, and profile flow work.
4. Master Admin can build and launch a website without using JSON.
5. Sub-admin access is enforced at object level for all assigned areas.
6. All public website content is tenant-isolated.
7. Media storage is secure and scalable.
8. Public website has search, accessibility basics, sitemap, and SEO metadata.
9. UGC disclosure checklist is functional.
10. Launch centre blocks unsafe launch.
11. Audit trail records critical actions.
12. Backups and restore have been tested.
13. CI/CD blocks failed tests and unsafe builds.
14. Security review is completed.
15. At least one pilot institution has successfully launched.

---

## 10. New Chat Continuation Prompt

Use this prompt in the next chat:

> I am continuing the SaaS Website Builder project for Higher Education Institutions. The local-first MVP has been completed through Part 15. The latest full source ZIP is named `saas_website_source_part15_final_polish_audit_20260613.zip`. The project goal is not ERP or LMS; it is a multi-tenant university website configuration platform.
>
> Core model:
> - Super Admin creates a university tenant and Master Admin login.
> - Master Admin configures branding, homepage, menus, pages, media, master data, disclosures and launch settings.
> - Master Admin creates Sub-admins and assigns them limited website areas/pages/modules.
> - Public website is previewed, readiness-checked and launched.
>
> Completed local MVP parts:
> 1. Academic feature catalogue.
> 2. Website setup wizard.
> 3. Configurable master-data workflow.
> 4. Professional public department/faculty rendering.
> 5. Page preview and publish-readiness checks.
> 6. Homepage preview and readiness.
> 7. No-code homepage section editor.
> 8. No-code navigation/footer/quick-link builder.
> 9. No-code branding designer.
> 10. Media manager.
> 11. Asset picker integration.
> 12. Sub-admin access workflow.
> 13. Launch centre.
> 14. Audit trail/activity dashboard.
> 15. Final local testing docs and audit.
>
> Now I want to convert this local MVP into a full production SaaS. Start with Phase P0: baseline freeze and technical audit from the latest Part 15 source. Analyse the code thoroughly before changing anything. Work in parts, create a context file after each part, provide patch ZIPs with only changed/new files, and keep the project local-first until production hardening is explicitly being done.

---

## 11. Recommended First Production Work Package

Start with **Phase P0: Baseline Freeze and Technical Audit**.

Do not start by adding new features. First verify:

- Clean setup from fresh source.
- All migrations.
- All tests.
- API inventory.
- Route inventory.
- Tenant-owned models.
- Permission coverage.
- Media/storage assumptions.
- Production blockers.

Only after that should Phase P1 and later production work begin.

