"""Local MVP smoke checks for the HEI SaaS platform.

This command exercises the local demo tenant through the same HTTP API
surfaces used by the Next.js dashboard and public website. It is intentionally
not a replacement for the full Django test suite; it is a fast confidence
check after applying patches, resetting SQLite, or sharing a build with another
developer.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from rest_framework.test import APIClient

from apps.tenants.models import Tenant

DEFAULT_TENANT = "demo"
DEFAULT_EMAIL = "demo-admin@example.com"
DEFAULT_PASSWORD = "Demo@12345"


@dataclass(frozen=True)
class EndpointCheck:
    label: str
    method: str
    path: str
    expected_statuses: tuple[int, ...] = (200,)
    public: bool = False
    payload: dict[str, Any] | None = None


class SmokeFailure(CommandError):
    """Raised when a local smoke check fails."""


class Command(BaseCommand):
    help = "Run local MVP smoke checks against the seeded demo tenant."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default=DEFAULT_TENANT, help="Tenant slug to smoke test.")
        parser.add_argument("--email", default=DEFAULT_EMAIL, help="Demo user email.")
        parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Demo user password.")
        parser.add_argument(
            "--skip-migrate",
            action="store_true",
            help="Do not run migrate --noinput before smoke checks.",
        )
        parser.add_argument(
            "--skip-seed",
            action="store_true",
            help="Do not run seed_local_acceptance before smoke checks.",
        )
        parser.add_argument(
            "--fail-fast",
            action="store_true",
            help="Stop at the first failed endpoint check.",
        )

    def handle(self, *args, **options):
        tenant_slug = options["tenant"]
        email = options["email"]
        password = options["password"]
        fail_fast = options["fail_fast"]

        self.stdout.write(self.style.MIGRATE_HEADING("HEI SaaS local smoke test"))
        self.stdout.write(f"Database engine: {connection.vendor}")

        if not options["skip_migrate"]:
            self.stdout.write("Applying migrations if needed...")
            call_command("migrate", "--noinput", verbosity=0)

        if not options["skip_seed"]:
            self.stdout.write("Seeding deterministic local demo data...")
            call_command("seed_local_acceptance", verbosity=0)

        tenant = Tenant.objects.filter(slug=tenant_slug, status=Tenant.Status.ACTIVE).first()
        if tenant is None:
            raise SmokeFailure(f"Tenant '{tenant_slug}' was not found or is not active.")

        token = self._login(email=email, password=password)
        auth_client = APIClient()
        auth_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        public_client = APIClient()

        failures: list[str] = []
        for check in self._endpoint_checks(tenant_slug):
            try:
                result = self._run_endpoint_check(check, auth_client, public_client)
                self.stdout.write(self.style.SUCCESS(f"✓ {result}"))
            except SmokeFailure as exc:
                failures.append(str(exc))
                self.stdout.write(self.style.ERROR(f"✗ {exc}"))
                if fail_fast:
                    raise

        self._assert_model_baseline(tenant)

        if failures:
            joined = "\n".join(f"- {failure}" for failure in failures)
            raise SmokeFailure(f"{len(failures)} smoke check(s) failed:\n{joined}")

        self.stdout.write(self.style.SUCCESS("Local smoke test passed."))
        self.stdout.write("Public demo URL: http://localhost:3000/demo")
        self.stdout.write("Dashboard login: http://localhost:3000/auth/login")

    def _login(self, email: str, password: str) -> str:
        client = APIClient()
        response = client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password},
            format="json",
        )
        if response.status_code != 200:
            raise SmokeFailure(
                f"Login failed for {email}: expected 200, got {response.status_code}; body={self._body(response)}"
            )
        token = self._body(response).get("access")
        if not token:
            raise SmokeFailure("Login response did not contain an access token.")
        self.stdout.write(self.style.SUCCESS(f"✓ Auth login succeeded for {email}"))
        return token

    def _endpoint_checks(self, tenant_slug: str) -> Iterable[EndpointCheck]:
        public_prefix = f"/api/v1/public/{tenant_slug}"
        return [
            EndpointCheck("current user / tenant context", "GET", "/api/v1/auth/me/"),
            EndpointCheck("tenant module list", "GET", "/api/v1/tenant-modules/"),
            EndpointCheck("tenant module summary", "GET", "/api/v1/tenant-modules/summary/"),
            EndpointCheck("website overview", "GET", "/api/v1/website/overview/"),
            EndpointCheck("website config", "GET", "/api/v1/website/config/"),
            EndpointCheck("website branding designer", "GET", "/api/v1/website/branding-designer/"),
            EndpointCheck("website branding readiness", "GET", "/api/v1/website/branding-readiness/"),
            EndpointCheck("website presets", "GET", "/api/v1/website/presets/"),
            EndpointCheck("website preset preview", "GET", "/api/v1/website/presets/university_classic/preview/"),
            EndpointCheck("website setup wizard", "GET", "/api/v1/website/setup-wizard/"),
            EndpointCheck("website feature library", "GET", "/api/v1/website/academic-features/"),
            EndpointCheck("website link builder catalog", "GET", "/api/v1/website/link-builder-catalog/"),
            EndpointCheck("website navigation builder", "GET", "/api/v1/website/navigation/"),
            EndpointCheck("website navigation tree", "GET", "/api/v1/website/navigation/tree/"),
            EndpointCheck("website render preview", "GET", "/api/v1/website/render-preview/"),
            EndpointCheck("website homepage preview", "GET", "/api/v1/website/homepage-preview/"),
            EndpointCheck("website homepage readiness", "GET", "/api/v1/website/homepage-readiness/"),
            EndpointCheck("website onboarding checklist", "GET", "/api/v1/website/onboarding-checklist/"),
            EndpointCheck("website launch center", "GET", "/api/v1/website/launch-center/"),
            EndpointCheck("website handoff summary", "GET", "/api/v1/website/phase1-handoff/"),
            EndpointCheck("website broken links", "GET", "/api/v1/website/broken-links/"),
            EndpointCheck("website localization summary", "GET", "/api/v1/website/localization/summary/"),
            EndpointCheck("website accessibility audit", "GET", "/api/v1/website/accessibility/audit/"),
            EndpointCheck("website publish readiness", "GET", "/api/v1/website/publish-readiness/"),
            EndpointCheck("website review queue", "GET", "/api/v1/website/review-queue/"),
            EndpointCheck("website compliance pages", "GET", "/api/v1/website/compliance-pages/"),
            EndpointCheck("website media assets", "GET", "/api/v1/website/media-assets/?visibility=public"),
            EndpointCheck("media manager", "GET", "/api/v1/media-manager/"),
            EndpointCheck("website reusable content blocks", "GET", "/api/v1/website/reusable-blocks/"),
            EndpointCheck("website structured pages", "GET", "/api/v1/website/pages/"),
            EndpointCheck("website structured page validation", "POST", "/api/v1/website/pages/validate/", payload={"page_type_key": "about_institution", "structured_content": {"overview": "ok"}}),
            EndpointCheck("website homepage section types", "GET", "/api/v1/website/homepage-section-types/"),
            EndpointCheck("website homepage sections", "GET", "/api/v1/website/homepage-sections/"),
            EndpointCheck("website footer columns", "GET", "/api/v1/website/footer-columns/"),
            EndpointCheck("website quick-link groups", "GET", "/api/v1/website/quick-link-groups/"),
            EndpointCheck("website page types", "GET", "/api/v1/website/page-types/"),
            EndpointCheck("website health", "GET", "/api/v1/website/health/"),
            EndpointCheck("master data schema", "GET", "/api/v1/master-data/schema/"),
            EndpointCheck("master data template", "GET", "/api/v1/master-data/template/"),
            EndpointCheck("sub-admin access catalog", "GET", "/api/v1/users/sub-admin-access/catalog/"),
            EndpointCheck("sub-admin access profiles", "GET", "/api/v1/users/sub-admin-access/"),
            EndpointCheck("UGC disclosure sections", "GET", "/api/v1/disclosures/sections/"),
            EndpointCheck("UGC disclosure items", "GET", "/api/v1/disclosures/items/"),
            EndpointCheck("UGC compliance report", "GET", "/api/v1/disclosures/compliance-report/"),
            EndpointCheck("UGC compliance review", "GET", "/api/v1/disclosures/compliance-review/"),
            EndpointCheck("UGC workflow queue", "GET", "/api/v1/disclosures/workflow-queue/"),
            EndpointCheck("document category admin", "GET", "/api/v1/document-categories/"),
            EndpointCheck("document manager", "GET", "/api/v1/documents/"),
            EndpointCheck("public pages admin", "GET", "/api/v1/public-pages/"),
            EndpointCheck("notice category admin", "GET", "/api/v1/notice-categories/"),
            EndpointCheck("notices admin", "GET", "/api/v1/notices/"),
            EndpointCheck("contact directory admin", "GET", "/api/v1/contact-directory/"),
            EndpointCheck("navigation admin", "GET", "/api/v1/public-navigation/"),
            EndpointCheck("departments admin", "GET", "/api/v1/departments/"),
            EndpointCheck("programs admin", "GET", "/api/v1/programs/"),
            EndpointCheck("people admin", "GET", "/api/v1/people/"),
            EndpointCheck("committees admin", "GET", "/api/v1/committees/"),
            EndpointCheck("gallery albums admin", "GET", "/api/v1/gallery/albums/"),
            EndpointCheck("users admin", "GET", "/api/v1/users/"),
            EndpointCheck("roles admin", "GET", "/api/v1/roles/"),
            EndpointCheck("permissions catalog", "GET", "/api/v1/permissions/"),
            EndpointCheck("notifications summary", "GET", "/api/v1/notifications/summary/"),
            EndpointCheck("audit catalog", "GET", "/api/v1/audit-logs/catalog/"),
            EndpointCheck("audit summary", "GET", "/api/v1/audit-logs/summary/"),
            EndpointCheck("admissions summary future-module guard", "GET", "/api/v1/admissions/summary/", expected_statuses=(200, 403)),
            EndpointCheck("admission sessions future-module guard", "GET", "/api/v1/admissions/sessions/", expected_statuses=(200, 403)),
            EndpointCheck("admission offerings future-module guard", "GET", "/api/v1/admissions/offerings/", expected_statuses=(200, 403)),
            EndpointCheck("application forms future-module guard", "GET", "/api/v1/admissions/forms/", expected_statuses=(200, 403)),
            EndpointCheck("admission fee heads future-module guard", "GET", "/api/v1/admissions/fee-heads/", expected_statuses=(200, 403)),
            EndpointCheck("admission applications future-module guard", "GET", "/api/v1/admissions/applications/", expected_statuses=(200, 403)),
            EndpointCheck("payment gateway catalog", "GET", "/api/v1/payments/gateways/"),
            EndpointCheck("payment settings future-module guard", "GET", "/api/v1/payments/settings/", expected_statuses=(200, 403)),
            EndpointCheck("payment summary future-module guard", "GET", "/api/v1/payments/summary/", expected_statuses=(200, 403)),
            EndpointCheck("payment orders future-module guard", "GET", "/api/v1/payments/orders/", expected_statuses=(200, 403)),
            EndpointCheck("exam summary future-module guard", "GET", "/api/v1/exams/summary/", expected_statuses=(200, 403)),
            EndpointCheck("exam sessions future-module guard", "GET", "/api/v1/exams/sessions/", expected_statuses=(200, 403)),
            EndpointCheck("exam centres future-module guard", "GET", "/api/v1/exams/centres/", expected_statuses=(200, 403)),
            EndpointCheck("exam rooms future-module guard", "GET", "/api/v1/exams/rooms/", expected_statuses=(200, 403)),
            EndpointCheck("exam timetable future-module guard", "GET", "/api/v1/exams/timetable/", expected_statuses=(200, 403)),
            EndpointCheck("exam candidates future-module guard", "GET", "/api/v1/exams/candidates/", expected_statuses=(200, 403)),
            EndpointCheck("exam seats future-module guard", "GET", "/api/v1/exams/seats/", expected_statuses=(200, 403)),
            EndpointCheck("exam invigilation future-module guard", "GET", "/api/v1/exams/invigilation/", expected_statuses=(200, 403)),
            EndpointCheck("public site config", "GET", f"{public_prefix}/site-config/", public=True),
            EndpointCheck("public homepage", "GET", f"{public_prefix}/homepage/", public=True),
            EndpointCheck("public pages index", "GET", f"{public_prefix}/pages/", public=True),
            EndpointCheck("public about page", "GET", f"{public_prefix}/pages/about/", public=True),
            EndpointCheck("public admissions information page", "GET", f"{public_prefix}/pages/admissions/", public=True),
            EndpointCheck("public disclosures", "GET", f"{public_prefix}/disclosures/", public=True),
            EndpointCheck("public notices", "GET", f"{public_prefix}/notices/", public=True),
            EndpointCheck("public notice category filter", "GET", f"{public_prefix}/notices/?category=general", public=True),
            EndpointCheck("public admission notice filter", "GET", f"{public_prefix}/notices/?notice_type=admission", public=True),
            EndpointCheck("public documents", "GET", f"{public_prefix}/documents/", public=True),
            EndpointCheck("public document category filter", "GET", f"{public_prefix}/documents/?category=academic-calendar", public=True),
            EndpointCheck("public gallery", "GET", f"{public_prefix}/gallery/", public=True),
            EndpointCheck("public contact", "GET", f"{public_prefix}/contact/", public=True),
            EndpointCheck("public search", "GET", f"{public_prefix}/search/?q=Demo", public=True),
            EndpointCheck("public robots.txt", "GET", f"{public_prefix}/robots.txt", public=True),
            EndpointCheck("public sitemap.xml", "GET", f"{public_prefix}/sitemap.xml", public=True),
        ]

    def _run_endpoint_check(self, check: EndpointCheck, auth_client: APIClient, public_client: APIClient) -> str:
        client = public_client if check.public else auth_client
        request = getattr(client, check.method.lower())
        response = request(check.path, data=check.payload or {}, format="json")
        if response.status_code not in check.expected_statuses:
            raise SmokeFailure(
                f"{check.label}: {check.method} {check.path} expected {check.expected_statuses}, "
                f"got {response.status_code}; body={self._body(response)}"
            )
        return f"{check.label} [{response.status_code}]"

    def _assert_model_baseline(self, tenant: Tenant) -> None:
        from apps.admissions.models import AdmissionProgramOffering, AdmissionSession, Application, FeeHead
        from apps.exams.models import ExamCandidate, ExamCentre, ExamRoom, ExamSession, ExamTimetableEntry, InvigilationAssignment, SeatAssignment
        from apps.disclosures.models import TenantDisclosureItem
        from apps.modules.models import TenantModule
        from apps.documents.models import DocumentCategory, FileAsset
        from apps.payments.models import TenantPaymentSettings
        from apps.public_site.models import Notice, NoticeCategory, PublicPage
        from apps.website_config.models import FooterColumn, HomepageSection, PublicLinkGroup, PublicQuickLink, ReusableContentBlock, WebsiteConfig, WebsiteTemplatePreset

        baselines = [
            ("tenant modules", TenantModule.objects.for_tenant(tenant).count(), 1),
            ("UGC disclosure checklist items", TenantDisclosureItem.objects.for_tenant(tenant).count(), 1),
            ("published public pages", PublicPage.objects.for_tenant(tenant).filter(status="published").count(), 2),
            ("published admissions information pages", PublicPage.objects.for_tenant(tenant).filter(status="published", slug="admissions", page_type_key="admission_page").count(), 1),
            ("published notices", Notice.objects.for_tenant(tenant).filter(status="published").count(), 2),
            ("notice categories", NoticeCategory.objects.for_tenant(tenant).count(), 1),
            ("document categories", DocumentCategory.objects.filter(tenant=tenant).count(), 1),
            ("public documents", FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC).count(), 1),
            ("website config", WebsiteConfig.objects.filter(tenant=tenant).count(), 1),
            ("website template presets", WebsiteTemplatePreset.objects.filter(is_active=True).count(), 1),
            ("homepage sections", HomepageSection.objects.for_tenant(tenant).count(), 1),
            ("footer columns", FooterColumn.objects.for_tenant(tenant).count(), 1),
            ("quick-link groups", PublicLinkGroup.objects.for_tenant(tenant).count(), 1),
            ("quick links", PublicQuickLink.objects.for_tenant(tenant).count(), 1),
            ("reusable content blocks", ReusableContentBlock.objects.for_tenant(tenant).count(), 1),
            ("admission sessions", AdmissionSession.objects.for_tenant(tenant).count(), 1),
            ("admission offerings", AdmissionProgramOffering.objects.for_tenant(tenant).count(), 1),
            ("admission fee heads", FeeHead.objects.for_tenant(tenant).count(), 1),
            ("demo applications", Application.objects.for_tenant(tenant).count(), 1),
            ("enabled payment settings", TenantPaymentSettings.objects.for_tenant(tenant).filter(is_enabled=True).count(), 1),
            ("exam sessions", ExamSession.objects.for_tenant(tenant).count(), 1),
            ("exam centres", ExamCentre.objects.for_tenant(tenant).count(), 1),
            ("exam rooms", ExamRoom.objects.for_tenant(tenant).count(), 1),
            ("exam timetable entries", ExamTimetableEntry.objects.for_tenant(tenant).count(), 1),
            ("exam candidates", ExamCandidate.objects.for_tenant(tenant).count(), 1),
            ("exam seat assignments", SeatAssignment.objects.for_tenant(tenant).count(), 1),
            ("exam invigilation assignments", InvigilationAssignment.objects.for_tenant(tenant).count(), 1),
        ]
        for label, actual, minimum in baselines:
            if actual < minimum:
                raise SmokeFailure(f"Expected at least {minimum} {label}, found {actual}.")
            self.stdout.write(self.style.SUCCESS(f"✓ Model baseline: {label} = {actual}"))

    @staticmethod
    def _body(response) -> Any:
        return getattr(response, "data", None) if hasattr(response, "data") else response.content.decode("utf-8")
