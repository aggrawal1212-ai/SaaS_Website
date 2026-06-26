# P5 Part 1 Public Rendering Inventory

## Summary

- Page types in catalogue defaults: 39
- Specialized frontend renderers currently mapped: 4
- Page types using generic fallback renderer: 35
- Recommended specialized-renderer gaps: 34
- Public route contracts checked: 9
- Missing frontend route files: 0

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

## Page Type Renderer Status

| Page type | Name | Fields | Required | Renderer | Gap |
|---|---|---:|---:|---|---|
| `about_institution` | About institution | 5 | 1 | generic fallback | high |
| `academic_calendar_page` | Academic calendar | 3 | 1 | generic fallback | high |
| `admission_page` | Admission page | 6 | 1 | generic fallback | high |
| `aishe_page` | AISHE | 2 | 0 | generic fallback | high |
| `alumni_page` | Alumni | 2 | 0 | generic fallback | high |
| `authority_profile` | Authority profile | 5 | 2 | specialized | none |
| `central_facility_page` | Central facility | 3 | 1 | generic fallback | high |
| `committee_page` | Committee / cell | 3 | 1 | generic fallback | high |
| `contact_page` | Contact page | 5 | 0 | generic fallback | high |
| `department_page` | Department / school / centre | 5 | 1 | specialized | none |
| `disclosure_page` | Disclosure page | 2 | 1 | generic fallback | high |
| `download_page` | Downloads | 1 | 1 | generic fallback | high |
| `event_page` | Event / conference | 4 | 1 | generic fallback | high |
| `examination_page` | Examination page | 4 | 0 | generic fallback | high |
| `faculty_profile` | Faculty profile | 7 | 2 | specialized | none |
| `faq_page` | FAQ | 1 | 1 | generic fallback | high |
| `gallery_page` | Gallery page | 1 | 0 | generic fallback | high |
| `generic_page` | Generic page | 2 | 1 | generic fallback | none |
| `grievance_page` | Grievance redressal | 3 | 1 | generic fallback | high |
| `iqac_page` | IQAC | 3 | 1 | generic fallback | high |
| `library_page` | Library | 3 | 1 | generic fallback | high |
| `mou_collaboration_page` | MoU / collaboration | 2 | 0 | generic fallback | high |
| `naac_page` | NAAC | 3 | 0 | generic fallback | high |
| `nirf_page` | NIRF | 2 | 0 | generic fallback | high |
| `notice_board_page` | Notice board | 1 | 0 | generic fallback | high |
| `ordinance_page` | Ordinance / statute | 1 | 1 | generic fallback | high |
| `organogram_page` | Organogram | 2 | 0 | generic fallback | high |
| `policy_page` | Policy page | 2 | 0 | generic fallback | high |
| `program_page` | Academic programme | 6 | 1 | generic fallback | high |
| `recruitment_page` | Recruitment | 2 | 0 | generic fallback | high |
| `research_page` | Research page | 4 | 0 | generic fallback | high |
| `rti_page` | RTI | 2 | 0 | generic fallback | high |
| `scholarship_page` | Scholarship / fellowship | 2 | 0 | generic fallback | high |
| `staff_directory` | Staff directory | 2 | 1 | specialized | none |
| `student_service_page` | Student service | 3 | 1 | generic fallback | high |
| `syllabus_page` | Syllabus | 2 | 1 | generic fallback | high |
| `tender_page` | Tender / procurement | 2 | 0 | generic fallback | high |
| `timetable_page` | Timetable | 2 | 0 | generic fallback | high |
| `ugc_public_self_disclosure` | UGC public self-disclosure | 2 | 2 | generic fallback | high |

## Notes

- The generic structured renderer is retained as a safe fallback for all page types.
- P5 should add specialized templates in small groups, starting with statutory/compliance and high-traffic academic pages.
- Public API route tests should remain tenant-scoped and should not create settings/theme/config records during GET requests.
