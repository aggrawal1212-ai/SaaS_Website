# Known Risk Register

Generated: 2026-06-13 22:52:16 UTC

| ID | Severity | Risk | Evidence | Mitigation / next action |
|---|---|---|---|---|
| P0-R01 | Critical | Cross-tenant data exposure | 11 model rows and 114 endpoint classifications require manual review before P2 hardening is closed. | Add tenant-aware queryset tests for every tenant-owned API and block direct-ID access. |
| P0-R02 | High | Sub-admin over-permission | Object-level access currently exists for selected website/page areas, but production plan requires enforcement across all content modules. | Expand negative tests for pages, homepage sections, notices, media, documents, departments, faculty/staff, gallery, navigation/footer and disclosures. |
| P0-R03 | High | Production authentication gaps | Password reset, email verification, optional two-factor authentication, account lockout and invitation lifecycle are not fully verified in P0. | Implement P3 as a dedicated work package with end-to-end tests. |
| P0-R04 | High | Local media storage and upload governance | Current local-first build still relies on local media assumptions for development; production needs object storage, MIME validation, malware scanning, signed/private URLs and tenant-specific paths. | Handle in P7 after P2 tenant hardening decisions. |
| P0-R05 | High | Uninterrupted CI not yet established | Backend app-group tests passed locally, but the single full-suite run and frontend dependency install exceeded this execution environment window. | Create CI jobs for backend check, migrations, test suite, frontend install, type check, lint and build. |
| P0-R06 | Medium | Frontend route usability and terminology | Dashboard has many functional routes; P1 requires simplification into academic-administration language. | Rework navigation labels and empty states in P1 without changing backend contracts prematurely. |
| P0-R07 | Medium | Custom domain and public launch operations | Domain verification, SSL provisioning, sitemap/robots and launch safety are roadmap items, not P0-complete features. | Implement under P8 after public rendering and compliance readiness are stable. |
