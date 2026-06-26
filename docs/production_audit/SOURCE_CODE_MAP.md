# Source Code Map

Generated: 2026-06-13 22:52:16 UTC

## Django App Map

| App | Path | Models | Migrations | API endpoints | Serializers | Views | Matched test files |
|---|---|---:|---:|---:|---|---|---:|
| `apps.academics` | `apps/api/apps/academics` | 5 | 4 | 16 | yes | yes | 0 |
| `apps.accounts` | `apps/api/apps/accounts` | 3 | 3 | 7 | yes | yes | 0 |
| `apps.admissions` | `apps/api/apps/admissions` | 6 | 2 | 15 | yes | yes | 0 |
| `apps.audit` | `apps/api/apps/audit` | 1 | 2 | 3 | yes | yes | 2 |
| `apps.committees` | `apps/api/apps/committees` | 2 | 2 | 4 | yes | yes | 0 |
| `apps.core` | `apps/api/apps/core` | 0 | 0 | 0 | no | yes | 0 |
| `apps.disclosures` | `apps/api/apps/disclosures` | 5 | 2 | 15 | yes | yes | 0 |
| `apps.documents` | `apps/api/apps/documents` | 2 | 3 | 7 | yes | yes | 0 |
| `apps.exams` | `apps/api/apps/exams` | 7 | 1 | 15 | yes | yes | 0 |
| `apps.modules` | `apps/api/apps/modules` | 2 | 1 | 4 | yes | yes | 0 |
| `apps.notifications` | `apps/api/apps/notifications` | 1 | 1 | 6 | yes | yes | 1 |
| `apps.payments` | `apps/api/apps/payments` | 7 | 1 | 6 | yes | yes | 0 |
| `apps.people` | `apps/api/apps/people` | 1 | 2 | 2 | yes | yes | 0 |
| `apps.public_site` | `apps/api/apps/public_site` | 7 | 5 | 21 | yes | yes | 0 |
| `apps.rbac` | `apps/api/apps/rbac` | 4 | 1 | 3 | yes | yes | 0 |
| `apps.search` | `apps/api/apps/search` | 1 | 1 | 2 | no | yes | 1 |
| `apps.tenants` | `apps/api/apps/tenants` | 4 | 1 | 6 | yes | yes | 0 |
| `apps.website_config` | `apps/api/apps/website_config` | 12 | 3 | 63 | yes | yes | 1 |

## Tenant-Owned Model Review

