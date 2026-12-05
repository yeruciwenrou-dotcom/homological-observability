"""Invalid archive destinations are rejected before any scientific work starts."""

import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from homological_observability.applications import dfr
from homological_observability.cli import main
from homological_observability.replay import replay_run


class ArchiveOutputTests(unittest.TestCase):
    def test_invalid_parent_short_circuits_all_archive_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / "parent.csv"
            parent.write_bytes(b"keep me")
            output = parent / "results" / "run"
            invocations = [
                (
                    ["posterior", "--example", "noisy-double-dot"],
                    "posterior.infer_target_posterior",
                ),
                (
                    ["compare-protocols", "--example", "noisy-double-dot"],
                    "protocols.compare_recording_protocols",
                ),
                (["target", "--example", "parallel-channel"], "cli.run_target_request"),
                (["design", "--example", "parallel-channel"], "cli.run_target_request"),
                (["compare", "study.json"], "cli.compare_configurations"),
                (["onboard", "--example", "minflux"], "onboarding.run_onboard"),
                (
                    ["critical", "--example", "two-opportunities"],
                    "critical_recovery.run_critical_request",
                ),
                (["replay", str(root / "source")], "posterior.infer_target_posterior"),
            ]
            for args, solver in invocations:
                for fmt in ("json", "text"):
                    with (
                        self.subTest(command=args[0], format=fmt),
                        patch("homological_observability." + solver) as compute,
                    ):
                        stdout, stderr = StringIO(), StringIO()
                        with redirect_stdout(stdout), redirect_stderr(stderr):
                            self.assertEqual(
                                main(
                                    [
                                        *args,
                                        "--output-dir",
                                        str(output),
                                        "--format",
                                        fmt,
                                    ]
                                ),
                                2,
                            )
                        compute.assert_not_called()
                        error = (
                            json.loads(stdout.getvalue())["message"]
                            if fmt == "json"
                            else stderr.getvalue()
                        )
                        self.assertIn("parent.csv", error)
                        self.assertIn("not a directory", error)
            with patch.object(dfr, "run_case") as compute, redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    dfr.main(["run", "--output-dir", str(output)])
                self.assertEqual(raised.exception.code, 2)
                compute.assert_not_called()
            self.assertEqual(parent.read_bytes(), b"keep me")

    def test_nested_destination_and_existing_archive_protection(self):
        source = Path(__file__).parent / "fixtures" / "released_2_2_0" / "triangle"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "new" / "nested" / "run"
            self.assertTrue(
                replay_run(source, output)["replay"]["same_scientific_result"]
            )
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            with self.assertRaisesRegex(ValueError, "outside"):
                replay_run(output, output / "again")
            with self.assertRaisesRegex(FileExistsError, "already exists"):
                replay_run(source, output)
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})
