import uuid

from django.core.management import call_command
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from apps.observability.management.commands.p9_observability_check import p9_source_readiness_payload
from apps.observability.models import PublicAnalyticsEvent
from apps.observability.services import public_analytics_overview, record_public_analytics_event, tenant_health_report
from apps.public_site.models import ContentStatus, PublicPage
from apps.search.models import SearchIndexEntry
from apps.search.services import PUBLIC_PAGE_SOURCE
from apps.tenants.models import Tenant
from tests.helpers import create_member


class P9Part2PublicAnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Analytics University",
            slug="analytics",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.user = create_member(cls.tenant, "analytics-admin@example.com", "TENANT_ADMIN")

    def test_source_readiness_knows_public_analytics_files(self):
        payload = p9_source_readiness_payload()
        self.assertTrue(payload["summary"]["ready"])
        file_paths = {item["path"] for group in payload["groups"] if group["key"] == "files" for item in group["items"]}
        self.assertIn("apps/api/apps/observability/migrations/0002_public_analytics_event.py", file_paths)
        self.assertIn("apps/web/src/app/dashboard/observability/analytics/public-analytics-client.tsx", file_paths)

    def test_record_public_analytics_event_hashes_ip_without_raw_ip(self):
        request = RequestFactory().get(
            "/api/v1/public/analytics/pages/",
            HTTP_X_FORWARDED_FOR="203.0.113.7",
            HTTP_USER_AGENT="AnalyticsTest/1.0",
            HTTP_REFERER="https://example.edu/",
        )
        request.request_id = "analytics-req-1"

        event = record_public_analytics_event(
            tenant=self.tenant,
            event_type=PublicAnalyticsEvent.EventType.PAGE_VIEW,
            request=request,
            path="/pages/about",
            source_type="public_page",
            source_slug="about",
            title="About",
        )

        self.assertIsNotNone(event)
        event.refresh_from_db()
        self.assertEqual(event.tenant, self.tenant)
        self.assertEqual(event.event_type, PublicAnalyticsEvent.EventType.PAGE_VIEW)
        self.assertNotEqual(event.ip_hash, "")
        self.assertNotIn("203.0.113.7", event.ip_hash)
        self.assertEqual(event.referrer, "https://example.edu/")

    def test_public_search_records_query_result_count(self):
        SearchIndexEntry.objects.create(
            tenant=self.tenant,
            source_type=PUBLIC_PAGE_SOURCE,
            source_id=uuid.uuid4(),
            title="Admissions",
            body_text="admission process and eligibility",
            public_url="/analytics/pages/admissions",
            is_public=True,
        )

        response = APIClient().get(f"/api/v1/public/{self.tenant.slug}/search/?q=admission")

        self.assertEqual(response.status_code, 200)
        event = PublicAnalyticsEvent.objects.get(tenant=self.tenant, event_type=PublicAnalyticsEvent.EventType.SEARCH)
        self.assertEqual(event.search_query, "admission")
        self.assertEqual(event.result_count, 1)
        self.assertEqual(event.search_source_type, "all")

    def test_public_analytics_overview_and_health_include_content_insights(self):
        PublicPage.objects.create(
            tenant=self.tenant,
            slug="thin-page",
            title="Thin page",
            summary="Short",
            content_body="Tiny",
            status=ContentStatus.PUBLISHED,
        )
        PublicPage.objects.create(
            tenant=self.tenant,
            slug="visited-page",
            title="Visited page",
            summary="A fuller published page",
            content_body="This page has enough public information for analytics testing. " * 20,
            status=ContentStatus.PUBLISHED,
        )
        record_public_analytics_event(
            tenant=self.tenant,
            event_type=PublicAnalyticsEvent.EventType.PAGE_VIEW,
            path="/pages/visited-page",
            source_type="public_page",
            source_slug="visited-page",
            title="Visited page",
        )
        for idx in range(5):
            record_public_analytics_event(
                tenant=self.tenant,
                event_type=PublicAnalyticsEvent.EventType.SEARCH,
                path="/search",
                source_type="public_search",
                search_query=f"missing-{idx}",
                result_count=0,
            )

        overview = public_analytics_overview(self.tenant, days=30)
        self.assertEqual(overview["summary"]["page_views"], 1)
        self.assertEqual(overview["summary"]["no_result_searches"], 5)
        low_slugs = {row["slug"] for row in overview["content_insights"]["low_content_pages"]}
        self.assertIn("thin-page", low_slugs)

        report = tenant_health_report(self.tenant)
        self.assertIn("public_analytics", report["checks"])
        self.assertEqual(report["checks"]["public_analytics"]["status"], "warning")

    def test_public_analytics_admin_endpoints_are_tenant_scoped(self):
        record_public_analytics_event(
            tenant=self.tenant,
            event_type=PublicAnalyticsEvent.EventType.PAGE_VIEW,
            path="/",
            source_type="homepage",
            title="Homepage",
        )
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.get("/api/v1/observability/public-analytics/?days=30")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], self.tenant.slug)
        self.assertEqual(response.data["summary"]["page_views"], 1)

        list_response = client.get("/api/v1/observability/public-analytics/events/?limit=5")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.data["results"][0]["event_type"], PublicAnalyticsEvent.EventType.PAGE_VIEW)