| App | Model | Table | Tenant relation | for_tenant manager | Tenant-scoped unique constraints | Status | Notes |
|---|---|---|---|---|---|---|---|
| academics | `AcademicCalendar` | `academics_academiccalendar` | tenant | yes | uniq_calendar_tenant_year | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| academics | `Department` | `academics_department` | tenant | yes | uniq_department_tenant_slug | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| academics | `FeeStructure` | `academics_feestructure` | tenant | yes | uniq_fee_tenant_program_year | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| academics | `MasterDataColumn` | `academics_masterdatacolumn` | tenant | yes | uniq_master_data_column_tenant_key | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| academics | `Program` | `academics_program` | tenant | yes | uniq_program_tenant_code | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| accounts | `SubAdminAccessProfile` | `accounts_subadminaccessprofile` | tenant | yes | uniq_subadmin_access_tenant_membership | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| accounts | `TenantUserMembership` | `accounts_tenantusermembership` | tenant | yes | uniq_membership_tenant_user | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| accounts | `User` | `accounts_user` | - | no | - | REVIEW | No direct tenant relation; confirm this is intentional for production. |
| admissions | `AdmissionProgramOffering` | `admissions_admissionprogramoffering` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| admissions | `AdmissionSession` | `admissions_admissionsession` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| admissions | `Application` | `admissions_application` | tenant | yes | uniq_application_number | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| admissions | `ApplicationForm` | `admissions_applicationform` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| admissions | `ApplicationFormField` | `admissions_applicationformfield` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| admissions | `FeeHead` | `admissions_feehead` | tenant | yes | uniq_fee_head_tenant_code | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| audit | `AuditLog` | `audit_auditlog` | tenant | no | - | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| committees | `Committee` | `committees_committee` | tenant | yes | uniq_committee_tenant_code | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| committees | `CommitteeMember` | `committees_committeemember` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| disclosures | `DisclosureItemDefinition` | `disclosures_disclosureitemdefinition` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| disclosures | `DisclosureSection` | `disclosures_disclosuresection` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| disclosures | `TenantDisclosureDocument` | `disclosures_tenantdisclosuredocument` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| disclosures | `TenantDisclosureItem` | `disclosures_tenantdisclosureitem` | tenant | yes | uniq_tenant_disclosure_item | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| disclosures | `TenantDisclosureVersion` | `disclosures_tenantdisclosureversion` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| documents | `DocumentCategory` | `documents_documentcategory` | tenant | no | uniq_document_category_tenant_key | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| documents | `FileAsset` | `documents_fileasset` | tenant | no | - | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| exams | `ExamCandidate` | `exams_examcandidate` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| exams | `ExamCentre` | `exams_examcentre` | tenant | yes | uniq_exam_centre_tenant_code | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| exams | `ExamRoom` | `exams_examroom` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| exams | `ExamSession` | `exams_examsession` | tenant | yes | uniq_exam_session_tenant_name_year | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| exams | `ExamTimetableEntry` | `exams_examtimetableentry` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| exams | `InvigilationAssignment` | `exams_invigilationassignment` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| exams | `SeatAssignment` | `exams_seatassignment` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| modules | `Module` | `modules_module` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| modules | `TenantModule` | `modules_tenantmodule` | tenant | yes | uniq_tenant_module | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| notifications | `Notification` | `notifications_notification` | tenant | yes | uniq_notification_tenant_user_dedupe | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| payments | `PaymentAttempt` | `payments_paymentattempt` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| payments | `PaymentGateway` | `payments_paymentgateway` | - | no | - | REVIEW | No direct tenant relation; confirm this is intentional for production. |
| payments | `PaymentOrder` | `payments_paymentorder` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| payments | `PaymentRefund` | `payments_paymentrefund` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| payments | `PaymentWebhookEvent` | `payments_paymentwebhookevent` | tenant | no | - | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| payments | `Receipt` | `payments_receipt` | tenant | yes | uniq_receipt_number | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| payments | `TenantPaymentSettings` | `payments_tenantpaymentsettings` | tenant | yes | uniq_tenant_gateway | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| people | `PeopleProfile` | `people_peopleprofile` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| public_site | `ContactDirectoryEntry` | `public_site_contactdirectoryentry` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| public_site | `GalleryAlbum` | `public_site_galleryalbum` | tenant | yes | uniq_album_tenant_slug | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| public_site | `GalleryImage` | `public_site_galleryimage` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| public_site | `Notice` | `public_site_notice` | tenant | yes | - | PASS | Tenant-owned manager present; review whether tenant-scoped uniqueness is required. |
| public_site | `NoticeCategory` | `public_site_noticecategory` | tenant | yes | uniq_notice_category_tenant_key | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| public_site | `PublicNavigationItem` | `public_site_publicnavigationitem` | tenant | yes | uniq_nav_tenant_area_parent_label_url | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| public_site | `PublicPage` | `public_site_publicpage` | tenant | yes | uniq_page_tenant_slug | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| rbac | `MembershipRole` | `rbac_membershiprole` | - | no | - | REVIEW | No direct tenant relation; confirm this is intentional for production. |
| rbac | `Permission` | `rbac_permission` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| rbac | `Role` | `rbac_role` | tenant | no | uniq_role_tenant_code | GLOBAL/CATALOG | Expected shared/platform-level model. |
| rbac | `RolePermission` | `rbac_rolepermission` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| search | `SearchIndexEntry` | `search_searchindexentry` | tenant | yes | uniq_search_source | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| tenants | `Tenant` | `tenants_tenant` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| tenants | `TenantDomain` | `tenants_tenantdomain` | tenant | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| tenants | `TenantSettings` | `tenants_tenantsettings` | tenant | no | - | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| tenants | `TenantTheme` | `tenants_tenanttheme` | tenant | no | - | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| website_config | `ContentTranslation` | `website_config_contenttranslation` | tenant | yes | uniq_content_translation_tenant_object_lang_version | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `ContentVersion` | `website_config_contentversion` | tenant | yes | uniq_content_version_tenant_object_version | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `FooterColumn` | `website_config_footercolumn` | tenant | yes | uniq_footer_column_tenant_title | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `FooterLink` | `website_config_footerlink` | tenant | yes | uniq_footer_link_tenant_column_label_url | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `HomepageSection` | `website_config_homepagesection` | tenant | yes | uniq_home_section_tenant_key | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `PageTypeCatalog` | `website_config_pagetypecatalog` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
| website_config | `PublicLinkGroup` | `website_config_publiclinkgroup` | tenant | yes | uniq_link_group_tenant_area_name | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `PublicPageTemplateField` | `website_config_publicpagetemplatefield` | - | no | - | REVIEW | No direct tenant relation; confirm this is intentional for production. |
| website_config | `PublicQuickLink` | `website_config_publicquicklink` | tenant | yes | uniq_quick_link_tenant_group_label_url | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `ReusableContentBlock` | `website_config_reusablecontentblock` | tenant | yes | uniq_reusable_block_tenant_key | PASS | Tenant-owned manager and tenant-scoped uniqueness present. |
| website_config | `WebsiteConfig` | `website_config_websiteconfig` | tenant | no | - | REVIEW | References tenant but does not expose the standard for_tenant manager. |
| website_config | `WebsiteTemplatePreset` | `website_config_websitetemplatepreset` | - | no | - | GLOBAL/CATALOG | Expected shared/platform-level model. |
