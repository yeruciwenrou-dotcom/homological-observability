"""A missing sample does not make an invalid fit configuration valid."""

import unittest

from homological_observability.onboarding import run_onboard


class PartialFitValidation(unittest.TestCase):
    def test_invalid_settings_are_rejected_with_and_without_missing_positions(self):
        request = {
            "schema_version": 1,
            "source": "Three position samples with a missing middle value",
            "rows": [[0, 0], [0.5, None], [1, 8]],
            "mapping": {"time": 0, "position": 1},
            "units": {"time": "s", "position": "nm"},
            "goal": "displacement",
        }
        for middle in (None, 4):
            request["rows"][1][1] = middle
            for invalid in (
                {"median_width": 2},
                {"max_frames": 0},
                {"penalty_factor": 0},
                {"min_step": -1},
            ):
                with self.subTest(middle=middle, invalid=invalid):
                    with self.assertRaises(ValueError):
                        run_onboard(dict(request, fit=invalid))
        request["rows"][1][1] = None
        valid = run_onboard(dict(request, fit={}))
        self.assertEqual(valid["status"], "INPUTS_REQUIRED")
        self.assertEqual(valid["result"]["measured_displacement"]["value"], 8)
        request["rows"][1][1] = 4
        limited = run_onboard(dict(request, fit={"max_frames": 2}))
        self.assertEqual(limited["status"], "LIMIT_REACHED")
        self.assertEqual(limited["result"]["measured_displacement"]["value"], 8)
