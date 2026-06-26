# P5 Public Rendering Inventory

## Summary

- Page types in catalogue defaults: 39
- Specialized frontend renderers currently mapped: 38
- Page types using generic fallback renderer: 1
- Recommended specialized-renderer gaps: 0
- Public route contracts checked: 11
- Missing frontend route files: 0
- Public accessibility checks: 7
- Public accessibility failures: 0
- Public performance/cache/metadata checks: 5
- Public performance/cache/metadata failures: 0
- Public responsive layout checks: 7
- Public responsive layout failures: 0
- Public image optimization checks: 4
- Public image optimization failures: 0

## Public Route Contracts

| Key | API path | Frontend file | Present | Purpose |
|---|---|---|---:|---|
| homepage | `/api/v1/public/<tenant>/homepage/` | `apps/web/src/app/[tenantSlug]/page.tsx` | yes | Public homepage builder payload |
| site_config | `/api/v1/public/<tenant>/site-config/` | `apps/web/src/lib/public-site.ts` | yes | Public site settings, branding, navigation and feature flags |
| pages | `/api/v1/public/<tenant>/pages/` | `apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx` | yes | Published structured page list/detail |
| notices | `/api/v1/public/<tenant>/notices/` | `apps/web/src/app/[tenantSlug]/notices/page.tsx` | yes | Published notices and circulars |
| gallery | `/api/v1/public/<tenant>/gallery/` | `apps/web/src/app/[tenantSlug]/gallery/page.tsx` | yes | Published gallery albums and public images |
| documents | `/api/v1/public/<tenant>/documents/` | `apps/web/src/app/[tenantSlug]/documents/page.tsx` | yes | Public document library |
| disclosures | `/api/v1/public/<tenant>/disclosures/` | `apps/web/src/app/[tenantSlug]/disclosures/page.tsx` | yes | UGC public disclosure index |
| contact | `/api/v1/public/<tenant>/contact/` | `apps/web/src/app/[tenantSlug]/page.tsx` | yes | Institution contact and public directory data |
| search | `/api/v1/public/<tenant>/search/?q=` | `apps/web/src/app/[tenantSlug]/search/page.tsx` | yes | Public search over indexed published content |
| robots_txt | `/api/v1/public/<tenant>/robots.txt` | `apps/web/src/app/[tenantSlug]/robots.txt/route.ts` | yes | Tenant-scoped robots policy file |
| sitemap_xml | `/api/v1/public/<tenant>/sitemap.xml` | `apps/web/src/app/[tenantSlug]/sitemap.xml/route.ts` | yes | Tenant-scoped XML sitemap for published public routes |

## Accessibility and Layout Checks

| Key | Frontend file | Passes | Missing markers | Purpose |
|---|---|---:|---|---|
| homepage | `apps/web/src/app/[tenantSlug]/page.tsx` | yes | — | Homepage includes skip link, main target, header, and main landmark |
| structured_page | `apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx` | yes | — | Structured page detail includes skip link and main target |
| notices | `apps/web/src/app/[tenantSlug]/notices/page.tsx` | yes | — | Notice listing has skip link, labelled category navigation, and consistent empty state |
| documents | `apps/web/src/app/[tenantSlug]/documents/page.tsx` | yes | — | Document library has skip link, labelled category navigation, and consistent empty state |
| disclosures | `apps/web/src/app/[tenantSlug]/disclosures/page.tsx` | yes | — | Disclosure index has skip link, labelled section navigation, and consistent empty state |
| gallery | `apps/web/src/app/[tenantSlug]/gallery/page.tsx` | yes | — | Gallery has skip link, main target, alt-text fallback signal, and consistent empty state |
| search | `apps/web/src/app/[tenantSlug]/search/page.tsx` | yes | — | Search page has skip link, labelled search input, and consistent empty state |

## Performance, Metadata, and Cache Checks

| Key | File | Passes | Missing markers | Purpose |
|---|---|---:|---|---|
| backend_public_cache_headers | `apps/api/apps/public_site/cache.py` | yes | — | Anonymous public API responses receive short public cache headers and deterministic weak ETags. |
| frontend_public_revalidation | `apps/web/src/lib/public-site.ts` | yes | — | Public frontend fetches use bounded ISR-style revalidation instead of unconditional no-store fetching. |
| frontend_public_metadata | `apps/web/src/lib/public-metadata.ts` | yes | — | Public pages share canonical title, description, robots, and Open Graph metadata builders. |
| frontend_public_seo_files | `apps/web/src/lib/public-seo-files.ts` | yes | — | Frontend public route handlers proxy tenant-scoped robots.txt and sitemap.xml with bounded cache headers. |
| public_broken_link_readiness | `apps/api/apps/website_config/services.py` | yes | — | Broken-link readiness validates public routes, grouped issues, fix hints, unpublished page references, and cross-tenant link safety without external crawling. |

## Responsive Layout Checks

| Key | Frontend file | Passes | Missing markers | Purpose |
|---|---|---:|---|---|
| homepage | `apps/web/src/app/[tenantSlug]/page.tsx` | yes | — | Homepage uses bounded containers, responsive grids, wrapping navigation/action groups, and desktop breakpoints. |
| structured_page | `apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx` | yes | — | Structured public page detail uses a bounded readable content width and responsive heading scale. |
| notices | `apps/web/src/app/[tenantSlug]/notices/page.tsx` | yes | — | Notice listing shifts from a single-column mobile layout to a category/sidebar layout on large screens. |
| documents | `apps/web/src/app/[tenantSlug]/documents/page.tsx` | yes | — | Document library uses a responsive category/sidebar layout and keeps action buttons from stretching awkwardly. |
| disclosures | `apps/web/src/app/[tenantSlug]/disclosures/page.tsx` | yes | — | Disclosure index uses responsive metric cards plus a large-screen sticky section index. |
| gallery | `apps/web/src/app/[tenantSlug]/gallery/page.tsx` | yes | — | Gallery uses responsive image grids and object-fit media cards to avoid layout overflow. |
| search | `apps/web/src/app/[tenantSlug]/search/page.tsx` | yes | — | Search page stacks controls on mobile and shifts filters/result headers to wider layouts at larger breakpoints. |

