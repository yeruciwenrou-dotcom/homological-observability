"""Source continuation uses evidence and finite proofs, independently of action."""

import json
import math
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from homological_observability import RecordStudy, infer_history, verify_current_weights
from homological_observability.onboarding import run_onboard
from homological_observability.weight_knowledge import qualify_current_weights


class SourceWeightProofTests(unittest.TestCase):
    def setUp(self):
        self.table = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_text()
        )

    def original_prior(self):
        source = deepcopy(self.table["mechanism"])
        source["weights"] = {
            "basis": "prior",
            "source": "Original calibration",
            "values": {"dim": 0.5, "bright": 0.5},
        }
        return source

    def transfer(self, source):
        return run_onboard(dict(self.table, mechanism=source))

    def test_action_does_not_qualify_an_unproved_source_update(self):
        source = self.original_prior()
        source["candidates"][1]["rates"]["blue-unlit"] += 0.25
        for loss in (1, 2, 1e20):
            s = deepcopy(source)
            s["query"]["false_positive"] = loss
            with self.subTest(loss=loss):
                result = self.transfer(s)
                self.assertEqual(result["status"], "LIMIT_REACHED")
                self.assertEqual(
                    result["result"]["source_evidence"]["reason"],
                    "source_relative_likelihood_not_proved",
                )
                self.assertNotIn("posterior_request", result["result"])
                with self.assertRaisesRegex(ValueError, "not_proved"):
                    RecordStudy.from_request(s).next_experiment(
                        "B", [{"name": "blind", "times": [1.5]}]
                    )

    def test_raw_prior_can_rederive_an_exact_finite_posterior(self):
        for loss in (1, 2):
            source = self.original_prior()
            source["query"]["false_positive"] = loss
            numeric = infer_history(source)["result"]["mixture"]["conditioned_weights"]
            self.assertEqual(numeric["qualification"]["kind"], "derived_numeric")
            result = self.transfer(source)
            self.assertEqual(result["status"], "COMPLETE")
            prior = result["result"]["posterior_request"]["weights"]
            self.assertEqual(prior["values"], {"dim": 0.25, "bright": 0.75})
            self.assertEqual(prior["inheritance"]["source_request"], source)
            proof = prior["inheritance"]["relation"]["proof"]
            self.assertEqual(
                proof["witness"]["posterior_exact"], {"bright": "3/4", "dim": "1/4"}
            )
            self.assertEqual(proof["witness"]["status"], "certified")
            self.assertAlmostEqual(
                result["result"]["posterior"]["result"]["mixture"]["decision"][
                    "event_probability"
                ],
                -math.expm1(-3) / 2,
            )
            # Reusing the computed point itself still requires an explicit operation.
            self.assertEqual(
                self.transfer(dict(source, weights=numeric))["status"], "LIMIT_REACHED"
            )

    def absorbing_support(self, values):
        source = self.original_prior()
        rates = {"red-lit": 1, "blue-lit": 1, "red-unlit": 0, "blue-unlit": 0}
        source["candidates"] = [
            {"name": "dim", "rates": dict(rates)},
            {"name": "bright", "rates": dict(rates)},
            {"name": "closed", "rates": {n: 0 for n in rates}},
        ]
        source["weights"]["values"] = values
        return source

    def test_common_law_retains_the_original_values_and_logs(self):
        source = self.absorbing_support({"dim": 0.3, "bright": 0.7, "closed": 0})
        source["weights"]["log_values"] = {
            "dim": math.log(0.3),
            "bright": math.log(0.7),
            "closed": None,
        }
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        prior = result["result"]["posterior_request"]["weights"]
        original = prior["definition"]["origin"]["parent"]["origin"]
        for key in ("values", "log_values"):
            self.assertEqual(original[key], source["weights"][key])
        self.assertEqual(prior["inheritance"]["source_request"], source)
        self.assertEqual(
            prior["inheritance"]["relation"]["proof"]["method"],
            "common_observation_law_preserves_declared_prior",
        )

    def test_unique_support_is_exact_even_for_a_nondyadic_prior(self):
        source = self.absorbing_support({"dim": 0.1, "bright": 0.2, "closed": 0.7})
        source["candidates"][1]["rates"] = {
            n: 0 for n in source["candidates"][1]["rates"]
        }
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        expected = {"dim": 1.0, "bright": 0.0, "closed": 0.0}
        self.assertEqual(
            result["result"]["posterior_request"]["weights"]["values"], expected
        )
        numerical = infer_history(source)["result"]["mixture"]["conditioned_weights"]
        current = dict(source, weights=numerical)
        self.assertEqual(qualify_current_weights(current)["status"], "LIMIT_REACHED")
        self.assertEqual(
            qualify_current_weights(verify_current_weights(current))["status"],
            "QUALIFIED",
        )
        source["weights"]["log_values"] = {
            n: math.log(p) for n, p in source["weights"]["values"].items()
        }
        numerical = infer_history(source)["result"]["mixture"]["conditioned_weights"]
        self.assertNotIn("log_values", numerical)
        self.assertEqual(
            qualify_current_weights(
                verify_current_weights(dict(source, weights=numerical))
            )["status"],
            "QUALIFIED",
        )

    def test_strict_zero_normalization_has_an_explicit_representation_boundary(self):
        source = self.absorbing_support({"dim": 0.125, "bright": 0.375, "closed": 0.5})
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(
            result["result"]["posterior_request"]["weights"]["values"],
            {"dim": 0.25, "bright": 0.75, "closed": 0},
        )
        source["weights"]["values"] = {"dim": 0.25, "bright": 0.5, "closed": 0.25}
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        from homological_observability import ModelWeightDistribution

        prior = result["result"]["posterior_request"]["weights"]
        self.assertEqual(
            ModelWeightDistribution.from_document(prior["definition"]).exact_rational(),
            {"dim": Fraction(1, 3), "bright": Fraction(2, 3), "closed": 0},
        )
        source["weights"]["values"] = {"dim": 0.1, "bright": 0.1, "closed": 0.8}
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(
            result["result"]["posterior_request"]["weights"]["values"],
            {"dim": 0.5, "bright": 0.5, "closed": 0.0},
        )

    def test_conditional_log_precision_is_not_inferred_from_probability_values(self):
        source = self.absorbing_support({"dim": 0.125, "bright": 0.375, "closed": 0.5})
        source["weights"]["log_values"] = {
            n: math.log(p) for n, p in source["weights"]["values"].items()
        }
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        prior = result["result"]["posterior_request"]["weights"]
        self.assertEqual(
            prior["definition"]["origin"]["parent"]["origin"]["log_values"],
            source["weights"]["log_values"],
        )
        self.assertEqual(prior["values"]["closed"], 0)

    def test_inherited_proof_is_recomputed(self):
        result = self.transfer(self.original_prior())
        request = deepcopy(result["result"]["posterior_request"])
        request["weights"]["inheritance"]["relation"]["proof"]["witness"][
            "posterior_exact"
        ]["dim"] = "1/2"
        with self.assertRaisesRegex(ValueError, "proof changed"):
            infer_history(request)

    def test_subnormal_positive_support_and_illegal_zero_log(self):
        source = self.absorbing_support(
            {"dim": 1.0, "bright": math.ulp(0.0), "closed": 0.0}
        )
        source["weights"]["log_values"] = {
            "dim": 0.0,
            "bright": -744.5,
            "closed": None,
        }
        result = self.transfer(source)
        self.assertEqual(result["status"], "COMPLETE")
        prior = result["result"]["posterior_request"]["weights"]
        self.assertEqual(prior["values"]["bright"], math.ulp(0.0))
        self.assertEqual(
            prior["definition"]["origin"]["parent"]["origin"]["log_values"]["bright"],
            -744.5,
        )
        terms = {row["name"]: row for row in prior["definition"]["definition"]["terms"]}
        self.assertNotEqual(terms["bright"]["coefficient"], "0")
        self.assertEqual(terms["closed"]["coefficient"], "0")
        source["candidates"][1]["rates"].update({"red-lit": 2, "blue-lit": 2})
        self.assertEqual(self.transfer(source)["status"], "LIMIT_REACHED")
        source["weights"]["values"]["bright"] = 0.0
        with self.assertRaisesRegex(ValueError, "finite log weight"):
            self.transfer(source)

    def test_rederived_extension_retains_its_original_numeric_prior(self):
        source = self.original_prior()
        frame = {"ready": 1, "lit": 1, "unlit": 1}
        source["record"] = {"times": [1], "likelihoods": [frame]}
        numeric = infer_history(source)["result"]["mixture"]["conditioned_weights"]
        extended = deepcopy(source)
        extended["weights"] = deepcopy(numeric)
        extended["weights"]["source_record"] = deepcopy(source["record"])
        extended["record"] = {"times": [1, 1.5], "likelihoods": [frame, frame]}
        self.assertEqual(self.transfer(extended)["status"], "COMPLETE")
        extended["weights"]["prior_values"] = {
            "dim": 0.50000000000001,
            "bright": 0.49999999999999,
        }
        result = self.transfer(extended)
        self.assertEqual(result["status"], "INPUTS_REQUIRED")
        self.assertEqual(
            result["result"]["source_evidence"]["reason"], "source_prior_changed"
        )


if __name__ == "__main__":
    unittest.main()
