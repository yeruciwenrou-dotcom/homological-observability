"""Public scientific invariants under equivalent descriptions of one experiment."""

import json
import math
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from homological_observability import (
    ChannelExperiment,
    RecordStudy,
    compare_observations,
    infer_history,
    load_task_schema,
    recover_critical,
)

FIXTURES = Path(__file__).parent / "fixtures"


def case(name):
    return json.loads((FIXTURES / name).read_text())


class ExperimentEquivalenceTests(unittest.TestCase):
    def test_product_conformations_cannot_hide_conversion(self):
        q = case("equivalence/slow-edge.json")
        reference = math.exp(-0.04)
        for exchange in [0, 20, 80, 100, 200]:
            rates = q["candidates"][0]["rates"]
            rates.update(forward=exchange, back=exchange)
            current = infer_history(q)
            decision = current["result"]["mixture"]["decision"]
            self.assertIs(decision["action"], True)
            self.assertAlmostEqual(
                decision["event_probability"],
                (1 - reference) / (1 - reference + 0.02 * reference),
                places=8,
            )
            future = dict(
                q, protocols=[{"name": "sensor", "times": q["record"]["times"]}]
            )
            del future["record"]
            risk = compare_observations(future)["result"]["protocols"][0][
                "mixture_risk"
            ]
            self.assertAlmostEqual(risk, 0.02 * reference, places=9)
        rates["slow"] = 0.0
        self.assertEqual(
            infer_history(q)["result"]["mixture"]["decision"]["event_probability"], 0
        )

    def test_old_evidence_survives_revision_and_roundtrip(self):
        q = case("revision/lineage.json")
        for prior in (True, False):
            if not prior:
                del q["weights"]["prior_values"]
            old = RecordStudy.from_request(q)
            original = old.run()
            for revised in (
                old.revise(),
                old.revise(target=dict(q["target"], name="unchanged event")),
                old.revise(record=q["record"]),
            ):
                actual = RecordStudy.from_request(revised.request()).run()
                self.assertEqual(actual["status"], original["status"])
                from copy import deepcopy

                outputs = [
                    deepcopy(doc["result"]["mixture"]) for doc in (actual, original)
                ]
                for output, doc in zip(outputs, (actual, original), strict=True):
                    qualification = (
                        (output or {})
                        .get("conditioned_weights", {})
                        .get("qualification")
                    )
                    if qualification:
                        # The archived inputs retain their own target and parent.
                        # The evidence identity and numerical result must agree.
                        self.assertEqual(
                            qualification.pop("formation_request"), doc["request"]
                        )
                        qualification.pop("original_artifact_request")
                        qualification.pop("original_artifact_sha256")
                self.assertEqual(*outputs)

    def test_posterior_weights_reach_losses_without_display_rounding(self):
        q = case("equivalence/normalized-weights.json")
        mix = infer_history(q)["result"]["mixture"]
        self.assertIs(mix["decision"]["action"], False)
        self.assertTrue(
            math.isclose(mix["decision"]["loss_if_negative"], 3e-16, rel_tol=1e-9)
        )
        self.assertTrue(
            math.isclose(mix["decision"]["loss_if_positive"], 4e-16, rel_tol=1e-9)
        )
        self.assertIn("log_values", mix["conditioned_weights"])

    def test_independent_coordinate_leaves_queried_action_exact(self):
        q = case("equivalence/independent-clock.json")
        for numerator, expected in [
            (59999999999999999999, [False]),
            (60000000000000000000, [False, True]),
            (60000000000000000001, [True]),
        ]:
            den = 10**20
            laws = q["opportunities"][0]["law"]
            laws[0]["probability"] = f"{den - numerator}/{den}"
            laws[1]["probability"] = f"{numerator}/{den}"
            d = recover_critical(q)["result"]
            self.assertGreater(len(d["target_pmf"]), 2)
            self.assertEqual(d["bounded_decision"]["feasible_actions"], expected)

    def test_exact_marginal_does_not_certify_joint_law(self):
        valid = Draft202012Validator(load_task_schema("critical-recovery")).is_valid
        q = case("equivalence/independent-clock.json")
        joint = recover_critical(q)
        self.assertTrue(valid(joint))
        joint["qualification"]["evidence"] = "rational_finite_law"
        self.assertFalse(valid(joint))
        q["levy"] = []
        exact = recover_critical(q)
        self.assertTrue(valid(exact))
        self.assertEqual(exact["qualification"]["evidence"], "rational_finite_law")

    def test_structure_reports_the_declared_preparation_scope(self):
        q = case("equivalence/slow-edge.json")
        exp = ChannelExperiment.from_request(q)
        prepared = exp.structure(q["target"])
        allowed = exp.structure(q["target"], preparation_scope="allowed")
        self.assertEqual(prepared["result"]["initial_states"], ["S"])
        self.assertEqual(set(allowed["result"]["initial_states"]), {"S", "P", "Q"})
        self.assertEqual(prepared["request"]["source"], q["source"])

    def test_common_cost_scale_preserves_action(self):
        q = case("equivalence/cost-scale.json")
        for scale in (1, 1e-200, math.ulp(0.0)):
            q["query"].update(false_positive=2 * scale, false_negative=scale)
            result = json.loads(json.dumps(infer_history(q), allow_nan=False))
            self.assertEqual(result["status"], "COMPLETE")
            d = result["result"]["mixture"]["decision"]
            self.assertIs(d["action"], True)
            self.assertGreater(d["event_probability"], 2 / 3)
            self.assertLessEqual(*d["risk_if_positive_range"])

    def test_window_and_certification_follow_effective_inputs(self):
        q = case("revision/named-clock.json")
        initial = infer_history(q)
        candidate = q["candidates"][0]
        candidate["segments"] = [
            {"start": 2, "rates": dict.fromkeys(candidate["rates"], 1e-320)}
        ]
        q["propagation"] = "auto"
        gamma = infer_history(q)
        self.assertEqual(initial["qualification"], gamma["qualification"])
        self.assertEqual(initial["result"]["pmf"], gamma["result"]["pmf"])
        self.assertNotEqual(initial["request_sha256"], gamma["request_sha256"])
