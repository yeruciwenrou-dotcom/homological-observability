"""Cross-entry checks using the independent 2463fca review inputs and oracles."""

import json
import math
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

from homological_observability import (
    ChannelExperiment,
    RecordStudy,
    compare_observations,
    infer_history,
    load_task_schema,
    prepare_task,
    recover_critical,
)
from homological_observability.critical_recovery import render_recovery
from homological_observability.record_io import recording_example, render_record_result
from homological_observability.replay import _compare_science


def fixture(name):
    return json.loads(
        (
            Path(__file__).parent / "fixtures" / "architecture" / (name + ".json")
        ).read_text()
    )


class ScientificTaskTests(unittest.TestCase):
    def test_long_records_preserve_class_support(self):
        states = ["a", "b", "af", "bf"]
        rows = {"A": 0.99, "B": 0.01}
        q = dict(
            schema_version=2,
            model={
                "states": states,
                "channels": [{"id": s, "from": s, "to": s + "f"} for s in states[:2]],
            },
            source="two fixed classes",
            time_unit="s",
            initial={"a": 0.7, "b": 0.3},
            target={
                "name": "converted in A",
                "increments": {},
                "endpoint_potential": {"af": 1},
            },
            candidates=[{"name": "known", "rates": {"a": 80, "b": 80}}],
            emissions={
                s: rows if s.startswith("a") else {"A": 0.01, "B": 0.99} for s in states
            },
            query={"kind": "nonzero"},
        )
        for n in (60, 180):
            for frames in ("AB" * n, "A" * n + "B" * n, "B" * n + "A" * n):
                q["record"] = {
                    "times": list(range(1, len(frames) + 1)),
                    "symbols": list(frames),
                }
                d = infer_history(q)
                self.assertEqual(d["status"], "COMPLETE")
                self.assertAlmostEqual(
                    d["result"]["models"][0]["decision"]["event_probability"],
                    0.7,
                    places=12,
                )

    def test_mass_survives_until_loss_is_evaluated(self):
        q = fixture("four_jump")
        for factor in (None, 1.0, 1e-200):
            if factor is not None:
                q["record"] = {
                    "times": [1],
                    "likelihoods": [
                        {
                            s: (1 if s == "4" else 1e-50) * factor
                            for s in q["model"]["states"]
                        }
                    ],
                }
                q.pop("emissions", None)
            row = infer_history(q)["result"]["mixture"]["decision"]
            self.assertIs(row["action"], True)
            self.assertAlmostEqual(row["event_probability"] / 1e-284, 1 / 0.24)
            self.assertAlmostEqual(row["loss_if_negative"], 1 / 0.024)

    def test_critical_environment_and_direct_risk(self):
        base = fixture("critical_risk")
        for mode in ("condition", "compare_given_counts"):
            q = deepcopy(base)
            q["operation"] = mode
            if mode == "condition":
                q.update(readout="none", residue=[])
            d = recover_critical(q)
            if mode == "condition":
                self.assertAlmostEqual(d["result"]["map_risk"] / 1e-18, 1)
            else:
                self.assertAlmostEqual(
                    d["result"]["schemes"]["none"]["map_risk_analytic_range"][1]
                    / 1e-18,
                    1,
                )
                self.assertIn("1e-18", render_recovery(d))
            q["opportunities"][0]["rate"] = 0
            with self.assertRaisesRegex(ValueError, "zero probability"):
                recover_critical(q)
            q["counts"]["attempt"] = 0
            self.assertEqual(recover_critical(q)["status"], "COMPLETE")
            q["opportunities"][0]["rate"] = "1e-30"
            q["counts"]["attempt"] = 2
            self.assertEqual(recover_critical(q)["status"], "COMPLETE")

    def test_prepared_request_owns_its_physical_definition(self):
        q = fixture("four_jump")
        task = prepare_task("posterior", q)
        q["target"]["increments"].clear()
        self.assertEqual(task.request()["target"]["increments"], {"j4": 1})
        self.assertTrue(task.run()["result"]["mixture"]["decision"]["action"])
        q["candidates"][0]["rates"] = {1: 1}
        with self.assertRaises(ValueError):
            prepare_task("posterior", q)

    def test_partial_enclosure_retains_proven_integer(self):
        q = {
            "schema_version": 3,
            "source": "Poisson clock",
            "time_unit": "s",
            "target": "clicks",
            "model": {"channels": [[0, 0, 0.5, 1]], "endpoint_potential": [0]},
            "initial": "uniform",
            "record": {"times": [1.0], "state_masks": [[1]]},
            "numerics": {
                "grid_size": 3,
                "tolerance": 1e-4,
                "confidence": 0.5,
                "mode": "enclosure",
            },
        }
        doc = infer_history(q)
        r = doc["result"]
        self.assertEqual(doc["status"], "UNRESOLVED")
        self.assertTrue(r["unique_map_certified"])
        self.assertEqual(r["map_candidate"], 0)
        self.assertGreater(r["map_probability_lower"], 0.5)
        self.assertTrue(
            Draft202012Validator(load_task_schema("enclosed-posterior")).is_valid(doc)
        )

    def test_reuse_one_calibration_for_the_full_study(self):
        q = fixture("three_state")
        future = fixture("three_state_future")
        experiment = ChannelExperiment.from_request(q)
        study = experiment.record(
            "three-frames",
            q["record"],
            target=q["target"],
            query=q["query"],
            weights=q["weights"],
        )
        q["initial"].clear()
        self.assertEqual(experiment.definition()["initial"], {"E": 1})
        self.assertEqual(experiment.structure(q["target"])["status"], "COMPLETE")
        initial = study.run()["result"]["mixture"]
        self.assertAlmostEqual(initial["weights"]["fast drain"], 0.5744939672)
        other = study.revise(query={"kind": "integer"}).run()
        self.assertEqual(other["result"]["mixture"]["weights"], initial["weights"])
        counted = deepcopy(q["record"])
        counted["exact_readout"] = {
            "quantity": future["protocols"][-1]["exact_readout"],
            "value": 1,
        }
        posterior = study.revise(record=counted).run()
        self.assertAlmostEqual(
            posterior["result"]["mixture"]["decision"]["event_probability"], 0.89600787
        )
        limited = study.revise(limits={"max_steps": 1}).run()
        self.assertIn("limits.max_steps", render_record_result(limited))
        from homological_observability import adopt_current_weights

        with self.assertRaisesRegex(
            ValueError,
            "finite_kernel_requires_one_frame_without_counter.*adopt_current_weights",
        ):
            study.next_experiment("unqualified", [{"name": "endpoint", "times": [1]}])
        current = dict(study.request(), weights=initial["conditioned_weights"])
        study = RecordStudy.from_request(
            adopt_current_weights(current, note="Use this numerical point for planning")
        )
        d = study.next_experiment(
            "new-trial", future["protocols"], limits=future["limits"]
        )
        risks = [x["mixture_risk"] for x in d["result"]["protocols"]]
        for x, expected in zip(
            risks, [0.5064570595, 0.5064570595, 0.0793605635], strict=True
        ):
            self.assertAlmostEqual(x, expected)
        self.assertEqual(
            d["result"]["protocols"][1]["improvement_status"], "unresolved"
        )
        self.assertIn(
            "three-frames", d["request"]["acquisition"]["independent_given_model_of"]
        )

    def test_registered_propagators_use_identical_decisions(self):
        q = fixture("four_jump")
        q["candidates"][0]["rates"] = dict.fromkeys(q["candidates"][0]["rates"], 1)
        q["record"] = {
            "times": [1.0],
            "likelihoods": [dict.fromkeys(q["model"]["states"], 1.0)],
        }
        q["target"] = {
            "name": "chain completion",
            "increments": {},
            "endpoint_potential": {"4": 1},
        }
        q["query"] = {"kind": "nonzero"}
        rows = []
        for method in ("dense_exponential", "log_uniformization"):
            d = infer_history(dict(q, propagation=method))
            self.assertEqual(d["status"], "COMPLETE")
            rows.append(d["result"]["mixture"]["decision"])
        for row in rows:
            self.assertAlmostEqual(
                row["event_probability"], 1 - math.exp(-1) * (1 + 1 + 1 / 2 + 1 / 6)
            )
        self.assertEqual(rows[0]["action"], rows[1]["action"])

    def test_schema_and_replay_follow_evidence(self):
        q = recording_example("compare-protocols", "two-contact")
        doc = compare_observations(q)
        validator = Draft202012Validator(load_task_schema("marked-protocol-comparison"))
        self.assertTrue(validator.is_valid(doc))
        for value in (-0.1, "0"):
            changed = deepcopy(doc)
            changed["result"]["protocols"][0]["mixture_risk"] = value
            self.assertFalse(validator.is_valid(changed))
        a = {
            "schema_name": "marked",
            "status": "COMPLETE",
            "result": {
                "floating_point": "unenclosed",
                "mixture_risk_truncation_range": [0.25196867317803434] * 2,
            },
        }
        b = deepcopy(a)
        b["result"]["mixture_risk_truncation_range"] = [0.2519686731780342] * 2
        self.assertTrue(_compare_science(a, b)["same_scientific_result"])
        for d in (a, b):
            d["result"].pop("floating_point")
        self.assertFalse(_compare_science(a, b)["same_scientific_result"])
