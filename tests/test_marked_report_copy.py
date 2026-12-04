"""Distinguish a realized count, its probability, and the detector evidence."""

import math
import unittest

from homological_observability import infer_history
from homological_observability.record_io import recording_example, render_record_result
from tests.test_probability_report_precision import absorption


class MarkedReportCopyTests(unittest.TestCase):
    def test_blind_integer_measurement_keeps_rare_nonconversion(self):
        request = absorption(40)
        request["query"] = {"kind": "integer"}
        text = render_record_result(infer_history(request))
        rare = f"{math.exp(-40):.4g}"
        self.assertIn(f"posterior probability 1 minus {rare}", text)
        self.assertIn(f"+1 (1 minus {rare})", text)

    def test_same_record_distinguishes_net_transport_from_total_activity(self):
        request = recording_example("posterior", "two-contact-gross")
        request["record"]["exact_readout"]["value"] = 0
        request["query"] = {"kind": "nonzero"}
        net = infer_history(request)
        self.assertFalse(net["result"]["models"][0]["decision"]["action"])
        self.assertIn("missed nonzero count", render_record_result(net))
        request["target"]["increments"] = {"drain-in": 1, "drain-out": 1}
        request["target"]["name"] = "total drain crossings"
        activity = infer_history(request)
        decision = activity["result"]["models"][0]["decision"]
        self.assertTrue(decision["action"])
        self.assertEqual(decision["zero_probability"], 0)
        self.assertNotIn("1 minus ", render_record_result(activity))
