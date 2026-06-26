from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase


class ProductionAuditCommandTests(TestCase):
    def test_production_audit_writes_required_inventory_files(self):
        with TemporaryDirectory() as tmpdir:
            out = StringIO()
            call_command("production_audit", "--output-dir", tmpdir, "--stdout-summary", stdout=out)
            output_dir = Path(tmpdir)

            expected_files = {
                "P0_BASELINE_AUDIT_REPORT.md",
                "API_INVENTORY.md",
                "FRONTEND_ROUTE_INVENTORY.md",
                "SOURCE_CODE_MAP.md",
                "KNOWN_RISK_REGISTER.md",
                "NEXT_PART_CONTEXT.md",
            }
            self.assertEqual(expected_files, {path.name for path in output_dir.iterdir()})

            baseline = (output_dir / "P0_BASELINE_AUDIT_REPORT.md").read_text(encoding="utf-8")
            api_inventory = (output_dir / "API_INVENTORY.md").read_text(encoding="utf-8")
            route_inventory = (output_dir / "FRONTEND_ROUTE_INVENTORY.md").read_text(encoding="utf-8")
            source_map = (output_dir / "SOURCE_CODE_MAP.md").read_text(encoding="utf-8")
            risks = (output_dir / "KNOWN_RISK_REGISTER.md").read_text(encoding="utf-8")

        self.assertIn("Phase P0 Baseline Audit Report", baseline)
        self.assertIn("/api/v1/auth/me", api_inventory)
        self.assertIn("/dashboard", route_inventory)
        self.assertIn("apps.tenants", source_map)
        self.assertIn("Cross-tenant data exposure", risks)
        self.assertIn("Production P0 audit written", out.getvalue())
        self.assertIn("API endpoints:", out.getvalue())
