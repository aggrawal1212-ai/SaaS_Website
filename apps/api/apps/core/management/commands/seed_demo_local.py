"""Create a deterministic demo tenant for local manual testing.

This command is intentionally local-development oriented. It does not
modify production settings and may be safely re-run; existing demo records
are updated instead of duplicated.
"""
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import BaseCommand
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.academics.models import Department, Program
from apps.admissions.models import AdmissionProgramOffering, AdmissionSession, Application, ApplicationForm, ApplicationFormField, FeeHead
from apps.accounts.models import TenantUserMembership, User
from apps.committees.models import Committee, CommitteeMember
from apps.disclosures.models import TenantDisclosureItem
from apps.exams.models import (
    ExamCandidate,
    ExamCentre,
    ExamRoom,
    ExamSession,
    ExamTimetableEntry,
    InvigilationAssignment,
    SeatAssignment,
)
from apps.documents.models import DocumentCategory, FileAsset
from apps.documents.services import build_storage_path
from apps.disclosures.services import approve, ensure_checklist, publish, submit, upsert_draft
from apps.modules.models import Module, TenantModule
from apps.people.models import PeopleProfile
from apps.public_site.models import ContactDirectoryEntry, ContentStatus, GalleryAlbum, GalleryImage, Notice, NoticeCategory, PublicNavigationItem, PublicPage
from apps.payments.models import SubscriptionPlan, TenantPaymentSettings, TenantSubscription
from apps.rbac.models import MembershipRole, Role
from apps.tenants.models import Tenant, TenantDomain, TenantOnboardingProfile, TenantSettings, TenantTheme
from apps.website_config.models import ReusableContentBlock
from apps.website_config.services import apply_preset_to_tenant, ensure_page_type_catalog, ensure_system_presets, ensure_website_config
from apps.security.services import seed_privacy_purposes, seed_security_controls
from apps.search.services import index_notice, index_public_page

DEMO_PASSWORD = "Demo@12345"
DEMO_TENANT_SLUG = "demo"


