"""Coordinate changes, exact ties, and completeness of requested research tasks."""

import io
import json
import math
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import Mock

from homological_observability.cli import _line
from homological_observability.critical_recovery import (
    render_recovery,
    run_critical_request,
)
from homological_observability.onboarding import render_onboard, run_onboard
from homological_observability.posterior import infer_target_posterior


def fixture(name):
    return json.loads(
        (
            Path(__file__).parent / "fixtures/calibrated_decisions" / (name + ".json")
        ).read_bytes()
    )


class CalibratedDecisions(unittest.TestCase):
    def test_gate_and_preparation(self):
        req = fixture("ordinary")
        for unit, scale in (("s", 1), ("ns", 10**9)):
            original = fixture("ordinary")
            original["units"]["time"] = unit
            for row in original["rows"]:
                row["t"] = str(Fraction(row["t"]) * scale)
            doc = run_onboard(original)
            self.assertIn("Input record: 2 frames", render_onboard(doc))
            p = doc["result"]["posterior"]
            decision = p["result"]["models"][0]["decision"]
            self.assertAlmostEqual(
                decision["event_probability"], -math.expm1(-1), places=13
            )
            self.assertIs(decision["action"], True)
            self.assertEqual(
                p, infer_target_posterior(doc["result"]["posterior_request"])
            )
        req["preparation_origin"] = "1700000000.499999"
        req["mechanism"]["candidates"][0]["segments"][0]["start"] = "0.000001"
        p = run_onboard(req)["result"]["posterior"]["result"]["models"][0]
        self.assertAlmostEqual(
            p["decision"]["event_probability"], -math.expm1(-1), places=13
        )

    def test_conditional_route_across_a_binary_breakpoint(self):
        doc = run_onboard(fixture("clock-oracle"))
        p = doc["result"]["posterior"]["result"]["models"][0]
        self.assertAlmostEqual(
            p["decision"]["event_probability"], 0.7006016708821943, places=13
        )

    def test_missing_preparation_points_to_original_settings(self):
        q = fixture("ordinary")
        del q["preparation_origin"]
        q["rows"] = [{"t": f"1700000000.00000000{i}", "y": "x"} for i in (1, 2, 3)]
        d = run_onboard(q)
        self.assertEqual(d["status"], "INPUTS_REQUIRED")
        self.assertIn("CSV settings", render_onboard(d))
        self.assertIn("preparation_origin", render_onboard(d))

    def test_perfect_decoders_and_measure_permutations(self):
        q = fixture("two-perfect-readouts")
        for op in ("compare_given_counts", "average"):
            q["operation"] = op
            if op == "average":
                del q["counts"]
            for _ in range(2):
                q["levy"].reverse()
                result = run_critical_request(q)["result"]
                comparison = result["readout_comparison"]
                self.assertEqual(comparison["verdict"], "exact_tie")
                self.assertEqual(comparison["possible_best"], ["label_2X", "pair_XZ"])
                self.assertTrue(
                    all(x == [1, 1] for x in comparison["success_bounds"].values())
                )

    def test_exact_half_tie_and_sub_ulp_separation(self):
        q = fixture("tie-no-tail")
        doc = run_critical_request(q)
        self.assertEqual(doc["result"]["readout_comparison"]["verdict"], "exact_tie")
        self.assertIn("tie exactly", render_recovery(doc))
        delta = Fraction(1, 10**24)
        q["opportunities"][0]["law"] = [
            {"mark": mark, "probability": str(p)}
            for mark, p in [
                ([0, 0], Fraction(1, 2)),
                ([0, 1], Fraction(1, 4) - delta),
                ([1, 0], Fraction(1, 4) + delta),
            ]
        ]
        result = run_critical_request(q)["result"]["readout_comparison"]
        self.assertEqual(result["possible_best"], ["read_X"])
        self.assertEqual(result["verdict"], "unique_best")
        scores = result["exact_finite_success"]
        self.assertGreater(Fraction(scores["read_X"]), Fraction(scores["read_Y"]))

    def test_requested_explanation_preserves_measurement_and_core(self):
        target = json.loads(
            (Path(__file__).parent.parent / "examples/dfr_target.json").read_bytes()
        )
        target.update(explain=True, limits={"max_explanation_cycles": 1})
        q = {
            "schema_version": 1,
            "source": "position samples",
            "goal": "displacement",
            "units": {"time": "s", "position": "nm"},
            "mapping": {"time": 0, "position": 1},
            "rows": [[0, 2], [1, 5]],
            "structure": target,
        }
        d = run_onboard(q)
        self.assertEqual(d["status"], "LIMIT_REACHED")
        self.assertEqual(d["result"]["structure"]["status"], "COMPLETE")
        self.assertEqual(
            d["result"]["structure"]["explanation_status"], "LIMIT_REACHED"
        )
        self.assertEqual(d["result"]["measured_displacement"]["value"], 3)

    def test_progress_flushes_selected_stream(self):
        stream = Mock(wraps=io.StringIO())
        _line("frequency 2", file=stream, flush=True)
        stream.flush.assert_called_once_with()
        self.assertEqual(stream.getvalue(), "frequency 2\n")
