"""Only certified risk differences can establish the value of model identity."""

import json
import math
import unittest
from copy import deepcopy
from pathlib import Path

from homological_observability import RecordStudy, infer_history, verify_current_weights
from homological_observability.onboarding import run_onboard
from homological_observability.record_io import render_record_result


class FiniteModelValueReportTests(unittest.TestCase):
    def result(self, left, right, fp, fn):
        source, destination = json.loads(
            (Path(__file__).parent / "fixtures/finite_weights/paired.json").read_text()
        )
        source["weights"]["values"] = {
            "left": left,
            "right": right,
            "closed": 1 - left - right,
        }
        return (
            RecordStudy.from_request(source)
            .next_record(
                "B",
                destination["record"],
                initial=destination["initial"],
                target=destination["target"],
                query={"kind": "nonzero", "false_positive": fp, "false_negative": fn},
            )
            .run()
        )

    def test_exact_gain_even_when_both_mixture_actions_are_optimal(self):
        for left, right, fp, fn, gain in (
            (0.25, 0.5, 9, 19, "12/7"),
            (0.5, 0.25, 9, 11, "12/5"),
            (0.25, 0.25, 3, 5, "3/4"),
        ):
            with self.subTest(gain=gain):
                doc = self.result(left, right, fp, fn)
                self.assertTrue(
                    doc["result"]["mixture"]["decision"]["both_actions_optimal"]
                )
                self.assertIn(
                    f"reduce expected loss by exactly {gain} loss units.",
                    render_record_result(doc),
                )

    def test_interval_gain_needs_separated_risk_bounds(self):
        doc = self.result(0.25, 0.5, 9, 19)
        for known, message in (
            (["3", "4"], "reduce expected loss by [1, 3] loss units"),
            (
                ["4", "5"],
                "gain from identifying the model on this record is unresolved",
            ),
            (["6", "6"], "leave the optimal expected loss unchanged"),
        ):
            with self.subTest(known=known):
                # Widen the supplied certificate while keeping the original
                # point estimates. The renderer must follow the certificate.
                sample = deepcopy(doc)
                proof = sample["result"]["finite_conditioning"]
                proof["decision"]["risk_false_interval"] = ["5", "6"]
                proof["decision"]["risk_true_interval"] = ["5", "7"]
                proof["risk_with_model_known_range"] = known
                report = render_record_result(sample)
                self.assertIn(message, report)
                self.assertNotIn("reduce expected loss by exactly", report)

    def test_subnormal_display_requires_an_authoritative_saved_log(self):
        doc = self.result(0.25, 0.5, 1, 1)
        # A probability of 3/4 of the smallest binary64 value rounds up to one
        # whole unit. The finite solver's saved log is a more accurate display.
        smallest = math.ulp(0.0)
        log_p = math.log(smallest) + math.log(0.75)
        aggregate = doc["result"]["mixture"]["decision"]
        aggregate.update(
            event_probability=smallest,
            zero_probability=1.0,
            risk=smallest,
            log_event_probability=log_p,
            log_risk=log_p,
        )
        proof = doc["result"]["finite_conditioning"]
        proof["point_estimate_method"] = "exact_rational"
        authoritative = render_record_result(doc).splitlines()[2]
        self.assertIn(f"Nonzero probability exp({log_p:.8g})", authoritative)
        self.assertIn(f"Expected loss exp({log_p:.8g})", authoritative)
        del proof["point_estimate_method"]
        self.assertNotIn("exp(", render_record_result(doc).splitlines()[2])
        aggregate["event_probability"] = 0
        aggregate.pop("log_event_probability")
        self.assertIn("Nonzero probability 0.00%", render_record_result(doc))

    def test_nonpoint_certificate_names_its_midpoint_and_both_bounds(self):
        doc = self.result(0.25, 0.5, 1, 1)
        proof = doc["result"]["finite_conditioning"]
        proof.update(
            point_estimate_method="rational_interval_midpoint",
            event_probability_range=["1/3", "2/3"],
        )
        report = render_record_result(doc)
        self.assertIn("midpoint of its certified rational interval", report)
        self.assertIn("[0.333333333333, 0.666666666667]", report)

    def test_numerical_reread_reports_only_a_resolved_truncation_gain(self):
        table = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_text()
        )
        table["mechanism"] = verify_current_weights(table["mechanism"])
        formed = run_onboard(table)["result"]["posterior"]
        current = dict(
            formed["request"],
            weights=formed["result"]["mixture"]["conditioned_weights"],
        )
        for query, message in (
            ({"kind": "nonzero"}, "at least 16.5718 percentage points"),
            ({"kind": "integer"}, "at least 16.5718 percentage points"),
            (
                {"kind": "nonzero", "false_positive": 1e100, "false_negative": 1},
                "unresolved",
            ),
        ):
            with self.subTest(query=query):
                result = infer_history(dict(current, query=query))
                self.assertEqual(result["status"], "COMPLETE")
                line = render_record_result(result).splitlines()[3]
                self.assertIn(message, line)
                if message != "unresolved":
                    self.assertIn("Floating-point rounding is unenclosed", line)
        # If the reported lower gap overlaps zero, no positive improvement
        # can be read from it, even with the original well-separated centers.
        result = infer_history(dict(current, query={"kind": "nonzero"}))
        result["result"]["error_ledger"]["risk_with_model_known_range"] = ["0", "1"]
        self.assertIn("unresolved", render_record_result(result).splitlines()[3])
