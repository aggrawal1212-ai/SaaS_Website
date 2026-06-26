from io import StringIO

from django.core.management import call_command
from django.test import TestCase


class SmokeLocalCommandTests(TestCase):
    def test_smoke_local_command_runs_against_seeded_demo(self):
        out = StringIO()
        call_command("smoke_local", stdout=out, verbosity=1)
        self.assertIn("Local smoke test passed", out.getvalue())

    def test_smoke_local_fails_with_wrong_password(self):
        call_command("seed_demo_local", verbosity=0)
        with self.assertRaises(Exception):
            call_command(
                "smoke_local",
                "--skip-seed",
                "--password",
                "wrong-password",
                stdout=StringIO(),
                verbosity=0,
            )
