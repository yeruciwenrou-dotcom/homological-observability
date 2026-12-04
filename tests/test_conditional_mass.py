"""Regressions for action changes concealed by rounded probabilities."""

import json
import unittest
from fractions import Fraction
from pathlib import Path

from homological_observability import recover_critical


class ConditionalMassTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(
            (Path(__file__).parent / "fixtures/revision/event53.json").read_text()
        )

    def test_signed_difference_includes_all_omitted_mass(self):
        doc = recover_critical(self.request)
        self.assertEqual(
            doc["qualification"]["evidence"], "exact_conditional_decisions"
        )
        cert = doc["result"]["bounded_decision"]["certificate"]
        self.assertIs(cert["action"], False)
        lo, hi = map(
            Fraction, cert["conditional_risk_difference_true_minus_false"]["exact"]
        )
        self.assertGreater(lo, 0)
        self.assertGreaterEqual(hi, lo)
        self.request["limits"]["event_cutoff"] = 0
        other = recover_critical(self.request)["result"]["bounded_decision"]
        self.assertEqual(other["feasible_actions"], [False, True])
        self.assertEqual(other["action_status"], "unresolved")

    def test_work_stop_cannot_select_a_winner(self):
        self.request["limits"]["max_products"] = 2
        doc = recover_critical(self.request)
        self.assertEqual(doc["status"], "LIMIT_REACHED")
        self.assertIsNone(doc["result"]["map_actions"])

    def test_no_expansion_of_exponent_outside_budget(self):
        self.request["levy"][0]["intensity"] = "1e1000000000"
        doc = recover_critical(self.request)
        self.assertEqual(doc["status"], "LIMIT_REACHED")
