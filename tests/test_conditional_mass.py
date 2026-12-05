"""Regressions for action changes concealed by rounded probabilities."""

import json
import math
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

from homological_observability import recover_critical
from homological_observability.critical_recovery import render_recovery


class ConditionalMassTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(
            (Path(__file__).parent / "fixtures/revision/event53.json").read_text()
        )

    def test_report_keeps_positive_competing_mass_near_certainty(self):
        self.request["levy"] = []
        self.request["counts"] = {"uniform": 1}
        self.request["opportunities"] = self.request["opportunities"][:1]
        for exponent in (12, 40):
            with self.subTest(exponent=exponent):
                rare = Fraction(1, 10**exponent)
                self.request["opportunities"][0]["law"] = [
                    {"mark": [0], "probability": str(1 - rare)},
                    {"mark": [1], "probability": str(rare)},
                ]
                result = render_recovery(recover_critical(self.request))
                self.assertNotIn("retained mass: 100.000000%", result)
                self.assertIn(f"retained mass: 1 minus 1e-{exponent}", result)

    def test_rare_conditioned_residue_preserves_evidence_and_entropy_bounds(self):
        request = dict(
            schema_version=1,
            source="Direct +2 or two +1 jumps, distinguished by a hidden bit",
            operation="condition",
            group={"free_rank": 1, "finite_moduli": [2]},
            target={
                "codomain": {"free_rank": 0, "finite_moduli": [2]},
                "matrix": [[0, 1]],
            },
            target_shift=[0],
            readouts={
                "sum": {
                    "codomain": {"free_rank": 1, "finite_moduli": []},
                    "matrix": [[1, 0]],
                }
            },
            readout="sum",
            residue=[2],
            opportunities=[],
            counts={},
            limits={"event_cutoff": 1},
        )
        for exponent in (155, 160, 163):
            with self.subTest(exponent=exponent), localcontext() as context:
                context.prec = 500
                a = Decimal(10) ** -exponent
                b = a * a
                request["levy"] = [
                    {"mark": [1, 0], "intensity": str(a)},
                    {"mark": [2, 1], "intensity": str(b)},
                ]
                doc = recover_critical(request)
                self.assertEqual(doc["status"], "COMPLETE")
                r = doc["result"]
                evidence = (b + a * a / 2) * (-a - b).exp()
                lo, hi = map(Decimal.from_float, r["evidence_analytic_range"])
                self.assertLessEqual(lo, evidence)
                self.assertGreaterEqual(hi, evidence)
                self.assertGreaterEqual(
                    Decimal.from_float(r["unconditional_poisson_omission"]),
                    1 - (-a - b).exp() * (1 + a + b),
                )
                error = r["entropy_tail"]["absolute_entropy_error_bound_nats"]
                if exponent < 163:
                    self.assertGreaterEqual(error, math.log(3) - 2 * math.log(2) / 3)
                else:
                    self.assertIsNone(error)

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
