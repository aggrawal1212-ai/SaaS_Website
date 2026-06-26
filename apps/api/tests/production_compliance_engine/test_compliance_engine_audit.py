import io
import json
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from apps.disclosures.catalog import DISCLOSURE_ITEMS, DISCLOSURE_SECTIONS
from apps.disclosures.compliance_audit import build_compliance_engine_inventory, render_markdown_inventory
from apps.disclosures.models import TenantDisclosureItem
from apps.tenants.models import Tenant


class ComplianceEngineAuditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )

    def test_inventory_reports_catalog_workflow_gaps_and_is_read_only(self):
        before_count = TenantDisclosureItem.objects.for_tenant(self.tenant).count()

        inventory = build_compliance_engine_inventory(tenant_slug="abc")

        self.assertTrue(inventory["is_read_only"])
        self.assertTrue(inventory["tenant_found"])
        self.assertEqual(inventory["catalog"]["expected_sections_count"], len(DISCLOSURE_SECTIONS))
        self.assertEqual(inventory["catalog"]["expected_items_count"], len(DISCLOSURE_ITEMS))
        self.assertTrue(inventory["catalog"]["is_seeded_catalog_complete"])
        self.assertTrue(inventory["tenant"]["checklist_complete"])
        self.assertEqual(inventory["tenant"]["total_items"], len(DISCLOSURE_ITEMS))
        self.assertEqual(TenantDisclosureItem.objects.for_tenant(self.tenant).count(), before_count)

        capability_statuses = {row["key"]: row["status"] for row in inventory["capabilities"]}
        self.assertEqual(capability_statuses["public_disclosure_index"], "implemented")
        self.assertEqual(capability_statuses["assignment_and_responsible_roles"], "implemented")
        self.assertEqual(capability_statuses["version_history"], "implemented")
        self.assertEqual(inventory["summary"]["blocking_gap_count"], 0)

    def test_inventory_detects_missing_tenant_checklist_rows_without_repairing_them(self):
        TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-01").delete()

        inventory = build_compliance_engine_inventory(tenant_slug="abc")

        self.assertFalse(inventory["tenant"]["checklist_complete"])
        self.assertIn("UGC-A-01", inventory["tenant"]["missing_item_codes"])
        self.assertFalse(
            TenantDisclosureItem.objects.for_tenant(self.tenant).filter(definition__code="UGC-A-01").exists()
        )

    def test_inventory_reports_review_overdue_and_due_soon_counts(self):
        overdue = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-02")
        overdue.status = TenantDisclosureItem.Status.PUBLISHED
        overdue.next_review_due_at = timezone.now() - timedelta(days=1)
        overdue.save(update_fields=["status", "next_review_due_at", "updated_at"])

        due_soon = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-03")
        due_soon.status = TenantDisclosureItem.Status.PUBLISHED
        due_soon.next_review_due_at = timezone.now() + timedelta(days=7)
        due_soon.save(update_fields=["status", "next_review_due_at", "updated_at"])

        inventory = build_compliance_engine_inventory(tenant_slug="abc")

        self.assertEqual(inventory["tenant"]["overdue_review_items"], 1)
        self.assertEqual(inventory["tenant"]["due_soon_review_items"], 1)

    def test_markdown_render_contains_gap_map_and_next_packages(self):
        inventory = build_compliance_engine_inventory(tenant_slug="abc")

        markdown = render_markdown_inventory(inventory)

        self.assertIn("# P6 Compliance and Disclosure Engine Audit", markdown)
        self.assertIn("## Capability Gap Map", markdown)
        self.assertIn("assignment_and_responsible_roles", markdown)
        self.assertIn("version_history", markdown)
        self.assertIn("P6 Part 9", markdown)

    def test_management_command_json_output_is_machine_readable(self):
        output = io.StringIO()

        call_command(
            "audit_compliance_engine",
            "--tenant",
            "abc",
            "--format",
            "json",
            stdout=output,
        )

        payload = json.loads(output.getvalue())
        self.assertEqual(payload["phase"], "P6")
        self.assertEqual(payload["tenant"]["slug"], "abc")
        self.assertIn("summary", payload)

    def test_management_command_fail_on_missing_blockers_passes_when_no_blocker_remains(self):
        output = io.StringIO()
        call_command(
            "audit_compliance_engine",
            "--format",
            "json",
            "--fail-on-missing-blockers",
            stdout=output,
        )
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["summary"]["blocking_gap_count"], 0)

    def test_management_command_can_fail_on_missing_tenant(self):
        with self.assertRaises(CommandError):
            call_command(
                "audit_compliance_engine",
                "--tenant",
                "missing-tenant",
                "--fail-on-missing-tenant",
                stdout=io.StringIO(),
            )
