from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase


class LocalMvpReportCommandTests(TestCase):
    def test_local_mvp_report_writes_markdown_file(self):
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "mvp-report.md"
            out = StringIO()
            call_command("local_mvp_report", "--skip-migrate", "--output", str(output_path), stdout=out)
            content = output_path.read_text(encoding="utf-8")

        self.assertIn("HEI SaaS Local MVP Integration Report", content)
        self.assertIn("LOCAL MVP FOUNDATION", content)
        self.assertIn("Core Readiness Metrics", content)
        self.assertIn("Known Issues", content)
        self.assertIn("demo", content)
        self.assertIn("Local MVP report written", out.getvalue())

    def test_local_mvp_report_stdout_only(self):
        out = StringIO()
        call_command("local_mvp_report", "--skip-migrate", "--stdout-only", stdout=out)
        content = out.getvalue()
        self.assertIn("Implemented Frontend Routes", content)
        self.assertIn("/dashboard/compliance", content)
