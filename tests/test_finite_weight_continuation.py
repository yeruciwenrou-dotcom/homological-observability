"""A changed preparation conditions the authoritative source distribution exactly once."""

import json
import math
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator

import homological_observability as ho
from homological_observability._artifacts import write_task_archive
from homological_observability.onboarding import run_onboard
from homological_observability.record_io import render_record_result
from homological_observability.replay import replay_run

FIXTURES = Path(__file__).parent / "fixtures"


class FiniteContinuationTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = json.loads(
            (FIXTURES / "finite_weights/paired.json").read_text()
        )

    def next(self, fp=9):
        b = self.b
        return ho.RecordStudy.from_request(self.a).next_record(
            "B",
            b["record"],
            initial=b["initial"],
            target=b["target"],
            query=dict(kind="nonzero", false_positive=fp, false_negative=19),
        )

    def test_new_preparation_adjacent_losses_and_exact_tie(self):
        for fp, action, tie in (
            (math.nextafter(9, -math.inf), True, False),
            (9, False, True),
            (math.nextafter(9, math.inf), False, False),
        ):
            study = self.next(fp)
            doc = study.run()
            self.assertEqual(doc["status"], "COMPLETE")
            Draft202012Validator(ho.load_task_schema("marked-posterior")).validate(doc)
            result = doc["result"]
            self.assertEqual(
                result["finite_conditioning"]["event_probability_range"], ["9/28"] * 2
            )
            mix = result["mixture"]
            decision = mix["decision"]
            self.assertIs(decision["action"], action)
            self.assertIs(decision["both_actions_optimal"], tie)
            for spec, key, v in (
                (study.request()["weights"], "definition", F(1, 3)),
                (mix["conditioned_weights"], "definition", F(1, 7)),
            ):
                q = ho.ModelWeightDistribution.from_document(spec[key]).exact_rational()
                self.assertEqual(q, {"left": v, "right": 1 - v, "closed": 0})
            reread = dict(study.request(), weights=mix["conditioned_weights"])
            self.assertIs(
                ho.infer_history(reread)["result"]["mixture"]["decision"]["action"],
                action,
            )

    def test_exactly_representable_source_has_the_same_decision_contract(self):
        self.a["weights"]["values"] = {"left": 0.25, "right": 0.25, "closed": 0.5}
        b = self.b
        for fp, action in (
            (math.nextafter(3, -math.inf), True),
            (3, False),
            (math.nextafter(3, math.inf), False),
        ):
            study = ho.RecordStudy.from_request(self.a).next_record(
                "B",
                b["record"],
                initial=b["initial"],
                target=b["target"],
                query=dict(kind="nonzero", false_positive=fp, false_negative=5),
            )
            doc = study.run()
            self.assertEqual(
                doc["result"]["finite_conditioning"]["event_probability_range"],
                ["3/8"] * 2,
            )
            self.assertIs(doc["result"]["mixture"]["decision"]["action"], action)
            self.assertEqual(
                doc["result"]["mixture"]["decision"]["both_actions_optimal"], fp == 3
            )

    def test_common_law_without_exclusions_keeps_the_finite_decision_contract(self):
        # A has equal evidence under both live candidates. B's observation
        # likelihoods are C and 3C, and its red masses are both 3C/4. Thus
        # P(red | B) = 3/8; FP=3, FN=5 is the exact decision boundary.
        self.a["candidates"] = [
            c for c in self.a["candidates"] if c["name"] != "closed"
        ]
        self.a["weights"]["values"] = {"left": 0.5, "right": 0.5}
        b = self.b
        for logs in (False, True):
            if logs:
                self.a["weights"]["log_values"] = {
                    "left": math.log(0.5),
                    "right": math.log(0.5),
                }
            for fp, action in (
                (math.nextafter(3, -math.inf), True),
                (3, False),
                (math.nextafter(3, math.inf), False),
            ):
                with self.subTest(logs=logs, false_positive=fp):
                    study = ho.RecordStudy.from_request(self.a).next_record(
                        "B",
                        b["record"],
                        initial=b["initial"],
                        target=b["target"],
                        query=dict(kind="nonzero", false_positive=fp, false_negative=5),
                    )
                    doc = study.run()
                    self.assertEqual(doc["status"], "COMPLETE")
                    self.assertEqual(
                        doc["result"]["finite_conditioning"]["event_probability_range"],
                        ["3/8"] * 2,
                    )
                    decision = doc["result"]["mixture"]["decision"]
                    self.assertIs(decision["action"], action)
                    self.assertEqual(decision["both_actions_optimal"], fp == 3)
                    current = dict(
                        study.request(),
                        weights=doc["result"]["mixture"]["conditioned_weights"],
                    )
                    reread = ho.infer_history(current)
                    self.assertIs(
                        reread["result"]["mixture"]["decision"]["action"], action
                    )

    def test_table_and_twice_replayed_archive(self):
        b = self.b
        request = dict(
            schema_version=1,
            source="finite record B",
            mechanism=self.a,
            goal="instrument_record",
            mapping={"time": "t", "symbol": "s"},
            rows=[{"t": 1, "s": "yes"}],
            units={"time": "s"},
            template_observations="discard",
            conditioned_weights="prior_for_new_record",
            acquisition_id="B",
            destination={
                "initial": b["initial"],
                "target": b["target"],
                "query": {"kind": "nonzero", "false_positive": 9, "false_negative": 19},
            },
        )
        doc = run_onboard(request)
        self.assertEqual(doc["status"], "COMPLETE")
        p = doc["result"]["posterior"]
        self.assertEqual(
            p["result"]["finite_conditioning"]["event_probability_range"], ["9/28"] * 2
        )
        self.assertIn("Both actions", render_record_result(p))
        with TemporaryDirectory() as d:
            src = Path(d) / "B"
            write_task_archive(src, p["request"], p, render_record_result(p))
            for i in (1, 2):
                dst = Path(d) / str(i)
                replay = replay_run(src, dst)
                self.assertEqual(replay["result"], p["result"])
                src = dst

    def test_source_tampering_is_detected(self):
        request = self.next().request()
        request["weights"]["inheritance"]["relation"]["proof"]["factors"]["left"] = (
            "999"
        )
        with self.assertRaisesRegex(ValueError, "proof changed"):
            ho.infer_history(request)

    def test_adoption_starts_a_new_point_and_retains_the_parent_definition(self):
        study = self.next()
        current = dict(
            study.request(),
            weights=study.run()["result"]["mixture"]["conditioned_weights"],
        )
        adopted = ho.adopt_current_weights(current, note="Use the displayed point")
        self.assertNotIn("definition", adopted["weights"])
        self.assertEqual(adopted["weights"]["qualification"]["parent_request"], current)
        self.assertIsNotNone(ho.infer_history(adopted)["result"]["mixture"])
        dropped = study.request()
        del dropped["weights"]["inheritance"]
        with self.assertRaisesRegex(ValueError, "source observation and proof"):
            ho.infer_history(dropped)

    def numeric(self):
        table = json.loads((FIXTURES / "current-weights.json").read_text())
        table["mechanism"] = ho.verify_current_weights(table["mechanism"])
        p = run_onboard(table)["result"]["posterior"]
        return dict(p["request"], weights=p["result"]["mixture"]["conditioned_weights"])

    def test_recomputed_source_budget_is_retained_across_rereads(self):
        current = self.numeric()
        delta = F(
            current["weights"]["qualification"]["numerical_qualification"][
                "conditional_truncation_bound"
            ]
        )
        current["query"].update(false_positive=1e100, false_negative=1)
        for _ in range(2):
            p = ho.infer_history(current)
            result = p["result"]
            ledger = result["error_ledger"]
            self.assertEqual(p["status"], "COMPLETE")
            self.assertEqual(F(ledger["source_weight_truncation_tv_upper"]), delta)
            self.assertEqual(
                F(ledger["combined_truncation_tv_upper"]),
                delta + F(ledger["conditional_component_tv_upper"]),
            )
            self.assertIn("risk_with_model_known_range", result["mixture"])
            current["weights"] = result["mixture"]["conditioned_weights"]
        limited = ho.infer_history(dict(current, limits={"tolerance": 1e-80}))
        self.assertEqual(limited["status"], "LIMIT_REACHED")
        self.assertEqual(
            F(limited["result"]["error_ledger"]["source_weight_truncation_tv_upper"]),
            delta,
        )
        current["weights"]["qualification"]["numerical_qualification"][
            "conditional_truncation_bound"
        ] = 0
        self.assertEqual(ho.infer_history(current)["status"], "INPUTS_REQUIRED")

    def rare_next(self, complement=False, cost=1):
        self.a["weights"]["values"] = {
            "left": math.ulp(0.0),
            "right": 0.75,
            "closed": 0.25,
        }
        for candidate in self.a["candidates"]:
            left = candidate["name"] == "left"
            candidate["rates"].update(
                {
                    "B-red-yes": 0.25 if left else 0,
                    "B-blue-yes": 0.75 if left else 1,
                    "B-blue-no": 3,
                }
            )
        channel = "B-blue-yes" if complement else "B-red-yes"
        return ho.RecordStudy.from_request(self.a).next_record(
            "B",
            self.b["record"],
            initial=self.b["initial"],
            target={
                "name": "rare branch or its complement",
                "increments": {channel: 1},
            },
            query={"kind": "nonzero", "false_positive": cost, "false_negative": cost},
        )

    def test_exact_rare_probabilities_keep_logs_and_can_be_read_again(self):
        tiny = F(math.ulp(0.0))
        # A excludes the closed model; B observes equal branch likelihoods.
        # The rare marked branch has conditional probability 1/4 in left.
        rare = tiny / (tiny + F(0.75)) / 4
        for complement in (False, True):
            for cost in (1, 1e100, 1e-200):
                with self.subTest(complement=complement, cost=cost):
                    study = self.rare_next(complement, cost)
                    doc = study.run()
                    self.assertEqual(doc["status"], "COMPLETE")
                    mix = doc["result"]["mixture"]
                    decision = mix["decision"]
                    event = 1 - rare if complement else rare
                    self.assertEqual(
                        doc["result"]["finite_conditioning"]["event_probability_range"],
                        [str(event)] * 2,
                    )
                    self.assertIs(decision["action"], complement)
                    name = "zero_probability" if complement else "event_probability"
                    expected_log = math.log(rare.numerator) - math.log(rare.denominator)
                    self.assertEqual(decision[name], 0)
                    self.assertAlmostEqual(
                        decision["log_" + name], expected_log, places=11
                    )
                    pmf = {row["value"]: row for row in mix["pmf"]}
                    rare_row = pmf[0 if complement else 1]
                    self.assertEqual(rare_row["probability"], 0)
                    self.assertAlmostEqual(
                        rare_row["log_probability"], expected_log, places=11
                    )
                    risk = F(cost) * rare
                    for values, key in (
                        (decision, "risk"),
                        (mix, "risk_with_model_known"),
                    ):
                        self.assertEqual(values[key], float(risk))
                        if float(risk) < float.fromhex("0x1p-1022"):
                            self.assertAlmostEqual(
                                values["log_" + key],
                                math.log(risk.numerator) - math.log(risk.denominator),
                                places=11,
                            )
                        else:
                            self.assertNotIn("log_" + key, values)
                    weights = mix["conditioned_weights"]
                    self.assertNotIn("prior_log_values", weights)
                    self.assertEqual(
                        weights["prior_definition"],
                        study.request()["weights"]["definition"],
                    )
                    self.assertEqual(
                        weights["inheritance"],
                        study.request()["weights"]["inheritance"],
                    )
                    current = dict(study.request(), weights=weights)
                    reread = ho.infer_history(current)
                    self.assertEqual(reread["status"], "COMPLETE")
                    self.assertEqual(reread["result"]["mixture"]["decision"], decision)
                    self.assertEqual(ho.RecordStudy.from_request(current).run(), reread)
                    if cost == 1:
                        self.assertIn(
                            f"exp({expected_log:.8g})", render_record_result(doc)
                        )
                        with TemporaryDirectory() as directory:
                            src = Path(directory) / "current"
                            write_task_archive(
                                src, current, reread, render_record_result(reread)
                            )
                            for index in (1, 2):
                                dest = Path(directory) / str(index)
                                replay = replay_run(src, dest)
                                self.assertEqual(replay["result"], reread["result"])
                                src = dest

    def test_exact_strict_zero_and_one_do_not_acquire_rare_mass_logs(self):
        for increments, expected in (({}, 0), ({"B-red-yes": 1, "B-blue-yes": 1}, 1)):
            with self.subTest(expected=expected):
                study = ho.RecordStudy.from_request(self.a).next_record(
                    "B",
                    self.b["record"],
                    initial=self.b["initial"],
                    target={
                        "name": "constant observed count",
                        "increments": increments,
                    },
                    query={"kind": "nonzero"},
                )
                doc = study.run()
                self.assertEqual(doc["status"], "COMPLETE")
                mix = doc["result"]["mixture"]
                decision = mix["decision"]
                self.assertEqual(decision["event_probability"], expected)
                self.assertEqual(decision["risk"], 0)
                self.assertEqual(mix["risk_with_model_known"], 0)
                self.assertFalse(any(k.startswith("log_") for k in decision))
                self.assertNotIn("risk_status", decision)
                self.assertNotIn("log_risk_with_model_known", mix)
                self.assertEqual(mix["pmf"], [{"value": expected, "probability": 1}])

    def test_numeric_rare_destination_keeps_one_prior_interpretation(self):
        first = self.rare_next()
        for candidate in self.a["candidates"]:
            if candidate["name"] == "right":
                candidate["rates"]["B-blue-no"] = 1
        study = ho.RecordStudy.from_request(self.a).next_record(
            "B",
            self.b["record"],
            initial=self.b["initial"],
            target=first.request()["target"],
            query={"kind": "nonzero"},
        )
        doc = study.run()
        self.assertEqual(doc["status"], "COMPLETE")
        self.assertEqual(
            doc["result"]["finite_conditioning"]["point_estimate_method"],
            "rational_interval_midpoint",
        )
        # Independent one-jump formula. Ignoring the tiny normalization change
        # is far below this comparison's precision; no float tiny probability
        # is formed before taking its logarithm.
        expected_log = (
            math.log(math.ulp(0.0))
            - math.log(0.75)
            + math.log(-math.expm1(-4))
            - math.log(16)
            - math.log(-math.expm1(-2) / 2)
        )
        mix = doc["result"]["mixture"]
        self.assertAlmostEqual(
            mix["decision"]["log_event_probability"], expected_log, places=11
        )
        self.assertAlmostEqual(
            mix["log_risk_with_model_known"], expected_log, places=11
        )
        self.assertAlmostEqual(
            next(row for row in mix["pmf"] if row["value"] == 1)["log_probability"],
            expected_log,
            places=11,
        )
        weights = doc["result"]["mixture"]["conditioned_weights"]
        self.assertEqual(weights["qualification"]["kind"], "derived_numeric")
        self.assertIn("prior_definition", weights)
        self.assertNotIn("prior_log_values", weights)
        self.assertEqual(
            weights["inheritance"], study.request()["weights"]["inheritance"]
        )
        current = dict(study.request(), weights=weights)
        reread = ho.infer_history(current)
        self.assertEqual(reread["status"], "COMPLETE")
        ledger = reread["result"]["error_ledger"]
        self.assertEqual(
            F(ledger["source_weight_truncation_tv_upper"]),
            F(
                weights["qualification"]["numerical_qualification"][
                    "conditional_truncation_bound"
                ]
            ),
        )
        validator = Draft202012Validator(ho.load_task_schema("marked-posterior"))
        validator.validate(doc)
        validator.validate(reread)
        points = reread["result"]["mixture"]
        self.assertIs(points["decision"]["action"], False)
        self.assertAlmostEqual(
            weights["log_values"]["left"], expected_log + math.log(4), places=11
        )
        for value in (
            points["decision"]["log_event_probability"],
            points["decision"]["log_risk"],
            points["decision"]["log_loss_if_negative"],
            points["log_risk_with_model_known"],
            next(r["log_probability"] for r in points["pmf"] if r["value"] == 1),
        ):
            self.assertAlmostEqual(value, expected_log, places=11)
        # The higher precision point does not cancel the source uncertainty.
        high_cost = dict(
            current,
            query={
                "kind": "nonzero",
                "false_positive": 8e-17,
                "false_negative": 1e308,
            },
        )
        costly = ho.infer_history(high_cost)
        self.assertEqual(costly["status"], "LIMIT_REACHED")
        self.assertIsNone(costly["result"]["mixture"]["decision"]["action"])
        self.assertAlmostEqual(
            costly["result"]["mixture"]["decision"]["loss_if_negative"]
            / 9.34883599931086e-17,
            1,
            places=11,
        )
        changed = deepcopy(current)
        changed["weights"]["qualification"]["numerical_qualification"].pop(
            "posterior_point_method"
        )
        self.assertEqual(ho.infer_history(changed)["status"], "INPUTS_REQUIRED")
        with TemporaryDirectory() as directory:
            src = Path(directory) / "numeric"
            write_task_archive(src, current, reread, render_record_result(reread))
            for index in (1, 2):
                dest = Path(directory) / str(index)
                replay = replay_run(src, dest)
                self.assertEqual(replay["result"], reread["result"])
                src = dest
