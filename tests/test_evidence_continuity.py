"""Cross-entry tests for the independent dev3 research examples."""

import json
import math
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from jsonschema import Draft202012Validator

from homological_observability import (
    ChannelExperiment,
    compare_observations,
    infer_history,
    load_task_schema,
    recover_critical,
)
from homological_observability.record_io import render_record_result


def case(name):
    return json.loads(
        (Path(__file__).parent / "fixtures" / "revision" / (name + ".json")).read_text()
    )


class EvidenceContinuityTests(unittest.TestCase):
    def test_external_weights_for_an_informative_first_frame(self):
        q = case("lineage")
        device = ChannelExperiment.from_request(q)
        prior = dict(slow=0.7, fast=0.3)

        def marginal(rate):
            return 0.1 + 0.8 * -math.expm1(-0.4 * rate)

        weights = {
            c["name"]: prior[c["name"]] * marginal(c["rates"]["convert"])
            for c in q["candidates"]
        }
        norm = sum(weights.values())
        weights = {k: v / norm for k, v in weights.items()}
        study = device.record(
            "specimen",
            {"times": [0.4], "symbols": ["1"]},
            target=q["target"],
            query={"kind": "nonzero"},
            weights={
                "basis": "conditioned_on_current_record",
                "source": "independent first-frame inference",
                "values": weights,
            },
        )
        for symbol, expected in [("0", 0.21350775952265713), ("1", 0.9565008164908549)]:
            amended = study.revise(record={"times": [0.4, 1], "symbols": ["1", symbol]})
            result = infer_history(json.loads(json.dumps(amended.request())))["result"][
                "mixture"
            ]
            self.assertAlmostEqual(result["decision"]["event_probability"], expected)
            self.assertIs(result["decision"]["action"], expected > 0.5)
            rerun = amended.revise(query={"kind": "nonzero", "false_negative": 2}).run()
            self.assertEqual(rerun["result"]["mixture"]["weights"], result["weights"])
        replaced = study.revise(record={"times": [0.4], "symbols": ["0"]}).run()
        self.assertEqual(replaced["status"], "INPUTS_REQUIRED")

    def test_only_compatible_mechanisms_are_inherited(self):
        q = case("compatible")
        study = ChannelExperiment.from_request(q).record(
            "first", q["record"], target=q["target"], query=q["query"]
        )
        trial = study.next_experiment("second", [dict(name="end", times=[1])])
        self.assertEqual(
            trial["request"]["acquisition"]["excluded_by_previous_observation"], ["off"]
        )
        self.assertAlmostEqual(
            trial["result"]["protocols"][0]["mixture_risk"], 0.3160602794
        )
        self.assertTrue(
            Draft202012Validator(
                load_task_schema("marked-protocol-comparison")
            ).is_valid(trial)
        )

    def test_named_enclosure_and_future_rate_breakpoint(self):
        q = case("named-clock")
        certified = infer_history(q)
        self.assertEqual(certified["status"], "COMPLETE")
        self.assertEqual(certified["request"], q)
        self.assertEqual(certified["qualification"]["evidence"], "outward_enclosure")
        self.assertLess(certified["result"]["total_variation_upper"], 1e-4)
        self.assertTrue(
            Draft202012Validator(load_task_schema("enclosed-posterior")).is_valid(
                certified
            )
        )
        del q["certification"]
        first = infer_history(q)
        q["candidates"][0]["segments"] = [dict(start=2, rates={"tick": 20})]
        later = infer_history(q)
        self.assertEqual(
            later["result"]["models"][0]["pmf"], first["result"]["models"][0]["pmf"]
        )

    def test_detector_units_and_mixed_losses(self):
        for unit, time, rate in (("s", 0.001, 1e-197), ("ms", 1, 1e-200)):
            q = case("detector")
            q["time_unit"], q["record"]["times"] = unit, [time]
            q["candidates"][0]["rates"] = dict(A=rate, B=rate)
            d = infer_history(q)["result"]["mixture"]["decision"]
            self.assertAlmostEqual(d["event_probability"], 13 / 19)
            self.assertIs(d["action"], True)
        doc = infer_history(case("mixture"))
        d = doc["result"]["mixture"]["decision"]
        self.assertTrue(math.isclose(d["loss_if_negative"], 1e-199))
        self.assertTrue(math.isclose(d["loss_if_positive"], 1e-200))
        self.assertIs(d["action"], True)
        self.assertIn("exp(", render_record_result(doc))

    def test_prospective_risk_is_joint_loss_over_possible_measurements(self):
        doc = compare_observations(case("prospective"))
        rows = doc["result"]["protocols"]
        self.assertEqual(doc["status"], "COMPLETE")
        for row in rows[:2]:
            self.assertTrue(math.isclose(row["mixture_risk"], 1e-50))
        self.assertEqual(rows[2]["mixture_risk"], 0.0)

    def test_hidden_clock_and_exact_loss_scale(self):
        q = case("critical")
        for scale in (1, 2**53 + 1):
            q["event"].update(false_positive=3 * scale, false_negative=2 * scale)
            d = recover_critical(q)["result"]["bounded_decision"]
            self.assertEqual(d["feasible_actions"], [False, True])
            self.assertEqual(d["action_status"], "exact_tie")
            lo, hi = d["risk_analytic_range"]
            self.assertLessEqual(Fraction(lo), Fraction(6 * scale, 5))
            self.assertLessEqual(Fraction(6 * scale, 5), Fraction(hi))

    def test_numerical_evidence_agrees_with_payload(self):
        q = case("prospective")
        q["limits"] = {"max_cells": 1}
        limited = compare_observations(q)
        check = Draft202012Validator(
            load_task_schema("marked-protocol-comparison")
        ).is_valid
        self.assertTrue(check(limited))
        self.assertEqual(limited["qualification"]["evidence"], "no_probability_result")
        forged = deepcopy(limited)
        forged["qualification"]["evidence"] = "truncation_with_unenclosed_rounding"
        self.assertFalse(check(forged))
