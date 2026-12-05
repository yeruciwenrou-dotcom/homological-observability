"""Regressions in conditioning, integer labels, decision loss and replay."""

import json
import math
import tempfile
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import jsonschema

import homological_observability as ho
from homological_observability.critical_recovery import critical_example
from homological_observability.onboarding import run_onboard
from homological_observability.record_io import recording_example, write_record_bundle
from homological_observability.replay import replay_run


def clock(rate):
    return {
        "schema_version": 2,
        "source": "calibrated self-event clock",
        "time_unit": "s",
        "model": {
            "states": ["A"],
            "channels": [{"id": "tick", "from": "A", "to": "A"}],
        },
        "initial": {"A": 1},
        "target": {"name": "ticks", "increments": {"tick": 1}},
        "candidates": [{"name": "known", "rates": {"tick": rate}}],
        "emissions": {"A": {"on": 1}},
        "query": {"kind": "nonzero"},
        "weights": {"basis": "prior", "source": "known clock", "values": {"known": 1}},
    }


class ReviewRegressions(unittest.TestCase):
    def test_bound_record_clock_and_counter(self):
        base = clock(1)
        for end, unit in [(1, "ms"), (0.001, "s"), (1000, "us")]:
            r = ho.onboard_data(
                [{"t": 0, "y": "on"}, {"t": end, "y": "on"}],
                mapping={"time": "t", "symbol": "y"},
                units={"time": unit},
                source="new table",
                goal="physical_count",
                mechanism=base,
            )
            risk = r["result"]["posterior"]["result"]["mixture"]["decision"]
            self.assertAlmostEqual(risk["event_probability"], -math.expm1(-0.001))
        rec = {
            "times": [0, 0.001],
            "symbols": ["on", "on"],
            "exact_readout": {"quantity": base["target"], "value": 0},
        }
        req = dict(r["request"], mechanism=dict(base, record=rec))
        self.assertEqual(run_onboard(req)["status"], "INPUTS_REQUIRED")
        for value in [0, 1]:
            evidence = {"exact_readout": {"quantity": base["target"], "value": value}}
            result = run_onboard(dict(req, observations=evidence))["result"]
            self.assertEqual(
                result["posterior"]["result"]["mixture"]["decision"][
                    "event_probability"
                ],
                value,
            )
        large = 2**60
        req.update(
            rows=[{"t": large, "y": "on"}, {"t": large + 1, "y": "on"}],
            preparation_origin=large,
            template_observations="discard",
        )
        self.assertEqual(
            list(
                map(
                    Fraction,
                    run_onboard(req)["result"]["posterior_request"]["record"]["times"],
                )
            ),
            [0, Fraction(1, 10**6)],
        )

    def test_positive_loss_for_current_and_future(self):
        r = clock(1e-18)
        record = {"times": [1], "symbols": ["on"]}
        protocols = [{"name": "one", "times": [1]}]
        for query, expected in [
            ({"kind": "integer"}, 1e-18),
            ({"kind": "nonzero", "false_negative": 1e20}, 1),
        ]:
            current = ho.infer_target_posterior(dict(r, query=query, record=record))[
                "result"
            ]["mixture"]["decision"]
            future = ho.compare_recording_protocols(
                dict(r, query=query, protocols=protocols)
            )["result"]["protocols"][0]
            for v in [
                current["risk"],
                future["mixture_risk"],
                future["risk_with_model_known"],
            ]:
                self.assertTrue(math.isclose(v, expected, rel_tol=1e-12))
            if query["kind"] == "nonzero":
                self.assertIs(current["action"], True)
                self.assertAlmostEqual(current["loss_if_negative"], 100)
        # Rare zero mass, measured through likelihoods under a mixture of instruments.
        import numpy as np

        from homological_observability.marked_records import _decision, _risk

        for fn in [1, 3]:
            q = {"kind": "nonzero", "false_positive": 1e20, "false_negative": fn}
            d = _decision({0: 1e-18, 1: 1.0}, q)
            self.assertIs(d["action"], False)
            self.assertEqual(d["risk"], fn)
            self.assertEqual(_risk({0: np.array([1e-18]), 1: np.array([1.0])}, q), fn)

    def test_integer_and_threshold_qualifications(self):
        req = {
            "schema_version": 3,
            "source": "directed Poisson clock",
            "target": "clicks",
            "time_unit": "s",
            "model": {"endpoint_potential": [0], "channels": [[0, 0, 16.3, 1]]},
            "initial": "uniform",
            "record": {"times": [1], "state_masks": [[1]]},
        }
        doc = ho.infer_target_posterior(req)
        self.assertEqual(doc["result"]["map_candidate"], 16)
        self.assertLessEqual(doc["result"]["conditional_alias_tv_upper"], 1e-4)
        for mode in ["estimate", "enclosure"]:
            r = ho.infer_target_posterior(
                dict(req, numerics={"grid_size": 25, "mode": mode})
            )
            self.assertEqual(r["status"], "UNRESOLVED")
            self.assertIn("residue_pmf", r["result"])
            self.assertNotIn("map_candidate", r["result"])
        req["model"]["channels"][0][2] = 0.1
        req["numerics"] = {"mode": "enclosure", "confidence": math.exp(-0.1)}
        self.assertIsNone(
            ho.infer_target_posterior(req)["result"]["confidence_threshold_met"]
        )

    def test_critical_event_depends_on_cutoff(self):
        integer = {"free_rank": 1, "finite_moduli": []}
        r = {
            "schema_version": 1,
            "source": "rare charge",
            "group": {"free_rank": 2, "finite_moduli": []},
            "levy": [
                {"intensity": "1/2", "mark": [1, 0]},
                {"intensity": "1/1307993702400", "mark": [0, 1]},
            ],
            "opportunities": [],
            "counts": {},
            "target": {"codomain": integer, "matrix": [[1, 0]]},
            "target_shift": [0],
            "readouts": {"charge": {"codomain": integer, "matrix": [[1, 12]]}},
            "readout": "charge",
            "residue": [12],
            "operation": "condition",
            "event": {"nonzero_coordinate": 0, "false_negative": 2},
        }
        doc = ho.run_critical_request(r)
        d = doc["result"]["bounded_decision"]
        self.assertIsNone(d["action"])
        self.assertLess(d["event_probability_analytic_range"][0], 1 / 3)
        self.assertGreater(d["event_probability_analytic_range"][1], 1 / 3)
        tight = ho.run_critical_request(dict(r, limits={"tail": 1e-20}))["result"]
        self.assertIs(tight["bounded_decision"]["action"], True)
        self.assertAlmostEqual(tight["bounded_decision"]["risk"], 0.6)
        self.assertEqual(tight["map_actions"], [[0]])
        r["levy"][0]["intensity"] = "1e-400"
        self.assertEqual(ho.run_critical_request(r)["status"], "UNRESOLVED")
        r["levy"] = []
        self.assertEqual(ho.run_critical_request(r)["status"], "IMPOSSIBLE_RECORD")

    def test_long_protocols_and_paired_uncertainty(self):
        base = clock(0.2)
        base["emissions"] = {"A": {"off": 0.3, "on": 0.7}}
        times = [i / 20 for i in range(1, 21)]
        req = dict(
            base,
            protocols=[{"name": name, "times": times} for name in ["first", "same"]],
        )
        self.assertEqual(ho.compare_recording_protocols(req)["status"], "LIMIT_REACHED")
        req["sampling"] = {"seed": 6, "pairs": 16}
        r = ho.compare_recording_protocols(req)["result"]
        self.assertEqual(r, ho.compare_recording_protocols(req)["result"])
        self.assertEqual(r["sampling"]["completed_pairs"], 16)
        self.assertEqual(r["protocols"][1]["paired_improvement_interval"], [0, 0])
        lo, hi = r["protocols"][0]["mixture_risk_interval"]
        self.assertLessEqual(lo, -math.expm1(-0.2))
        self.assertGreaterEqual(hi, -math.expm1(-0.2))
        req["protocols"][1]["exact_readout"] = base["target"]
        self.assertEqual(
            ho.compare_recording_protocols(req)["result"]["protocols"][1][
                "mixture_risk"
            ],
            0,
        )

    def test_two_contact_and_task_schemas(self):
        from importlib import resources

        s = json.loads(
            resources.files("homological_observability")
            .joinpath("data", "examples", "two_contact_design.json")
            .read_text()
        )
        docs = [
            ho.run_target_request(s),
            ho.run_critical_request(critical_example("two-opportunities")),
        ]
        for sense in ["gross", "signed"]:
            req = recording_example("posterior", "two-contact-" + sense)
            docs.append(ho.infer_target_posterior(req))
        req = recording_example("compare-protocols", "two-contact")
        future = ho.compare_recording_protocols(req)
        docs.append(future)
        for row, expected in zip(
            future["result"]["protocols"], [0.1658346051446376, 0.01548533176842114, 0]
        ):
            self.assertAlmostEqual(row["mixture_risk"], expected)
        for doc in docs:
            task = doc["schema_name"].split(".")[-1]
            jsonschema.validate(
                doc["request"], ho.load_task_schema(task, document="request")
            )
            schema = ho.load_task_schema(task)
            jsonschema.validate(doc, schema)
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(dict(doc, schema_version=999), schema)

    def test_replay_status_rounding_and_action(self):
        req = dict(clock(0.1), record={"times": [1], "symbols": ["on"]})
        doc = ho.infer_target_posterior(req)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source"
            write_record_bundle(doc, src, "posterior")
            self.assertTrue(
                replay_run(src, root / "same")["replay"]["same_scientific_result"]
            )
            (src / "checksums.json").unlink()

            def run(changed, tag):
                (src / "result.json").write_text(json.dumps(changed))
                return replay_run(src, root / tag)["replay"]

            self.assertFalse(
                run(dict(doc, status="LIMIT_REACHED"), "changed")[
                    "same_scientific_result"
                ]
            )
            changed = deepcopy(doc)
            changed["result"]["models"][0]["decision"]["risk"] += 1e-16
            self.assertTrue(run(changed, "rounded")["same_scientific_result"])
            changed["result"]["models"][0]["decision"]["action"] = True
            self.assertFalse(run(changed, "action")["same_scientific_result"])
            with self.assertRaisesRegex(ValueError, "version"):
                run(dict(doc, schema_version=999), "v999")
