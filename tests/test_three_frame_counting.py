"""Exercise the standalone examples when running tests in a source checkout."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "reproducibility" / "three_frame_counting"


@unittest.skipUnless(
    EXAMPLE.is_dir() or (ROOT / ".git").exists(), "repository examples"
)
class ThreeFrameTests(unittest.TestCase):
    def run_example(self, script, *args, standard_library=True, valid=True):
        flags = ["-S"] if standard_library else []
        result = subprocess.run(
            [sys.executable, "-B", "-W", "error", *flags, str(EXAMPLE / script), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if valid:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result.stdout if valid else result.stderr

    def test_table_and_three_frame_law(self):
        output = self.run_example("reproduce.py", "--full")
        self.assertIn("four rows on 128 and 256 angles", output)
        self.assertIn("37728", output)
        self.assertIn("PASS: two_rings.py", output)

    def test_critical_limit_from_public_interface(self):
        output = self.run_example("critical_limits.py", standard_library=False)
        self.assertEqual(output.count("0.4657596076"), 2)
        self.assertIn("0.7993368742", output)
        self.assertIn("0.8938280218", output)

    def test_blind_example_and_input_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.txt"

            def run(mode, values, valid=True):
                trace.write_text(values, encoding="utf-8")
                return self.run_example(
                    "protocol.py", mode, "3", str(trace), valid=valid
                )

            self.assertIn("intervals 4 frames 5", run("calibrate", "0 1 2 1"))
            self.assertIn("winding 1", run("report", "0 1 2 2 0"))
            self.assertIn("winding 0", run("reference", "0 2 1 2 2 0"))
            self.assertIn("longer calibration", run("calibrate", "0 1 0", False))
            self.assertIn("non-edge", run("reference", "1 4", False))
            self.assertIn("0 to 6", run("report", "0 7", False))
            self.assertIn("three frames", run("calibrate", "0 1", False))
