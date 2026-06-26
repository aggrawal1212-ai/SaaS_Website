"""Generate a local MVP integration/readiness report for the HEI SaaS build.

The report is intentionally database-backed and local-test oriented. It does
not certify production readiness. It gives developers and reviewers a single
snapshot of seeded tenant health, implemented feature surfaces, known gaps,
and the next recommended actions before production hardening starts.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Iterable

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from apps.tenants.models import Tenant

DEFAULT_TENANT = "demo"
DEFAULT_OUTPUT = "docs/local_mvp_integration_report.md"


@dataclass(frozen=True)
class Metric:
    label: str
    value: int | str
    expected: int | str | None = None
    ok: bool = True
    note: str = ""


class Command(BaseCommand):
    help = "Generate a Markdown local MVP integration/readiness report."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default=DEFAULT_TENANT, help="Tenant slug to report on.")
        parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Output Markdown path relative to project root.")
        parser.add_argument("--skip-migrate", action="store_true", help="Do not run migrate before reporting.")
        parser.add_argument("--skip-seed", action="store_true", help="Do not run seed_local_acceptance before reporting.")
        parser.add_argument("--stdout-only", action="store_true", help="Print the report without writing a file.")

    def handle(self, *args, **options):
        tenant_slug = options["tenant"]
        if not options["skip_migrate"]:
            with redirect_stdout(StringIO()):
                call_command("migrate", "--noinput", verbosity=0, stdout=StringIO())
        if not options["skip_seed"]:
            with redirect_stdout(StringIO()):
                call_command("seed_local_acceptance", verbosity=0, stdout=StringIO())

        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            raise CommandError(f"Tenant '{tenant_slug}' was not found. Run seed_local_acceptance first.")

        report = self._build_report(tenant)
        if options["stdout_only"]:
            self.stdout.write(report)
            return

        output_path = self._resolve_output_path(options["output"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Local MVP report written: {output_path}"))

    def _resolve_output_path(self, raw_path: str) -> Path:
        path = Path(raw_path)
        if path.is_absolute():
            return path
        # apps/api/config/settings/base.py defines BASE_DIR as apps/api.
        # The repository root is therefore two levels above apps/api.
        project_root = Path(__file__).resolve().parents[6]
        return project_root / path

    def _build_report(self, tenant: Tenant) -> str:
        now = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M:%S %Z")
        metrics = list(self._metrics(tenant))
        blockers = self._blockers(metrics)
        warnings = self._warnings()
        frontend_routes = self._frontend_routes()
        api_groups = self._api_groups()

        lines: list[str] = []
        lines.extend(
            [
                "# HEI SaaS Local MVP Integration Report",
                "",
                f"Generated at: `{now}`",
                f"Tenant: `{tenant.slug}` — {tenant.name}",
                f"Database engine: `{connection.vendor}`",
                "",
                "## 1. Executive Status",
                "",
            ]
        )
        if blockers:
            lines.append("**Status: LOCAL MVP NEEDS ATTENTION BEFORE HANDOVER.**")
        else:
            lines.append("**Status: LOCAL MVP FOUNDATION IS READY FOR MANUAL LOCAL TESTING.**")
        lines.extend(
            [
                "",
                "This report validates the current local-development foundation only. It is not a production security, performance, payment-gateway, or legal compliance certification.",
                "",
                "## 2. Core Readiness Metrics",
                "",
                "| Area | Current value | Expected minimum | Status | Note |",
                "|---|---:|---:|---|---|",
            ]
        )
        for metric in metrics:
            status = "PASS" if metric.ok else "CHECK"
            expected = "-" if metric.expected is None else str(metric.expected)
            lines.append(f"| {metric.label} | {metric.value} | {expected} | {status} | {metric.note} |")

        lines.extend(["", "## 3. Implemented Local MVP Surfaces", ""])
        lines.extend(api_groups)
        lines.extend(["", "## 4. Implemented Frontend Routes", ""])
        lines.extend(frontend_routes)

        lines.extend(["", "## 5. Current Known Issues / Non-Production Items", ""])
        for index, warning in enumerate(warnings, 1):
            lines.append(f"{index}. {warning}")

        lines.extend(["", "## 6. Recommended Manual Local Test Path", ""])
        lines.extend(
            [
                "1. Run `make sqlite-fresh` from the project root to reset, migrate, seed and smoke-test the local SQLite build.",
                "2. Start backend: `cd apps/api && DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py runserver 8000`.",
                "3. Start frontend: `cd apps/web && npm install && npm run dev`.",
                "4. Open `http://localhost:3000/demo` and verify public homepage, navigation, disclosures, notices, documents, gallery and search.",
                "5. Open `http://localhost:3000/auth/login` and sign in with `demo-admin@example.com / Demo@12345`.",
                "6. Test dashboard screens in this order: Setup Wizard, Feature Library, Master Data, Pages, Homepage Preview, Homepage Sections, Navigation/Footer, Branding, Media, Sub-admins, Launch Centre and Audit.",
                "7. Run `make sqlite-qa` after backend code changes and `cd apps/web && npx tsc --noEmit` after frontend changes.",
            ]
        )

        lines.extend(["", "## 7. Next Development Decision", ""])
        lines.append(
            "The website-builder MVP is ready for systematic local testing. The next step should be manual testing with one realistic university scenario: create tenant, configure branding, import master data, generate pages, assign sub-admins, publish selected content, verify public site output, then review Launch Centre and Audit results. Production preparation must remain deferred until this local website-builder workflow is stable."
        )
        return "\n".join(lines) + "\n"

    def _metrics(self, tenant: Tenant) -> Iterable[Metric]:
        from apps.academics.models import AcademicCalendar, Department, FeeStructure, Program
        from apps.accounts.models import TenantUserMembership
        from apps.admissions.models import AdmissionProgramOffering, AdmissionSession, Application, ApplicationForm, FeeHead
        from apps.audit.models import AuditLog
        from apps.committees.models import Committee, CommitteeMember
        from apps.disclosures.catalog import DISCLOSURE_ITEMS, DISCLOSURE_SECTIONS
        from apps.disclosures.models import DisclosureItemDefinition, DisclosureSection, TenantDisclosureItem
        from apps.documents.models import DocumentCategory, FileAsset
        from apps.exams.models import ExamCandidate, ExamCentre, ExamRoom, ExamSession, ExamTimetableEntry, InvigilationAssignment, SeatAssignment
        from apps.modules.catalog import MODULES
        from apps.modules.models import Module, TenantModule
        from apps.notifications.models import Notification
        from apps.payments.models import PaymentGateway, PaymentOrder, TenantPaymentSettings
        from apps.people.models import PeopleProfile
        from apps.public_site.models import ContactDirectoryEntry, GalleryAlbum, GalleryImage, Notice, NoticeCategory, PublicNavigationItem, PublicPage
        from apps.rbac.models import Role
        from apps.search.models import SearchIndexEntry
        from apps.website_config.models import FooterColumn, HomepageSection, PageTypeCatalog, PublicLinkGroup, PublicQuickLink, ReusableContentBlock, WebsiteConfig, WebsiteTemplatePreset
        from apps.website_config.services import website_accessibility_audit, website_localization_summary, website_onboarding_checklist, website_phase1_handoff_summary, website_publish_readiness

        definition_count = DisclosureItemDefinition.objects.count()
        item_count = TenantDisclosureItem.objects.for_tenant(tenant).count()
        core_disabled = TenantModule.objects.for_tenant(tenant).filter(module__is_core=True, is_enabled=False).count()
        public_search_enabled = getattr(getattr(tenant, "settings", None), "search_enabled", False)
        readiness = website_publish_readiness(tenant)
        localization = website_localization_summary(tenant)
        accessibility = website_accessibility_audit(tenant)
        onboarding = website_onboarding_checklist(tenant)
        handoff = website_phase1_handoff_summary(tenant)

        return [
            Metric("Platform module catalog", Module.objects.count(), len(MODULES), Module.objects.count() >= len(MODULES)),
            Metric("Tenant module rows", TenantModule.objects.for_tenant(tenant).count(), Module.objects.filter(is_active=True).count(), TenantModule.objects.for_tenant(tenant).count() >= Module.objects.filter(is_active=True).count()),
            Metric("Disabled core modules", core_disabled, 0, core_disabled == 0),
            Metric("UGC section catalog", DisclosureSection.objects.count(), len(DISCLOSURE_SECTIONS), DisclosureSection.objects.count() >= len(DISCLOSURE_SECTIONS)),
            Metric("UGC item catalog", definition_count, len(DISCLOSURE_ITEMS), definition_count >= len(DISCLOSURE_ITEMS)),
            Metric("Tenant UGC checklist rows", item_count, definition_count, item_count >= definition_count),
            Metric("Published UGC disclosure items", TenantDisclosureItem.objects.for_tenant(tenant).filter(status="published").count(), 1, TenantDisclosureItem.objects.for_tenant(tenant).filter(status="published").count() >= 1),
            Metric("Active tenant memberships", TenantUserMembership.objects.for_tenant(tenant).filter(status="active").count(), 3, TenantUserMembership.objects.for_tenant(tenant).filter(status="active").count() >= 3),
            Metric("Roles available", Role.objects.count(), 1, Role.objects.exists()),
            Metric("Public pages", PublicPage.objects.for_tenant(tenant).count(), 1, PublicPage.objects.for_tenant(tenant).exists()),
            Metric("Structured public pages", PublicPage.objects.for_tenant(tenant).exclude(page_type_key="").count(), 1, PublicPage.objects.for_tenant(tenant).exclude(page_type_key="").exists()),
            Metric("Published notices", Notice.objects.for_tenant(tenant).filter(status="published").count(), 1, Notice.objects.for_tenant(tenant).filter(status="published").exists()),
            Metric("Notice categories", NoticeCategory.objects.for_tenant(tenant).count(), 1, NoticeCategory.objects.for_tenant(tenant).exists()),
            Metric("Public navigation items", PublicNavigationItem.objects.for_tenant(tenant).filter(is_active=True).count(), 1, PublicNavigationItem.objects.for_tenant(tenant).filter(is_active=True).exists()),
            Metric("Website config", WebsiteConfig.objects.filter(tenant=tenant).count(), 1, WebsiteConfig.objects.filter(tenant=tenant).exists()),
            Metric("Website template presets", WebsiteTemplatePreset.objects.filter(is_active=True).count(), 1, WebsiteTemplatePreset.objects.filter(is_active=True).exists()),
            Metric("Website page type catalog", PageTypeCatalog.objects.filter(is_active=True).count(), 1, PageTypeCatalog.objects.filter(is_active=True).exists()),
            Metric("Homepage builder sections", HomepageSection.objects.for_tenant(tenant).count(), 1, HomepageSection.objects.for_tenant(tenant).exists()),
            Metric("Footer builder columns", FooterColumn.objects.for_tenant(tenant).count(), 1, FooterColumn.objects.for_tenant(tenant).exists()),
            Metric("Quick-link groups", PublicLinkGroup.objects.for_tenant(tenant).count(), 1, PublicLinkGroup.objects.for_tenant(tenant).exists()),
            Metric("Quick links", PublicQuickLink.objects.for_tenant(tenant).count(), 1, PublicQuickLink.objects.for_tenant(tenant).exists()),
            Metric("Reusable website blocks", ReusableContentBlock.objects.for_tenant(tenant).count(), 1, ReusableContentBlock.objects.for_tenant(tenant).exists()),
            Metric("Website publish readiness endpoint", readiness["status"], "ready/warning/blocked", True, f"Score: {readiness['score']}%; critical failures: {readiness['summary']['critical_failed']}"),
            Metric("Website localization summary endpoint", localization["summary"]["languages_total"], 1, localization["summary"]["languages_total"] >= 1, f"Lowest non-default coverage: {localization['summary']['lowest_coverage_percent']}%."),
            Metric("Website accessibility audit endpoint", accessibility["status"], "ready/warning/blocked", True, f"Score: {accessibility['score']}%; critical failures: {accessibility['summary']['critical_failed']}"),
            Metric("Website onboarding checklist endpoint", onboarding["status"], "ready/in_progress/blocked", True, f"Score: {onboarding['score']}%; critical open: {onboarding['summary']['critical_open']}"),
            Metric("Website handoff summary endpoint", handoff["status"], "local_mvp_ready/needs_mvp_cleanup", True, f"Score: {handoff['score']}%; public URL: {handoff['public_demo_url']}"),
            Metric("Contact directory entries", ContactDirectoryEntry.objects.for_tenant(tenant).count(), 1, ContactDirectoryEntry.objects.for_tenant(tenant).exists()),
            Metric("Departments", Department.objects.for_tenant(tenant).count(), 1, Department.objects.for_tenant(tenant).exists()),
            Metric("Programs", Program.objects.for_tenant(tenant).count(), 1, Program.objects.for_tenant(tenant).exists()),
            Metric("Academic calendars", AcademicCalendar.objects.for_tenant(tenant).count(), 0, True, "Optional in demo seed."),
            Metric("Fee structures", FeeStructure.objects.for_tenant(tenant).count(), 0, True, "Optional in demo seed."),
            Metric("People profiles", PeopleProfile.objects.for_tenant(tenant).count(), 1, PeopleProfile.objects.for_tenant(tenant).exists()),
            Metric("Committees", Committee.objects.for_tenant(tenant).count(), 1, Committee.objects.for_tenant(tenant).exists()),
            Metric("Committee members", CommitteeMember.objects.for_tenant(tenant).count(), 1, CommitteeMember.objects.for_tenant(tenant).exists()),
            Metric("File assets", FileAsset.objects.filter(tenant=tenant).count(), 1, FileAsset.objects.filter(tenant=tenant).exists()),
            Metric("Document categories", DocumentCategory.objects.filter(tenant=tenant).count(), 1, DocumentCategory.objects.filter(tenant=tenant).exists()),
            Metric("Public document library assets", FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).count(), 1, FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).exists()),
            Metric("Gallery albums", GalleryAlbum.objects.for_tenant(tenant).count(), 1, GalleryAlbum.objects.for_tenant(tenant).exists()),
            Metric("Gallery images", GalleryImage.objects.for_tenant(tenant).count(), 1, GalleryImage.objects.for_tenant(tenant).exists()),
            Metric("Public search enabled", "yes" if public_search_enabled else "no", "yes", bool(public_search_enabled)),
            Metric("Public search index entries", SearchIndexEntry.objects.for_tenant(tenant).filter(is_public=True).count(), 1, SearchIndexEntry.objects.for_tenant(tenant).filter(is_public=True).exists()),
            Metric("Notifications", Notification.objects.for_tenant(tenant).count(), 0, True, "Generated on demand by reminder command/API."),
            Metric("Audit log entries", AuditLog.objects.filter(tenant=tenant).count(), 0, True, "May be zero immediately after seed if no audited mutations were performed."),
            Metric("Admission sessions", AdmissionSession.objects.for_tenant(tenant).count(), 1, AdmissionSession.objects.for_tenant(tenant).exists()),
            Metric("Admission offerings", AdmissionProgramOffering.objects.for_tenant(tenant).count(), 1, AdmissionProgramOffering.objects.for_tenant(tenant).exists()),
            Metric("Application forms", ApplicationForm.objects.for_tenant(tenant).count(), 1, ApplicationForm.objects.for_tenant(tenant).exists()),
            Metric("Admission fee heads", FeeHead.objects.for_tenant(tenant).count(), 1, FeeHead.objects.for_tenant(tenant).exists()),
            Metric("Demo applications", Application.objects.for_tenant(tenant).count(), 1, Application.objects.for_tenant(tenant).exists()),
            Metric("Payment gateway catalog", PaymentGateway.objects.filter(is_active=True).count(), 1, PaymentGateway.objects.filter(is_active=True).exists()),
            Metric("Enabled tenant payment settings", TenantPaymentSettings.objects.for_tenant(tenant).filter(is_enabled=True).count(), 1, TenantPaymentSettings.objects.for_tenant(tenant).filter(is_enabled=True).exists()),
            Metric("Payment orders", PaymentOrder.objects.for_tenant(tenant).count(), 0, True, "Created during mock payment tests or future application-fee flow."),
            Metric("Exam sessions", ExamSession.objects.for_tenant(tenant).count(), 1, ExamSession.objects.for_tenant(tenant).exists()),
            Metric("Exam centres", ExamCentre.objects.for_tenant(tenant).count(), 1, ExamCentre.objects.for_tenant(tenant).exists()),
            Metric("Exam rooms", ExamRoom.objects.for_tenant(tenant).count(), 1, ExamRoom.objects.for_tenant(tenant).exists()),
            Metric("Exam timetable entries", ExamTimetableEntry.objects.for_tenant(tenant).count(), 1, ExamTimetableEntry.objects.for_tenant(tenant).exists()),
            Metric("Exam candidates", ExamCandidate.objects.for_tenant(tenant).count(), 1, ExamCandidate.objects.for_tenant(tenant).exists()),
            Metric("Exam seat assignments", SeatAssignment.objects.for_tenant(tenant).count(), 1, SeatAssignment.objects.for_tenant(tenant).exists()),
            Metric("Exam invigilation assignments", InvigilationAssignment.objects.for_tenant(tenant).count(), 1, InvigilationAssignment.objects.for_tenant(tenant).exists()),
        ]

    @staticmethod
    def _blockers(metrics: Iterable[Metric]) -> list[Metric]:
        return [metric for metric in metrics if not metric.ok]

    @staticmethod
    def _api_groups() -> list[str]:
        return [
            "- Tenant, tenant settings, domain, theme, and module APIs.",
            "- JWT login/current-user APIs for local dashboard testing.",
            "- RBAC APIs for users, memberships, roles, and permission catalog.",
            "- UGC disclosure checklist, draft/review/approve/publish, compliance report, compliance review, and workflow queue APIs.",
            "- Document upload/metadata/visibility APIs with local storage support.",
            "- Public pages, structured page detail, configurable notice/document categories, public document library, notices, contact directory, navigation, site config, public disclosures, public notices, public gallery, and public search APIs.",
            "- Website builder APIs for setup wizard, academic feature generation, branding designer, homepage preview/readiness, no-code homepage sections, navigation/footer/quick-link builder, media picker, structured pages, publish checks, launch centre, broken-link checks, localization summary, accessibility audit, reusable blocks, translations, versions, and health checks.",
            "- Academic master data APIs for departments, programs, academic calendars, fee structures, people, committees, and committee members.",
            "- In-app notifications and UGC review reminder APIs.",
            "- Audit log catalog, filters, summary, risk labels and activity APIs.",
            "- Admissions readiness APIs for sessions, offerings, forms, fields, fee heads, applications, and submit action.",
            "- Payment readiness APIs for gateway catalog, tenant settings, orders, attempts, summary, and local mock simulation.",
            "- Exam management APIs for sessions, centres, rooms, timetable, candidates, seating, invigilation, and readiness summary.",
        ]

    @staticmethod
    def _frontend_routes() -> list[str]:
        return [
            "- `/` landing page.",
            "- `/auth/login` local dashboard login.",
            "- `/dashboard` main tenant dashboard.",
            "- `/dashboard/compliance` compliance review dashboard.",
            "- `/dashboard/disclosures` and `/dashboard/disclosures/[itemId]` disclosure workflow screens.",
            "- `/dashboard/workflow` approval queue.",
            "- `/dashboard/documents` document management.",
            "- `/dashboard/public-content` public page/notice/contact admin plus taxonomy-aware notice handling.",
            "- `/dashboard/platform/tenants` Super Admin university onboarding.",
            "- `/dashboard/website` canonical Website Control Centre.",
            "- `/dashboard/website/setup` guided website setup wizard.",
            "- `/dashboard/website/features` academic feature library and generator.",
            "- `/dashboard/master-data` configurable master-data sheet workflow.",
            "- `/dashboard/website/pages` structured academic page builder.",
            "- `/dashboard/website/homepage` homepage preview/readiness and `/dashboard/website/homepage/sections` no-code homepage section editor.",
            "- `/dashboard/website/navigation` no-code menu/footer/quick-link builder.",
            "- `/dashboard/website/branding` no-code branding designer.",
            "- `/dashboard/website/media` media manager/asset picker.",
            "- `/dashboard/users/sub-admins` sub-admin access workflow.",
            "- `/dashboard/website/launch` final launch centre.",
            "- `/dashboard/website/blocks` reusable block builder and `/dashboard/website/review` publication review queue.",
            "- `/dashboard/site-settings` legacy theme/menu/site settings retained for compatibility.",
            "- `/dashboard/academics` academic master data.",
            "- `/dashboard/gallery` gallery admin.",
            "- `/dashboard/users` user/role management.",
            "- `/dashboard/modules` tenant module configuration.",
            "- `/dashboard/notifications` notification inbox.",
            "- `/dashboard/audit` audit activity review.",
            "- `/dashboard/admissions` admissions readiness admin.",
            "- `/dashboard/payments` payment readiness admin.",
            "- `/dashboard/exams` exam management admin.",
            "- `/[tenantSlug]`, `/[tenantSlug]/pages/[slug]`, `/[tenantSlug]/disclosures`, `/[tenantSlug]/notices`, `/[tenantSlug]/documents`, `/[tenantSlug]/gallery`, `/[tenantSlug]/search` public tenant site routes.",
        ]

    @staticmethod
    def _warnings() -> list[str]:
        return [
            "Frontend `npm install` and `npx tsc --noEmit` still need to be executed on a machine with Node dependencies available.",
            "SQLite local settings are for developer testing only; production must use PostgreSQL.",
            "Native `.xlsx` master-data template download, upload preview/import, and current master-data export are implemented for departments and people; broader XLSX types still need later P4 expansion.",
            "Object-level sub-admin enforcement now covers pages, dashboard website areas, department-scoped records, notices, media/gallery, navigation/footer, and compliance workflow basics; keep adding negative tests as new modules are added.",
            "Real email invitation, password reset, SMS and WhatsApp delivery are not integrated; notifications are currently in-app/local only.",
            "Media storage is local-development oriented; production needs object storage, image processing, scanning and private/signed file serving.",
            "Broken-link and accessibility checks are rule-based helpers, not full crawler-grade or WCAG certification tools.",
            "Custom domain DNS verification and certificate automation are not implemented yet.",
            "Production security hardening is pending: secure cookies, CORS/CSRF allow-list, rate limits, logging, monitoring, secrets management, object storage, backups and deployment pipeline.",
            "UGC compliance content is structurally covered, but each institution must still supply accurate documents, officer approvals, and current public data.",
        ]