class Command(BaseCommand):
    help = "Seed a demo HEI tenant, users, modules, and sample UGC disclosures for local testing."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_platform", verbosity=0)

        tenant, _ = Tenant.objects.update_or_create(
            slug=DEMO_TENANT_SLUG,
            defaults={
                "name": "Demo Higher Education Institution",
                "short_name": "Demo HEI",
                "institution_type": Tenant.InstitutionType.COLLEGE,
                "status": Tenant.Status.ACTIVE,
                "primary_email": "contact@demohei.local",
                "primary_phone": "+91-7000000000",
                "address": "Demo Campus, Main Road",
                "city": "Chhatarpur",
                "state": "Madhya Pradesh",
                "country": "India",
            },
        )
        TenantDomain.objects.update_or_create(
            domain="demo.heiplatform.local",
            defaults={
                "tenant": tenant,
                "domain_type": TenantDomain.DomainType.SUBDOMAIN,
                "is_primary": True,
                "verification_status": TenantDomain.VerificationStatus.VERIFIED,
            },
        )
        TenantSettings.objects.get_or_create(
            tenant=tenant,
            defaults={
                "default_language": "en",
                "supported_languages": ["en", "hi"],
                "timezone": "Asia/Kolkata",
                "public_site_enabled": True,
                "search_enabled": True,
            },
        )
        TenantTheme.objects.get_or_create(tenant=tenant)
        ensure_system_presets()
        ensure_page_type_catalog()
        ensure_website_config(tenant)
        apply_preset_to_tenant(tenant, "university_classic")

        TenantOnboardingProfile.objects.update_or_create(
            tenant=tenant,
            defaults={
                "onboarding_mode": TenantOnboardingProfile.OnboardingMode.DEMO,
                "lifecycle_status": TenantOnboardingProfile.LifecycleStatus.ACTIVATED,
                "requested_by_name": "Local Demo",
                "requested_by_email": "demo-admin@example.com",
                "primary_admin_email": "demo-admin@example.com",
                "wizard_preset_key": "affiliated_college_essential",
                "design_preset_key": "university_classic",
                "selected_feature_codes": ["ADMISSIONS", "ACCREDITATION"],
                "login_access_code_required": False,
                "login_access_code_hash": "",
                "activated_at": timezone.now(),
                "notes": "Seeded deterministic local demo tenant.",
            },
        )

        ensure_checklist(tenant)
        seed_security_controls(tenant=tenant)
        seed_privacy_purposes(tenant=tenant)
        self._sync_modules(tenant)
        users = self._sync_users(tenant)
        self._sync_academic_public_data(tenant)
        self._sync_admissions_payment_data(tenant, users["admin"])
        self._sync_exam_data(tenant)
        self._publish_demo_disclosures(tenant, users["officer"], users["approver"])

        self.stdout.write(self.style.SUCCESS("Demo local data seeded."))
        self.stdout.write("Tenant slug: demo")
        self.stdout.write("Public URL: http://localhost:3000/demo")
        self.stdout.write("Dashboard URL: http://localhost:3000/auth/login")
        self.stdout.write(f"Admin login: demo-admin@example.com / {DEMO_PASSWORD}")
        self.stdout.write(f"Disclosure officer: disclosure-officer@example.com / {DEMO_PASSWORD}")
        self.stdout.write(f"Disclosure approver: disclosure-approver@example.com / {DEMO_PASSWORD}")

    def _sync_modules(self, tenant):
        local_enabled_optional = set()
        for module in Module.objects.filter(is_active=True):
            TenantModule.objects.update_or_create(
                tenant=tenant,
                module=module,
                defaults={"is_enabled": bool(module.is_core or module.code in local_enabled_optional)},
            )

    def _sync_users(self, tenant):
        users = {
            "admin": self._ensure_user("demo-admin@example.com", "Demo Tenant Admin"),
            "officer": self._ensure_user("disclosure-officer@example.com", "Demo Disclosure Officer"),
            "approver": self._ensure_user("disclosure-approver@example.com", "Demo Disclosure Approver"),
        }
        role_map = {
            "admin": "TENANT_ADMIN",
            "officer": "DISCLOSURE_OFFICER",
            "approver": "DISCLOSURE_APPROVER",
        }
        for key, user in users.items():
            membership, _ = TenantUserMembership.objects.update_or_create(
                tenant=tenant,
                user=user,
                defaults={
                    "status": TenantUserMembership.Status.ACTIVE,
                    "membership_type": TenantUserMembership.MembershipType.STAFF,
                    "designation": role_map[key].replace("_", " ").title(),
                },
            )
            role = Role.objects.get(code=role_map[key], tenant__isnull=True)
            MembershipRole.objects.get_or_create(membership=membership, role=role)
        return users

    def _ensure_user(self, email, full_name):
        user, created = User.objects.get_or_create(
            email=email,
            defaults={"full_name": full_name, "is_active": True},
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
        else:
            changed = False
            if user.full_name != full_name:
                user.full_name = full_name
                changed = True
            if not user.is_active:
                user.is_active = True
                changed = True
            if changed:
                user.save(update_fields=["full_name", "is_active", "updated_at"])
        return user

    def _sync_academic_public_data(self, tenant):
        department, _ = Department.objects.update_or_create(
            tenant=tenant,
            slug="physics",
            defaults={"name": "Department of Physics", "code": "PHY", "status": "active"},
        )
        Program.objects.update_or_create(
            tenant=tenant,
            code="BSC-PHY",
            defaults={
                "department": department,
                "name": "B.Sc. Physics",
                "level": Program.Level.UG,
                "duration_text": "3 years",
                "mode": Program.Mode.REGULAR,
                "status": "active",
            },
        )
        principal, _ = PeopleProfile.objects.update_or_create(
            tenant=tenant,
            email="principal@demohei.local",
            defaults={
                "full_name": "Dr. Demo Principal",
                "designation": "Principal",
                "phone": "+91-7000000001",
                "profile_type": PeopleProfile.ProfileType.ADMINISTRATION,
                "status": PeopleProfile.Status.ACTIVE,
            },
        )
        committee, _ = Committee.objects.update_or_create(
            tenant=tenant,
            code="ICC",
            defaults={
                "name": "Internal Complaint Committee",
                "committee_type": Committee.CommitteeType.ICC,
                "status": Committee.Status.ACTIVE,
                "description": "Demo statutory committee record for local testing.",
            },
        )
        CommitteeMember.objects.get_or_create(
            tenant=tenant,
            committee=committee,
            person=principal,
            defaults={"role_in_committee": "Chairperson", "sequence": 1},
        )
        notice_categories = self._sync_notice_categories(tenant)
        document_categories = self._sync_document_categories(tenant)
        public_calendar_asset = self._sync_public_document_library(tenant, document_categories)

        about_page, _ = PublicPage.objects.update_or_create(
            tenant=tenant,
            slug="about",
            defaults={
                "title": "About Demo HEI",
                "summary": "A local demo institution configured through the structured website builder.",
                "page_type_key": "about_institution",
                "content_body": "This local demo institution is seeded for HEI SaaS testing.",
                "structured_content": {
                    "overview": "Demo HEI uses configurable website pages, navigation, homepage sections, disclosures, notices, and public search.",
                    "vision": "To provide a clean local preview of the HEI SaaS website-builder workflow.",
                    "mission": "To help administrators test structured public pages before production rollout.",
                },
                "layout": {"variant": "institution_profile"},
                "seo_title": "About Demo HEI",
                "seo_description": "Structured about page for the local HEI SaaS demo tenant.",
                "status": ContentStatus.PUBLISHED,
                "published_at": timezone.now(),
            },
        )
        index_public_page(about_page)

        admissions_page, _ = PublicPage.objects.update_or_create(
            tenant=tenant,
            slug="admissions",
            defaults={
                "title": "Admissions",
                "summary": "Admission link, important dates, notices, brochure and contact information for local smoke testing.",
                "page_type_key": "admission_page",
                "content_body": "Admissions information for the local demo tenant. This is informational only and does not create an applicant workflow.",
                "structured_content": {
                    "session": "Admissions 2026-27",
                    "overview": "Use this demo page to verify the public admissions route, admission notices, brochure/document links and contact information. Applicant accounts, merit list, verification, payment and counselling workflows are intentionally outside the website-builder scope.",
                    "admission_link": "https://example.edu/admissions",
                    "eligibility": "Eligibility and programme-specific instructions should be published by the institution.",
                    "process": "Read the public notice, open the official admission link, download the brochure and contact the admission office for support.",
                    "prospectus": {
                        "title": "Demo academic calendar / brochure placeholder",
                        "url": f"/media/{public_calendar_asset.storage_path}" if public_calendar_asset.storage_path else "",
                    },
                    "important_dates": [
                        {"title": "Applications open", "date": str(timezone.localdate())},
                        {"title": "Last date for application", "date": str(timezone.localdate() + timedelta(days=30))},
                    ],
                    "links": [
                        {"title": "Admission notices", "url": f"/{tenant.slug}/notices?notice_type=admission"},
                        {"title": "Contact office", "url": f"/{tenant.slug}/contact"},
                    ],
                    "contact_person": "Demo HEI Admission Helpdesk",
                    "contact_email": "admission@demohei.local",
                    "contact_phone": "+91-7000000000",
                    "office_hours": "10:30 AM to 5:00 PM on working days",
                },
                "layout": {"template": "admission_page", "scope": "information_only"},
                "seo_title": "Admissions | Demo HEI",
                "seo_description": "Admission link, dates, notices, brochure and contact information for Demo HEI.",
                "status": ContentStatus.PUBLISHED,
                "published_at": timezone.now(),
            },
        )
        index_public_page(admissions_page)

        welcome_notice, _ = Notice.objects.update_or_create(
            tenant=tenant,
            title="Welcome to the Demo HEI Portal",
            defaults={
                "category": notice_categories["general"],
                "body": "This notice confirms that the local SaaS foundation is running.",
                "notice_type": Notice.NoticeType.ANNOUNCEMENT,
                "status": ContentStatus.PUBLISHED,
                "is_urgent": True,
                "show_in_ticker": True,
                "published_at": timezone.now(),
            },
        )
        index_notice(welcome_notice)
        admission_notice, _ = Notice.objects.update_or_create(
            tenant=tenant,
            title="Demo admissions information available",
            defaults={
                "category": notice_categories["admissions"],
                "body": "This local notice verifies the informational admissions public flow without enabling admission ERP.",
                "notice_type": Notice.NoticeType.ADMISSION,
                "status": ContentStatus.PUBLISHED,
                "is_urgent": False,
                "show_in_ticker": True,
                "published_at": timezone.now(),
            },
        )
        index_notice(admission_notice)
        ContactDirectoryEntry.objects.update_or_create(
            tenant=tenant,
            email="contact@demohei.local",
            defaults={
                "name": "Demo HEI Helpdesk",
                "designation": "Office",
                "department_name": "Administration",
                "phone": "+91-7000000000",
                "sequence": 1,
            },
        )
        PublicNavigationItem.objects.filter(
            tenant=tenant,
            label="Contact",
            url__in=["#contact", "/contact"],
        ).delete()
        for sequence, label, url, link_type in [
            (1, "Home", "/demo", PublicNavigationItem.LinkType.INTERNAL),
            (2, "Admissions", "/demo/admissions", PublicNavigationItem.LinkType.INTERNAL),
            (3, "UGC Disclosures", "/demo/disclosures", PublicNavigationItem.LinkType.INTERNAL),
            (4, "Notices", "/demo/notices", PublicNavigationItem.LinkType.INTERNAL),
            (5, "Documents", "/demo/documents", PublicNavigationItem.LinkType.INTERNAL),
            (6, "Gallery", "/demo/gallery", PublicNavigationItem.LinkType.INTERNAL),
            (7, "Search", "/demo/search", PublicNavigationItem.LinkType.INTERNAL),
            (8, "Contact", "/demo/contact", PublicNavigationItem.LinkType.INTERNAL),
        ]:
            PublicNavigationItem.objects.update_or_create(
                tenant=tenant,
                label=label,
                url=url,
                defaults={
                    "sequence": sequence,
                    "link_type": link_type,
                    "is_active": True,
                    "opens_new_tab": False,
                },
            )
        self._sync_gallery_data(tenant)
        self._sync_reusable_blocks(tenant)


    def _sync_notice_categories(self, tenant):
        categories = {}
        for sequence, key, name, audience in [
            (1, "general", "General Notices", NoticeCategory.Audience.PUBLIC),
            (2, "admissions", "Admission Notices", NoticeCategory.Audience.APPLICANT),
            (3, "examinations", "Examination Notices", NoticeCategory.Audience.STUDENT),
            (4, "tenders", "Tenders and Procurement", NoticeCategory.Audience.PUBLIC),
        ]:
            category, _ = NoticeCategory.objects.update_or_create(
                tenant=tenant,
                key=key,
                defaults={
                    "name": name,
                    "audience": audience,
                    "description": f"Demo configurable {name.lower()} category.",
                    "show_in_public_filters": True,
                    "sequence": sequence,
                    "is_active": True,
                },
            )
            categories[key] = category
        return categories

    def _sync_document_categories(self, tenant):
        categories = {}
        for sequence, key, name, audience, public_by_default in [
            (1, "academic-calendar", "Academic Calendar", DocumentCategory.Audience.PUBLIC, True),
            (2, "syllabus", "Syllabus", DocumentCategory.Audience.STUDENT, True),
            (3, "statutory", "Statutory Documents", DocumentCategory.Audience.COMPLIANCE, True),
            (4, "forms", "Forms and Downloads", DocumentCategory.Audience.PUBLIC, True),
        ]:
            category, _ = DocumentCategory.objects.update_or_create(
                tenant=tenant,
                key=key,
                defaults={
                    "name": name,
                    "audience": audience,
                    "description": f"Demo configurable {name.lower()} category.",
                    "public_by_default": public_by_default,
                    "sequence": sequence,
                    "is_active": True,
                },
            )
            categories[key] = category
        return categories

    def _sync_public_document_library(self, tenant, categories):
        category = categories["academic-calendar"]
        asset, _ = FileAsset.objects.update_or_create(
            tenant=tenant,
            original_filename="demo-academic-calendar.txt",
            defaults={
                "category": category,
                "mime_type": "text/plain",
                "size_bytes": 0,
                "visibility": FileAsset.Visibility.PUBLIC,
                "metadata": {"title": "Demo academic calendar", "category": category.key, "public_label": category.name},
            },
        )
        content = b"Demo HEI Academic Calendar\nAdmissions, semester teaching, examination, and result publication milestones are configurable per tenant.\n"
        desired_path = build_storage_path(asset, FileAsset.Visibility.PUBLIC)
        if not default_storage.exists(desired_path):
            saved_path = default_storage.save(desired_path, ContentFile(content))
            asset.storage_path = saved_path
            asset.size_bytes = len(content)
            asset.save(update_fields=["storage_path", "size_bytes", "updated_at"])
        elif asset.storage_path != desired_path or asset.size_bytes != len(content):
            asset.storage_path = desired_path
            asset.size_bytes = len(content)
            asset.save(update_fields=["storage_path", "size_bytes", "updated_at"])
        from apps.search.services import index_public_document
        index_public_document(asset)
        return asset


    def _sync_admissions_payment_data(self, tenant, admin_user):
        program = Program.objects.get(tenant=tenant, code="BSC-PHY")
        session, _ = AdmissionSession.objects.update_or_create(
            tenant=tenant,
            name="Admissions 2026-27",
            defaults={
                "academic_year": "2026-27",
                "status": AdmissionSession.Status.OPEN,
                "start_date": timezone.localdate(),
                "end_date": timezone.localdate() + timedelta(days=30),
            },
        )
        AdmissionProgramOffering.objects.update_or_create(
            tenant=tenant,
            session=session,
            program=program,
            defaults={"seats": 60, "eligibility": "Class 12 with science stream or equivalent."},
        )
        form, _ = ApplicationForm.objects.update_or_create(
            tenant=tenant,
            session=session,
            name="UG Application Form",
            defaults={"status": ApplicationForm.Status.ACTIVE},
        )
        for sequence, key, label, field_type, required in [
            (1, "father_name", "Father's Name", ApplicationFormField.FieldType.TEXT, True),
            (2, "category", "Category", ApplicationFormField.FieldType.SELECT, True),
            (3, "last_exam_percentage", "Last Exam Percentage", ApplicationFormField.FieldType.NUMBER, True),
        ]:
            options = ["General", "OBC", "SC", "ST", "EWS"] if key == "category" else []
            ApplicationFormField.objects.update_or_create(
                tenant=tenant,
                form=form,
                field_key=key,
                defaults={
                    "label": label,
                    "field_type": field_type,
                    "is_required": required,
                    "options": options,
                    "sequence": sequence,
                },
            )
        FeeHead.objects.update_or_create(
            tenant=tenant,
            code="APP_FEE",
            defaults={"name": "Application Fee", "amount_paise": 50000, "is_active": True},
        )
        applicant = self._ensure_user("demo-applicant@example.com", "Demo Applicant")
        Application.objects.update_or_create(
            tenant=tenant,
            application_number="APP-DEMO-0001",
            defaults={
                "session": session,
                "program": program,
                "applicant_user": applicant,
                "status": Application.Status.DRAFT,
                "form_data": {
                    "father_name": "Demo Parent",
                    "category": "General",
                    "last_exam_percentage": "78.5",
                },
            },
        )
        TenantPaymentSettings.objects.update_or_create(
            tenant=tenant,
            gateway_code="mock",
            defaults={"config": {"webhook_secret": "local-demo-secret"}, "is_enabled": True},
        )
        self._sync_demo_subscription(tenant)

    def _sync_demo_subscription(self, tenant):
        plan = SubscriptionPlan.objects.filter(code="starter", status=SubscriptionPlan.Status.ACTIVE).first()
        if plan is None:
            return
        subscription = TenantSubscription.objects.filter(tenant=tenant, plan=plan).order_by("-created_at").first()
        defaults = {
            "status": TenantSubscription.Status.TRIALING,
            "billing_cycle": TenantSubscription.BillingCycle.MANUAL,
            "starts_at": timezone.now(),
            "current_period_start": timezone.now(),
            "trial_ends_at": timezone.now() + timedelta(days=90),
            "manual_billing_notes": "Local demo subscription seeded for dashboard and billing smoke checks.",
            "metadata": {"source": "seed_demo_local", "local_only": True},
        }
        if subscription is None:
            TenantSubscription.objects.create(tenant=tenant, plan=plan, **defaults)
        else:
            for field, value in defaults.items():
                setattr(subscription, field, value)
            subscription.save(update_fields=[*defaults.keys(), "updated_at"])


    def _sync_exam_data(self, tenant):
        program = Program.objects.get(tenant=tenant, code="BSC-PHY")
        session, _ = ExamSession.objects.update_or_create(
            tenant=tenant,
            name="B.Sc. Semester Exam June 2026",
            academic_year="2025-26",
            defaults={
                "exam_type": ExamSession.ExamType.SEMESTER,
                "status": ExamSession.Status.SCHEDULED,
                "start_date": timezone.localdate() + timedelta(days=10),
                "end_date": timezone.localdate() + timedelta(days=20),
            },
        )
        centre, _ = ExamCentre.objects.update_or_create(
            tenant=tenant,
            code="DEMO-CENTRE",
            defaults={
                "name": "Demo HEI Main Exam Centre",
                "address": "Demo Campus, Chhatarpur, Madhya Pradesh",
                "is_active": True,
            },
        )
        room, _ = ExamRoom.objects.update_or_create(
            tenant=tenant,
            centre=centre,
            room_number="R-101",
            defaults={"building": "Main Block", "floor": "Ground", "capacity": 40, "is_active": True},
        )
        entry, _ = ExamTimetableEntry.objects.update_or_create(
            tenant=tenant,
            session=session,
            paper_code="PHY-201",
            exam_date=timezone.localdate() + timedelta(days=10),
            start_time="10:00",
            defaults={
                "program": program,
                "course_code": "BSC-PHY-SEM2",
                "course_title": "B.Sc. Physics Semester II",
                "paper_title": "Mechanics and Properties of Matter",
                "paper_type": ExamTimetableEntry.PaperType.THEORY,
                "end_time": "13:00",
                "max_marks": 80,
                "min_marks": 27,
            },
        )
        candidates = []
        for sequence, roll_number, full_name in [
            (1, "DEMO2026001", "Demo Student One"),
            (2, "DEMO2026002", "Demo Student Two"),
            (3, "DEMO2026003", "Demo Student Three"),
        ]:
            candidate, _ = ExamCandidate.objects.update_or_create(
                tenant=tenant,
                session=session,
                roll_number=roll_number,
                defaults={
                    "program": program,
                    "enrollment_number": f"ENR-{roll_number[-4:]}",
                    "full_name": full_name,
                    "status": ExamCandidate.Status.REGULAR,
                },
            )
            candidates.append((sequence, candidate))
        for sequence, candidate in candidates:
            SeatAssignment.objects.update_or_create(
                tenant=tenant,
                timetable_entry=entry,
                candidate=candidate,
                defaults={
                    "room": room,
                    "seat_label": f"A-{sequence}",
                    "row_number": 1,
                    "column_number": sequence,
                    "sequence": sequence,
                },
            )
        InvigilationAssignment.objects.update_or_create(
            tenant=tenant,
            timetable_entry=entry,
            room=room,
            staff_name="Dr. Demo Invigilator",
            role=InvigilationAssignment.Role.INVIGILATOR,
            defaults={"designation": "Assistant Professor"},
        )

    def _sync_gallery_data(self, tenant):
        album, _ = GalleryAlbum.objects.update_or_create(
            tenant=tenant,
            slug="campus",
            defaults={
                "title": "Campus Gallery",
                "description": "Sample public gallery album for local testing.",
                "status": "published",
            },
        )
        gallery_category = DocumentCategory.objects.filter(tenant=tenant, key="forms").first()
        asset, _ = FileAsset.objects.update_or_create(
            tenant=tenant,
            original_filename="demo-campus.svg",
            defaults={
                "category": gallery_category,
                "mime_type": "image/svg+xml",
                "size_bytes": 0,
                "visibility": FileAsset.Visibility.PUBLIC,
                "metadata": {"title": "Demo campus image", "category": "gallery"},
            },
        )
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">'
            '<rect width="1200" height="675" fill="#e0f2fe"/>'
            '<rect x="160" y="260" width="880" height="260" rx="18" fill="#1e3a8a"/>'
            '<rect x="220" y="320" width="120" height="90" fill="#bfdbfe"/>'
            '<rect x="390" y="320" width="120" height="90" fill="#bfdbfe"/>'
            '<rect x="560" y="320" width="120" height="90" fill="#bfdbfe"/>'
            '<rect x="730" y="320" width="120" height="90" fill="#bfdbfe"/>'
            '<rect x="900" y="320" width="80" height="200" fill="#0f172a"/>'
            '<text x="600" y="170" text-anchor="middle" font-family="Arial" font-size="64" font-weight="700" fill="#0f172a">Demo HEI Campus</text>'
            '<text x="600" y="590" text-anchor="middle" font-family="Arial" font-size="34" fill="#334155">Local gallery sample</text>'
            '</svg>'
        ).encode("utf-8")
        desired_path = build_storage_path(asset, FileAsset.Visibility.PUBLIC)
        if not default_storage.exists(desired_path):
            saved_path = default_storage.save(desired_path, ContentFile(svg))
            asset.storage_path = saved_path
            asset.size_bytes = len(svg)
            asset.save(update_fields=["storage_path", "size_bytes", "updated_at"])
        elif asset.storage_path != desired_path or asset.size_bytes != len(svg):
            asset.storage_path = desired_path
            asset.size_bytes = len(svg)
            asset.save(update_fields=["storage_path", "size_bytes", "updated_at"])
        GalleryImage.objects.update_or_create(
            tenant=tenant,
            album=album,
            file_asset=asset,
            defaults={"caption": "Demo campus building", "sequence": 1},
        )

    def _sync_reusable_blocks(self, tenant):
        campus_asset = FileAsset.objects.filter(tenant=tenant, original_filename="demo-campus.svg").first()
        principal_block, _ = ReusableContentBlock.objects.update_or_create(
            tenant=tenant,
            block_key="principal-message",
            defaults={
                "title": "Principal's Message",
                "block_type": ReusableContentBlock.BlockType.AUTHORITY_MESSAGE,
                "summary": "Reusable authority message block for homepage and about pages.",
                "content": {
                    "person_name": "Demo Principal",
                    "designation": "Principal",
                    "message": "Welcome to Demo HEI. This block can be reused across the public website without recoding templates.",
                    "image_asset_id": str(campus_asset.id) if campus_asset else "",
                },
                "style": {"tone": "blue", "layout": "message-card"},
                "status": ReusableContentBlock.BlockStatus.READY,
                "is_active": True,
            },
        )
        stats_block, _ = ReusableContentBlock.objects.update_or_create(
            tenant=tenant,
            block_key="institution-statistics",
            defaults={
                "title": "Institution Statistics",
                "block_type": ReusableContentBlock.BlockType.STATISTICS,
                "summary": "Reusable numbers block for homepage and overview pages.",
                "content": {
                    "stats": [
                        {"label": "Students", "value": "2,500+"},
                        {"label": "Faculty", "value": "120+"},
                        {"label": "Programmes", "value": "35+"},
                    ]
                },
                "style": {"tone": "emerald", "layout": "stat-grid"},
                "status": ReusableContentBlock.BlockStatus.READY,
                "is_active": True,
            },
        )
        if campus_asset:
            principal_block.linked_assets.set([campus_asset])
        stats_block.linked_assets.clear()

    def _publish_demo_disclosures(self, tenant, officer, approver):
        self._publish_item(
            tenant,
            "UGC-A-01",
            officer,
            approver,
            title="About Demo Higher Education Institution",
            content_body=(
                "Demo Higher Education Institution is a local testing tenant for the "
                "multi-tenant HEI SaaS platform. This item demonstrates the UGC "
                "public self-disclosure workflow from draft to publication."
            ),
        )
        self._publish_item(
            tenant,
            "UGC-J-01",
            officer,
            approver,
            title="Contact Us",
            content_body="Phone: +91-7000000000\nEmail: contact@demohei.local\nAddress: Demo Campus, Chhatarpur, Madhya Pradesh",
        )

    def _publish_item(self, tenant, code, officer, approver, *, title, content_body):
        item = TenantDisclosureItem.objects.get(tenant=tenant, definition__code=code)
        if item.next_review_due_at is None:
            item.next_review_due_at = timezone.now() + timedelta(days=7)
            item.save(update_fields=["next_review_due_at", "updated_at"])
        if item.status == TenantDisclosureItem.Status.PUBLISHED and item.current_version_id:
            return
        upsert_draft(item, officer, {"title": title, "content_body": content_body})
        submit(item, officer)
        approve(item, approver)
        publish(item, approver)
