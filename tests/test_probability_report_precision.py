"""Retain decision-relevant precision in public probability reports."""

import math
import unittest
from copy import deepcopy

from homological_observability import infer_history
from homological_observability.record_io import render_record_result


def absorption(horizon, false_positive=1, observed=None):
    return {
        "schema_version": 2,
        "time_unit": "s",
        "source": "Constant-rate irreversible conversion",
        "model": {
            "states": ["ready", "done"],
            "channels": [{"id": "convert", "from": "ready", "to": "done"}],
        },
        "initial": {"ready": 1},
        "emissions": (
            {"ready": {"r": 1}, "done": {"d": 1}}
            if observed
            else {"ready": {"blind": 1}, "done": {"blind": 1}}
        ),
        "candidates": [{"name": "single", "rates": {"convert": 1}}],
        "target": {"name": "conversion", "increments": {"convert": 1}},
        "query": {"kind": "nonzero", "false_positive": false_positive},
        "record": {"times": [horizon], "symbols": [observed or "blind"]},
    }


class ProbabilityReportPrecision(unittest.TestCase):
    def test_near_threshold_reports_distinguish_opposite_actions(self):
        for probability, text, action in (
            (0.50004, "50.004%", True),
            (0.49996, "49.996%", False),
        ):
            with self.subTest(probability=probability):
                request = absorption(1, observed="d")
                request["model"]["channels"].append(
                    {"id": "bypass", "from": "ready", "to": "done"}
                )
                request["candidates"][0]["rates"] = {
                    "convert": probability,
                    "bypass": 1 - probability,
                }
                doc = infer_history(request)
                original = deepcopy(doc)
                decision = doc["result"]["models"][0]["decision"]
                self.assertEqual(doc["status"], "COMPLETE")
                self.assertIs(decision["action"], action)
                report = render_record_result(doc)
                self.assertIn("Nonzero probability " + text, report)
                self.assertIn("Action losses:", report)
                self.assertIn("0.49996", report)
                self.assertIn("0.50004", report)
                self.assertEqual(doc, original)

    def test_near_one_uses_the_computed_zero_probability(self):
        for horizon in (37, 40):
            with self.subTest(horizon=horizon):
                doc = infer_history(absorption(horizon))
                decision = doc["result"]["models"][0]["decision"]
                self.assertTrue(
                    math.isclose(
                        decision["zero_probability"],
                        math.exp(-horizon),
                        rel_tol=1e-13,
                    )
                )
                self.assertIs(decision["action"], True)
                report = render_record_result(doc)
                self.assertIn(f"1 minus {math.exp(-horizon):.4g}", report)
                self.assertNotIn("Nonzero probability 100", report)
                self.assertNotIn("1 minus 1.11e-16", report)

    def test_large_cost_keeps_both_losses_and_threshold_tail_visible(self):
        doc = infer_history(absorption(40, 10**18))
        decision = doc["result"]["models"][0]["decision"]
        self.assertIs(decision["action"], False)
        self.assertTrue(
            math.isclose(decision["loss_if_positive"], 10**18 * math.exp(-40))
        )
        report = render_record_result(doc)
        self.assertIn("Nonzero probability 1 minus 4.248e-18", report)
        self.assertIn("reporting threshold 1 minus", report)
        self.assertIn("e-18", report)
        self.assertIn("report nonzero 4.24835; report zero 1 (loss units)", report)

    def test_exact_endpoints_and_ordinary_probabilities_remain_readable(self):
        for observed, action, probability in (
            ("d", True, "100.00%"),
            ("r", False, "0.00%"),
        ):
            with self.subTest(observed=observed):
                doc = infer_history(absorption(40, 10**18, observed))
                self.assertIs(doc["result"]["models"][0]["decision"]["action"], action)
                self.assertIn(
                    "Nonzero probability " + probability, render_record_result(doc)
                )
        ordinary = render_record_result(infer_history(absorption(4)))
        self.assertIn("Nonzero probability 98.17%, reporting threshold 50.0%", ordinary)
        self.assertNotIn("Action losses:", ordinary)
