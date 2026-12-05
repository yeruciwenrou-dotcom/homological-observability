"""Regression tests for loss-sensitive decisions and scientific replay."""

import json
import math
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

from homological_observability import (
    compare_recording_protocols,
    infer_target_posterior,
    load_task_schema,
    run_critical_request,
)
from homological_observability.onboarding import run_onboard
from homological_observability.record_io import recording_example, render_record_result
from homological_observability.replay import _compare_science


def request(name):
    path = Path(__file__).parent / "fixtures" / "decision_revision" / (name + ".json")
    return json.loads(path.read_text())


class DecisionRevisionTests(unittest.TestCase):
    def test_update_with_additional_counter(self):
        req = request("partial-onboard")
        self.assertEqual(run_onboard(req)["status"], "INPUTS_REQUIRED")
        model = req["mechanism"]
        model["weights"] = dict(
            basis="prior", source="before frames", values={"slow": 0.5, "fast": 0.5}
        )
        model["weights"] = infer_target_posterior(model)["result"]["mixture"][
            "conditioned_weights"
        ]
        doc = run_onboard(req)["result"]["posterior"]
        mix = doc["result"]["mixture"]
        self.assertAlmostEqual(mix["weights"]["fast"], 0.05720234, places=7)
        self.assertAlmostEqual(
            mix["decision"]["event_probability"], 0.06619790904985877
        )
        same = dict(
            doc["request"],
            weights=mix["conditioned_weights"],
            query={"kind": "integer"},
        )
        reused = infer_target_posterior(same)["result"]["mixture"]["weights"]
        for name, value in mix["weights"].items():
            self.assertAlmostEqual(reused[name], value, places=14)
        changed = deepcopy(same)
        changed["record"]["counter"]["value"] = 1
        direct = infer_target_posterior(changed)
        changed["weights"] = dict(
            basis="prior", source="before frames", values={"slow": 0.5, "fast": 0.5}
        )
        self.assertEqual(
            direct["result"]["mixture"]["pmf"],
            infer_target_posterior(changed)["result"]["mixture"]["pmf"],
        )

    def test_all_conditional_readouts_use_exact_fiber(self):
        req = request("critical-independent-mark")
        for count in (79, 80, 81):
            req["counts"]["trials"] = count
            req["residue"] = [count]
            r = run_critical_request(req)["result"]
            self.assertEqual([p["probability"] for p in r["target_pmf"]], [0.7, 0.3])
            self.assertEqual((r["map_success"], r["map_risk"]), (0.7, 0.3))
            self.assertAlmostEqual(r["entropy_nats"], 0.6108643020548935)
            self.assertEqual(r["bounded_decision"]["event_probability_retained"], 0.3)
            self.assertAlmostEqual(r["log_evidence"], -count * math.log(11000))
            self.assertGreater(r["evidence_analytic_range"][1], 0)
        del req["target_shift"]
        self.assertEqual(
            run_critical_request(req)["result"]["relative_target"]["map_risk"], 0.3
        )

    def test_loss_qualified_conditioning_and_refinement(self):
        doc = infer_target_posterior(request("cost-record"))
        self.assertEqual(doc["status"], "COMPLETE")
        d = doc["result"]["mixture"]["decision"]
        self.assertIs(d["action"], True)
        self.assertAlmostEqual(d["event_probability"] / 1e-9, 4.1666666493)
        self.assertAlmostEqual(d["loss_if_negative"], 4.1666666493)
        doc = compare_recording_protocols(request("cost-identical-info"))
        self.assertEqual(doc["status"], "COMPLETE")
        for p in doc["result"]["protocols"]:
            self.assertAlmostEqual(p["mixture_risk"], 1)
            lo, hi = p["mixture_risk_truncation_range"]
            self.assertLessEqual(lo, hi)

    def test_extreme_paired_costs_are_finite(self):
        req = request("cost-1e307-request")
        large = compare_recording_protocols(req)
        json.dumps(large, allow_nan=False)
        self.assertEqual(large["status"], "COMPLETE")
        req["query"].update(false_positive=1, false_negative=1)
        small = compare_recording_protocols(req)
        for a, b in zip(large["result"]["protocols"], small["result"]["protocols"]):
            self.assertAlmostEqual(a["mixture_risk"] / 1e307, b["mixture_risk"])
            for k in ("paired_improvement_interval", "mixture_risk_interval"):
                self.assertLessEqual(*a[k])
                for x, y in zip(a[k], b[k]):
                    self.assertAlmostEqual(x / 1e307, y)

    def test_seconds_and_milliseconds_have_same_integer_and_alias_bound(self):
        for adaptive in (False, True):
            req = request("clock-s")
            if adaptive:
                del req["numerics"]["grid_size"]
            a = infer_target_posterior(req)
            req["time_unit"] = "ms"
            req["model"]["channels"][0][2] /= 1000
            req["record"]["times"] = [1000 * t for t in req["record"]["times"]]
            b = infer_target_posterior(req)
            self.assertEqual((a["status"], b["status"]), ("COMPLETE", "COMPLETE"))
            for key in (
                "fourier_grid_size",
                "map_candidate",
                "conditional_alias_tv_upper",
            ):
                self.assertEqual(a["result"][key], b["result"][key])

    def test_sparse_replay_and_exact_contracts(self):
        a = dict(
            schema_name="test",
            status="COMPLETE",
            basis={"matrix": [1]},
            result={"pmf": [{"value": 0, "probability": 1.0}]},
        )
        b = deepcopy(a)
        b["result"]["pmf"].insert(0, {"value": -9, "probability": 3.25e-17})
        self.assertTrue(_compare_science(a, b)["same_scientific_result"])
        b["basis"]["matrix"] = [2]
        self.assertFalse(_compare_science(a, b)["same_scientific_result"])
        b = deepcopy(a)
        b["result"]["pmf"] *= 2
        self.assertFalse(_compare_science(a, b)["same_scientific_result"])
        a["result"] = {"success_analytic_range": [0.75, 0.75]}
        b["result"] = {"success_analytic_range": [0.75000000005, 0.75000000005]}
        self.assertFalse(_compare_science(a, b)["same_scientific_result"])
        doc = infer_target_posterior(request("clock-s"))
        schema = Draft202012Validator(load_task_schema("enclosed-posterior"))
        self.assertTrue(schema.is_valid(doc))
        for edit in (
            {"unique_map_certified": True},
            {"pmf": "unknown"},
            {"confidence_threshold_met": True},
        ):
            self.assertFalse(
                schema.is_valid(dict(doc, result=dict(doc["result"], **edit)))
            )

    def test_competing_counts_and_budget_in_report(self):
        req = recording_example("posterior", "two-contact-gross")
        report = render_record_result(infer_target_posterior(req))
        for text in (
            "-1 (50.00%)",
            "+1 (50.00%)",
            "source turnstile clicks",
            "numerically indistinguishable",
        ):
            self.assertIn(text, report)
        req = recording_example("compare-protocols", "two-contact")
        req["protocols"] = [dict(name="long", times=[i / 64 for i in range(1, 14)])]
        doc = compare_recording_protocols(req)
        self.assertEqual(doc["status"], "LIMIT_REACHED")
        self.assertIn("8,192", render_record_result(doc))
        self.assertEqual(doc["result"]["required_limits"]["max_records"], 8192)