## Image Optimization Checks

| Key | File | Passes | Missing markers | Purpose |
|---|---|---:|---|---|
| shared_public_image_component | `apps/web/src/components/public-site/PublicOptimizedImage.tsx` | yes | — | Public images use one shared local-first image component with browser-native lazy loading, async decoding, fetch priority, and responsive size hints. |
| homepage_priority_images | `apps/web/src/app/[tenantSlug]/page.tsx` | yes | — | Homepage hero and logo images are marked as priority assets, while section images use responsive size hints. |
| gallery_lazy_images | `apps/web/src/app/[tenantSlug]/gallery/page.tsx` | yes | — | Gallery images use the shared optimized image component and retain alt-text fallback signalling. |
| structured_page_media_images | `apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx` | yes | — | Structured academic pages use optimized image rendering for people, authority portraits, media cards, and rendered image blocks while preserving document links. |

## Page Type Renderer Status

| Page type | Name | Fields | Required | Renderer | Gap |
|---|---|---:|---:|---|---|
| `about_institution` | About institution | 5 | 1 | specialized | none |
| `academic_calendar_page` | Academic calendar | 3 | 1 | specialized | none |
| `admission_page` | Admission page | 6 | 1 | specialized | none |
| `aishe_page` | AISHE | 2 | 0 | specialized | none |
| `alumni_page` | Alumni | 2 | 0 | specialized | none |
| `authority_profile` | Authority profile | 5 | 2 | specialized | none |
| `central_facility_page` | Central facility | 3 | 1 | specialized | none |
| `committee_page` | Committee / cell | 3 | 1 | specialized | none |
| `contact_page` | Contact page | 5 | 0 | specialized | none |
| `department_page` | Department / school / centre | 5 | 1 | specialized | none |
| `disclosure_page` | Disclosure page | 2 | 1 | specialized | none |
| `download_page` | Downloads | 1 | 1 | specialized | none |
| `event_page` | Event / conference | 4 | 1 | specialized | none |
| `examination_page` | Examination page | 4 | 0 | specialized | none |
| `faculty_profile` | Faculty profile | 7 | 2 | specialized | none |
| `faq_page` | FAQ | 1 | 1 | specialized | none |
| `gallery_page` | Gallery page | 1 | 0 | specialized | none |
| `generic_page` | Generic page | 2 | 1 | generic fallback | none |
| `grievance_page` | Grievance redressal | 3 | 1 | specialized | none |
| `iqac_page` | IQAC | 3 | 1 | specialized | none |
| `library_page` | Library | 3 | 1 | specialized | none |
| `mou_collaboration_page` | MoU / collaboration | 2 | 0 | specialized | none |
| `naac_page` | NAAC | 3 | 0 | specialized | none |
| `nirf_page` | NIRF | 2 | 0 | specialized | none |
| `notice_board_page` | Notice board | 1 | 0 | specialized | none |
| `ordinance_page` | Ordinance / statute | 1 | 1 | specialized | none |
| `organogram_page` | Organogram | 2 | 0 | specialized | none |
| `policy_page` | Policy page | 2 | 0 | specialized | none |
| `program_page` | Academic programme | 6 | 1 | specialized | none |
| `recruitment_page` | Recruitment | 2 | 0 | specialized | none |
| `research_page` | Research page | 4 | 0 | specialized | none |
| `rti_page` | RTI | 2 | 0 | specialized | none |
| `scholarship_page` | Scholarship / fellowship | 2 | 0 | specialized | none |
| `staff_directory` | Staff directory | 2 | 1 | specialized | none |
| `student_service_page` | Student service | 3 | 1 | specialized | none |
| `syllabus_page` | Syllabus | 2 | 1 | specialized | none |
| `tender_page` | Tender / procurement | 2 | 0 | specialized | none |
| `timetable_page` | Timetable | 2 | 0 | specialized | none |
| `ugc_public_self_disclosure` | UGC public self-disclosure | 2 | 2 | specialized | none |

## Notes

- The generic structured renderer is retained as a safe fallback for all page types.
- P5 should add specialized templates in small groups, starting with statutory/compliance and high-traffic academic pages.
- Public API route tests should remain tenant-scoped and should not create settings/theme/config records during GET requests.
- P5 Part 7 adds static frontend accessibility checks for skip links, main landmarks, labelled navigation, labelled search, and empty-state consistency.
- P5 Part 8 adds short-lived public API cache headers, deterministic weak ETags, frontend public revalidation constants, and centralized metadata builders.
- P5 Part 9 adds tenant-scoped robots.txt and sitemap.xml discovery routes and connects them to launch-readiness checks.
- P5 Part 10 upgrades broken-link readiness with grouped source issues, core route checks, fix hints, malformed public-route validation, unpublished page checks, and cross-tenant link safety without external crawling.
- P5 Part 11 adds static responsive layout checks for major public visitor pages and final anonymous route smoke coverage.
- P5 Part 12 adds a local-first public image optimization component, responsive size hints, lazy loading, priority flags for above-the-fold images, and image optimization audit coverage.
