"""Scientific regressions at acquisition, calibration and decision boundaries."""

import json
import math
import unittest
from pathlib import Path

import homological_observability as ho


def fixture(name):
    path = Path(__file__).with_name("fixtures") / "continuity" / (name + ".json")
    return json.loads(path.read_text())


class RecordRevisionTests(unittest.TestCase):
    def test_ambiguous_archived_prior_requires_original_precision(self):
        doc = ho.infer_history(fixture("closure-from-exported-knowledge"))
        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
        self.assertIsNone(doc["result"]["mixture"])

    def test_authoritative_prior_preserves_cost_ordering(self):
        doc = ho.infer_history(fixture("closure-from-preserved-prior"))
        self.assertEqual(doc["status"], "COMPLETE")
        decision = doc["result"]["mixture"]["decision"]
        self.assertIs(decision["action"], False)
        self.assertTrue(math.isclose(decision["risk"], 2.466e-16, rel_tol=0.001))
        self.assertIn(
            "prior_log_values", doc["result"]["mixture"]["conditioned_weights"]
        )

    def test_terminal_rate_change_matches_constant_clock(self):
        request = fixture("endpoint-clock")
        with_change = ho.infer_history(request)
        for c in request["candidates"]:
            c.pop("segments", None)
        constant = ho.infer_history(request)
        self.assertEqual(with_change["status"], "COMPLETE")
        self.assertEqual(with_change["result"]["models"], constant["result"]["models"])

    def test_critical_map_preserves_three_indistinguishable_labels(self):
        doc = ho.recover_critical(fixture("critical-map"))
        self.assertEqual(doc["result"]["map_status"], "exact_tie")
        self.assertEqual(doc["result"]["map_actions"], [[0], [1], [2]])
