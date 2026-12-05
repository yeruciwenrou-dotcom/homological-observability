"""Regression cases for full-law decisions, evidence hand-off and instrument clocks."""

import io
import json
import math
import unittest
from copy import deepcopy
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

from homological_observability import RecordStudy, infer_history, recover_critical
from homological_observability.cli import _write
from homological_observability.critical_recovery import render_recovery
from homological_observability.onboarding import run_onboard
from homological_observability.record_io import render_record_result
from homological_observability.replay import _compare_science


def example(name):
    return json.loads(
        (
            Path(__file__).parent / "fixtures" / "full_law" / (name + ".json")
        ).read_bytes()
    )


class FullLawWorkflows(unittest.TestCase):
    def test_readout_ranking_changes_when_the_tail_is_resolved(self):
        req = example("ranking")
        coarse = recover_critical(req)
        self.assertEqual(
            coarse["result"]["readout_comparison"]["possible_best"],
            ["read_X", "read_Y"],
        )
        self.assertIn("unresolved", render_recovery(coarse))
        req["limits"] = {"tail": 1e-12}
        tight = recover_critical(req)
        self.assertEqual(
            tight["result"]["readout_comparison"]["possible_best"], ["read_Y"]
        )
        for label, exact in (("read_Y", 0.98), ("read_X", (1 + math.exp(-0.1)) / 2)):
            lo, hi = tight["result"]["schemes"][label]["map_success_analytic_range"]
            self.assertLessEqual(lo, exact + 1e-15)
            self.assertGreaterEqual(hi, exact - 1e-15)

    def test_rare_poisson_uncertainty_survives_in_both_full_law_intervals(self):
        # Conditional on at least one fair opportunity, the hidden bit is fair.
        # With invisible unit flips instead, its odd-parity probability is known.
        for rate in (1e-8, 1e-22):
            for op in ("average", "compare_given_counts"):
                with self.subTest(rate=rate, op=op), localcontext() as context:
                    context.prec = 90
                    request = example("ranking")
                    request["operation"] = op
                    request["limits"] = {"tail": 1e-12}
                    request["readouts"] = {
                        "blind": {
                            "codomain": {"free_rank": 0, "finite_moduli": []},
                            "matrix": [],
                        },
                        "complete": request["target"],
                    }
                    if op == "average":
                        del request["counts"]
                        request["levy"] = []
                        request["opportunities"][0].update(
                            rate=rate,
                            law=[
                                {"mark": [0, 0], "probability": "1/2"},
                                {"mark": [1, 0], "probability": "1/2"},
                            ],
                        )
                        exponent = -Decimal.from_float(rate)
                    else:
                        request["counts"] = {}
                        request["opportunities"] = []
                        request["levy"] = [{"mark": [1, 0], "intensity": rate}]
                        exponent = -2 * Decimal.from_float(rate)
                    risk = (1 - exponent.exp()) / 2
                    doc = recover_critical(request)
                    rows = doc["result"]["schemes"]
                    if rate == 1e-22:
                        self.assertIn(
                            "Retained success mass: approximately 100%",
                            render_recovery(doc),
                        )
                    for quantity, expected in (("risk", risk), ("success", 1 - risk)):
                        lo, hi = rows["blind"][f"map_{quantity}_analytic_range"]
                        self.assertLessEqual(Decimal.from_float(lo), expected)
                        self.assertGreaterEqual(Decimal.from_float(hi), expected)
                    self.assertEqual(
                        rows["complete"]["map_success_analytic_range"], [1, 1]
                    )
                    self.assertEqual(
                        rows["complete"]["map_risk_analytic_range"], [0, 0]
                    )

    def test_replay_preserves_an_unordered_set_of_competing_readouts(self):
        req = example("ranking")
        req["readouts"] = dict(reversed(req["readouts"].items()))
        original = recover_critical(req)
        reloaded = recover_critical(json.loads(json.dumps(req, sort_keys=True)))
        self.assertTrue(_compare_science(original, reloaded)["same_scientific_result"])

    def test_identity_recovery_is_one_even_on_omitted_histories(self):
        req = example("ranking")
        req["readouts"] = {"direct": req["target"]}
        req["limits"] = {"event_cutoff": 0}
        for op in ("compare_given_counts", "average"):
            req["operation"] = op
            if op == "average":
                del req["counts"]
            doc = recover_critical(req)
            row = doc["result"]["schemes"]["direct"]
            self.assertLess(row["map_success_retained_submeasure"], 0.96)
            self.assertEqual(row["full_law_identity"], "readout_equals_target_map")
            self.assertEqual(row["map_success_analytic_range"], [1, 1])
            self.assertEqual(row["map_risk_analytic_range"], [0, 0])
            self.assertIn("100.00%", render_recovery(doc))

    def test_required_opportunities_are_reportable(self):
        req = example("ranking")
        del req["counts"]
        doc = recover_critical(req)
        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
        self.assertIn("prepare", render_recovery(doc))

    def test_resolved_mixture_and_its_independent_followup(self):
        req = example("mixture")
        study = RecordStudy.from_request(req)
        doc = study.run()
        self.assertEqual(doc["status"], "LIMIT_REACHED")
        self.assertEqual(
            doc["result"]["decision_scope"]["unresolved_models"], ["symmetric"]
        )
        mixture = doc["result"]["mixture"]
        self.assertIs(mixture["decision"]["action"], True)
        self.assertAlmostEqual(mixture["decision"]["risk"], 0.3)
        self.assertIn("70.00%", render_record_result(doc).splitlines()[2])
        protocols = [{"name": "endpoint", "times": [1]}]
        from homological_observability import adopt_current_weights

        with self.assertRaisesRegex(ValueError, "resolve the current evidence"):
            study.next_experiment("unqualified", [{"name": "endpoint", "times": [1]}])
        current = dict(study.request(), weights=mixture["conditioned_weights"])
        study = RecordStudy.from_request(
            adopt_current_weights(current, note="Use this numerical point for planning")
        )
        follow = study.next_experiment("second", protocols)
        self.assertEqual(follow["request"]["weights"]["values"], mixture["weights"])
        req["weights"]["values"] = {"symmetric": 1, "biased": 0}
        # The old action still ties, but the source model is already known.
        tied = RecordStudy.from_request(req)
        self.assertEqual(tied.run()["status"], "LIMIT_REACHED")
        self.assertEqual(
            tied.next_experiment("second", protocols)["request"]["weights"]["values"],
            {"symmetric": 1, "biased": 0},
        )
        req["limits"] = {"max_steps": 1}
        with self.assertRaises(ValueError):
            RecordStudy.from_request(req).next_experiment("second", protocols)

    def test_positive_tail_and_exact_zero(self):
        req = example("tiny-clock")
        for rate in (1e-170, 0.0, 1.0):
            req["candidates"][0]["rates"] = {"ab": rate, "ba": rate}
            doc = infer_history(req)
            result = doc["result"]
            for row in (result["models"][0], result["mixture"]):
                bound = row["conditional_truncation_bound"]
                if rate:
                    self.assertGreater(bound, 0)
                else:
                    self.assertEqual(bound, 0)
            if rate == 1e-170:
                self.assertIs(result["mixture"]["decision"]["action"], False)
                changed = deepcopy(doc)
                changed["result"]["mixture"]["conditional_truncation_bound"] = 0.0
                self.assertFalse(
                    _compare_science(changed, doc)["same_scientific_result"]
                )

    def test_nanosecond_record_with_absolute_second_origin(self):
        ticks = ["1700000000.000000001", "1700000000.000000002", "1700000000.000000003"]
        req = dict(
            schema_version=1,
            source="acquisition clock",
            goal="displacement",
            units={"time": "s", "position": "nm"},
            mapping={"time": 0, "position": 1, "symbol": 2},
            rows=[[v, i, "x"] for i, v in enumerate(ticks)],
        )
        result = run_onboard(req)["result"]
        self.assertEqual(result["record_clock"]["absolute_coordinates"], ticks)
        self.assertEqual(result["window"], [ticks[0], ticks[-1]])
        restored = [
            Fraction(result["record_clock"]["origin"]) + Fraction(str(t))
            for t in result["record"]["times"]
        ]
        self.assertEqual(restored, list(map(Fraction, ticks)))
        req["goal"] = "physical_count"
        partial = run_onboard(req)["result"]
        self.assertNotIn("times", partial["posterior_request"]["record"])
        req["preparation_origin"] = ticks[0]
        resumed = run_onboard(req)["result"]
        self.assertEqual(
            list(map(Fraction, resumed["posterior_request"]["record"]["times"])),
            [0, Fraction(1, 10**9), Fraction(2, 10**9)],
        )

    def test_legacy_stream_roundtrips_unicode_json(self):
        value = {"source": "转子 → 𝛥"}
        raw = io.BytesIO()
        stream = io.TextIOWrapper(
            raw, encoding="cp1252", errors="strict", write_through=True
        )
        _write(json.dumps(value, ensure_ascii=False), file=stream)
        self.assertEqual(json.loads(raw.getvalue()), value)
