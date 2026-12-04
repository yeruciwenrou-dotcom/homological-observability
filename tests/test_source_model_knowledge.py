"""Separate the model likelihood of a source record from its original action."""

import json
import math
import unittest
from pathlib import Path

from homological_observability import (
    RecordStudy,
    declare_current_weights,
    infer_history,
)
from homological_observability._marked_experiment import evidence_identity
from homological_observability._source_knowledge import _same_observation_law
from homological_observability.onboarding import run_onboard


def table():
    fixture = Path(__file__).parent / "fixtures/full_law/mixture.json"
    source = json.loads(fixture.read_text())
    source["candidates"] = [
        {"name": "left", "rates": {"A": 1.5, "B": 0.5}},
        {"name": "right", "rates": {"A": 0.5, "B": 1.5}},
    ]
    source["weights"]["values"] = {"left": 0.5, "right": 0.5}
    return {
        "schema_version": 1,
        "goal": "physical_count",
        "source": "independent B",
        "units": {"time": "s"},
        "mapping": {"time": "t"},
        "rows": [{"t": 0.5}],
        "observations": {"likelihoods": [{"ready": 1, "done": 1}]},
        "template_observations": "discard",
        "acquisition_id": "B",
        "conditioned_weights": "prior_for_new_record",
        "mechanism": source,
    }


class SourceKnowledgeTests(unittest.TestCase):
    def test_strictly_impossible_models_leave_known_relative_weights(self):
        from copy import deepcopy

        prototype = table()
        source = prototype["mechanism"]
        for c in source["candidates"]:
            c["rates"] = {"A": 1, "B": 1}
        source["candidates"].append({"name": "closed", "rates": {"A": 0, "B": 0}})
        for left, right, post_left, post_right in (
            (0.25, 0.25, 0.5, 0.5),
            (0.125, 0.375, 0.25, 0.75),
        ):
            prior = {"left": left, "right": right, "closed": 0.5}
            expected = {"left": post_left, "right": post_right, "closed": 0.0}
            q = deepcopy(prototype)
            m = q["mechanism"]
            m["weights"]["values"] = prior
            m["weights"]["log_values"] = {n: math.log(v) for n, v in prior.items()}
            with self.subTest(prior=prior):
                old = infer_history(m)
                self.assertEqual(old["status"], "LIMIT_REACHED")
                self.assertEqual(
                    old["result"]["models"][-1]["outcome"], "impossible_record"
                )
                imported = run_onboard(q)
                self.assertEqual(imported["status"], "COMPLETE")
                inherited = imported["result"]["posterior_request"]["weights"]
                from homological_observability._weight_definition import Distribution

                definition = Distribution.from_document(inherited["definition"])
                projection = definition.project_binary64()
                self.assertEqual(projection["values"], inherited["values"])
                self.assertEqual(projection["strict_zeros"], ["closed"])
                self.assertEqual(
                    definition.origin["parent"]["origin"]["interpretation"],
                    "binary64-normalized-log-v1",
                )
                for name in ("left", "right"):
                    self.assertAlmostEqual(inherited["values"][name], expected[name])
                design = RecordStudy.from_request(m).next_experiment(
                    "B", [{"name": "frame", "times": [0.5]}]
                )
                self.assertEqual(design["request"]["weights"], inherited)

                for change in ("positive-likelihood", "different-live-law", "budget"):
                    changed = deepcopy(q)
                    altered = changed["mechanism"]
                    if change == "positive-likelihood":
                        altered["candidates"][-1]["rates"] = {"A": 1e-12, "B": 1e-12}
                    elif change == "different-live-law":
                        altered["candidates"][0]["rates"] = {"A": 2, "B": 2}
                    else:
                        altered["limits"] = {"max_steps": 1}
                    with self.subTest(change=change):
                        stopped = run_onboard(changed)
                        self.assertEqual(stopped["status"], "LIMIT_REACHED")
                        self.assertNotIn("posterior_request", stopped["result"])

    def test_prepared_support_ignores_only_unreachable_rate_differences(self):
        from copy import deepcopy

        request = table()
        source = request["mechanism"]
        source["model"]["states"].append("unused")
        source["model"]["channels"].extend(
            [
                {"id": "back", "from": "unused", "to": "ready"},
                {"id": "enter", "from": "ready", "to": "unused"},
            ]
        )
        source["emissions"]["unused"] = {"u": 1}
        request["observations"]["likelihoods"][0]["unused"] = 1
        for candidate, rate in zip(source["candidates"], (1, 2)):
            candidate["rates"].update(back=rate, enter=0)
        for future in (False, True):
            q = deepcopy(request)
            mechanism = q["mechanism"]
            if future:
                for c in mechanism["candidates"]:
                    c["segments"] = [
                        {"start": 1, "rates": dict(c["rates"], enter=0.25)}
                    ]
            with self.subTest(future_switch=future):
                self.assertTrue(
                    _same_observation_law(mechanism, mechanism["candidates"])
                )
                old = infer_history(mechanism)
                self.assertEqual(old["status"], "LIMIT_REACHED")
                self.assertIsNone(old["result"]["mixture"]["decision"]["action"])
                new = run_onboard(q)
                self.assertEqual(new["status"], "COMPLETE")
                self.assertEqual(
                    new["result"]["posterior_request"]["weights"]["values"],
                    {"left": 0.5, "right": 0.5},
                )
                self.assertAlmostEqual(
                    new["result"]["posterior"]["result"]["mixture"]["decision"][
                        "event_probability"
                    ],
                    -math.expm1(-1) / 2,
                )
                design = RecordStudy.from_request(mechanism).next_experiment(
                    "B", [{"name": "endpoint", "times": [0.5]}]
                )
                self.assertEqual(design["status"], "COMPLETE")

        for change in (
            "prepared",
            "tiny-prepared",
            "enter",
            "tiny-enter",
            "switch",
            "earlier-window",
        ):
            q = deepcopy(source)
            if change in ("prepared", "tiny-prepared"):
                q["initial"]["unused"] = (
                    0.125 if change == "prepared" else math.ulp(0.0)
                )
            elif change in ("enter", "tiny-enter"):
                for c in q["candidates"]:
                    c["rates"]["enter"] = 0.125 if change == "enter" else math.ulp(0.0)
            else:
                for c in q["candidates"]:
                    c["segments"] = [
                        {"start": "1/4", "rates": dict(c["rates"], enter=0.125)}
                    ]
                    if change == "earlier-window":
                        c["segments"].append(
                            {"start": "1/2", "rates": dict(c["rates"])}
                        )
            with self.subTest(real_support=change):
                self.assertFalse(_same_observation_law(q, q["candidates"]))

    def test_mirrored_source_and_verified_unequal_likelihoods(self):
        for supplied in (False, True):
            request = table()
            source = request["mechanism"]
            if supplied:
                # Differential channel hazards have different probabilities of
                # the source observation, but an independently supplied current
                # posterior is sufficient even when the old decision ties.
                for candidate, rate in zip(source["candidates"], (1, 2)):
                    candidate["rates"] = {"A": rate, "B": rate}
                z1, z2 = -math.expm1(-2), -math.expm1(-4)
                source["weights"] = dict(
                    basis="conditioned_on_current_record",
                    source="absorption formula",
                    values={"left": z1 / (z1 + z2), "right": z2 / (z1 + z2)},
                    evidence_sha256=evidence_identity(source, source["record"]),
                )
            expected_weights = source["weights"]["values"]
            rates = [
                (c["rates"]["A"], sum(c["rates"].values()))
                for c in source["candidates"]
            ]
            p = sum(
                w * red / total * -math.expm1(-0.5 * total)
                for w, (red, total) in zip(expected_weights.values(), rates)
            )
            for reverse in (False, True):
                if reverse:
                    source["candidates"].reverse()
                with self.subTest(supplied=supplied, reverse=reverse):
                    if supplied:
                        if "qualification" not in source["weights"]:
                            source = request["mechanism"] = declare_current_weights(
                                source, note="Declared absorption weights"
                            )

                    old = infer_history(source)
                    self.assertEqual(old["status"], "LIMIT_REACHED")
                    self.assertIsNone(old["result"]["mixture"]["decision"]["action"])
                    imported = run_onboard(request)
                    self.assertEqual(imported["status"], "COMPLETE")
                    self.assertEqual(
                        imported["result"]["posterior_request"]["weights"]["values"],
                        expected_weights,
                    )
                    decision = imported["result"]["posterior"]["result"]["mixture"][
                        "decision"
                    ]
                    self.assertAlmostEqual(decision["event_probability"], p)
                    self.assertIs(decision["action"], False)
                    follow = RecordStudy.from_request(source).next_experiment(
                        "B", [{"name": "endpoint", "times": [0.5]}]
                    )
                    self.assertEqual(
                        follow["request"]["weights"]["values"], expected_weights
                    )

    def test_marked_instrument_distinguishes_otherwise_equal_state_generators(self):
        request = table()
        source = request["mechanism"]
        channels = ["r1", "b1", "r0", "b0"]
        source["model"]["channels"] = [
            {"id": eid, "from": "ready", "to": "done"} for eid in channels
        ]
        source["target"]["increments"] = {"r0": 1, "r1": 1}
        quantity = {"name": "observed total", "increments": {"r1": 1, "b1": 1}}
        for key in ("exact_readout", "counter"):
            source["record"].pop("counter", None)
            source["record"].pop("exact_readout", None)
            source["record"][key] = (
                {"value": 1, "quantity": quantity}
                if key == "exact_readout"
                else {
                    "value": 1,
                    "dark_mean": 0,
                    "efficiencies": {
                        e: (0.5 if e.endswith("1") else 0) for e in channels
                    },
                }
            )
            for equal, vectors in (
                (True, [(0.75, 0.25, 0.75, 1.25), (0.25, 0.75, 1.25, 0.75)]),
                (False, [(1, 1, 0.5, 0.5), (0.5, 0.5, 1, 1)]),
            ):
                with self.subTest(instrument=key, equal_likelihood=equal):
                    for candidate, rates in zip(source["candidates"], vectors):
                        candidate["rates"] = dict(zip(channels, rates))
                    self.assertEqual(
                        _same_observation_law(source, source["candidates"]), equal
                    )
                    old = infer_history(source)
                    self.assertIsNone(old["result"]["mixture"]["decision"]["action"])
                    imported = run_onboard(request)
                    if equal:
                        self.assertEqual(imported["status"], "COMPLETE")
                        p = imported["result"]["posterior"]["result"]["mixture"][
                            "decision"
                        ]["event_probability"]
                        self.assertAlmostEqual(p, -math.expm1(-1.5) / 2)
                    else:
                        self.assertEqual(imported["status"], "LIMIT_REACHED")
                        self.assertEqual(
                            imported["result"]["source_evidence"]["reason"],
                            "finite_kernel_requires_one_frame_without_counter",
                        )
                        self.assertNotIn("posterior_request", imported["result"])

    def test_observation_law_respects_segments_physical_clocks_and_blind_frames(self):
        source = table()["mechanism"]
        left, right = source["candidates"]
        self.assertTrue(_same_observation_law(source, [left, right]))
        left["segments"] = [{"start": "0.5", "rates": {"A": 1, "B": 1}}]
        self.assertTrue(_same_observation_law(source, [left, right]))
        left["segments"][0]["rates"]["A"] = math.nextafter(1.0, 2.0)
        self.assertFalse(_same_observation_law(source, [left, right]))
        left["segments"][0]["start"] = "1.0"
        self.assertTrue(_same_observation_law(source, [left, right]))
        right["rates"]["B"] = 17
        source["record"] = {
            "times": [1],
            "likelihoods": [{"ready": 0.75, "done": 0.75}],
        }
        self.assertTrue(_same_observation_law(source, [left, right]))
        source["record"]["likelihoods"][0]["done"] = math.nextafter(0.75, 0)
        self.assertFalse(_same_observation_law(source, [left, right]))
