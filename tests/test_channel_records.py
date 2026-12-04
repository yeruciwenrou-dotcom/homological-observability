"""Public regressions for finite records and physically distinct parallel events."""

import json
import tempfile
import unittest
from importlib import resources
from pathlib import Path

import numpy as np

from homological_observability import (
    infer_target_posterior,
    run_target_request,
    write_target_bundle,
)
from homological_observability.applications import dfr
from homological_observability.record_io import recording_example


def motor():
    return json.loads(
        resources.files("homological_observability")
        .joinpath("data", "examples", "parallel_channel.json")
        .read_text()
    )


class LongRecordTests(unittest.TestCase):
    def test_conditioned_long_ring(self):
        # Independent convolution of a positive Skellam series over windings.
        for windows, reference in (
            (1, 0.978454778968927318),
            (2, 0.984765536724749086),
        ):
            req = recording_example("posterior", "triangle")
            req["record"].update(
                times=[1543 * i for i in range(windows + 1)],
                states=["a"] * (windows + 1),
            )
            out = infer_target_posterior(req)
            self.assertEqual(out["status"], "COMPLETE")
            self.assertAlmostEqual(out["result"]["map_risk"], reference, places=12)

    def test_no_counter_precision_reason_and_numpy(self):
        req = recording_example("posterior", "triangle")
        req["rates"][0]["rate"] = np.float32(1)
        req["target"]["coefficients"][0]["coefficient"] = np.int64(1)
        req["record"]["times"] = [np.int64(0), np.int64(1)]
        req["limits"] = {"tolerance": 1e-13, "max_grid_points": np.int32(65536)}
        out = infer_target_posterior(req)
        self.assertEqual(
            out["result"]["diagnostics"]["reason"], "posterior_error_budget_exceeded"
        )
        json.dumps(out, allow_nan=False)


class ChannelTargetTests(unittest.TestCase):
    def test_motor_replay_and_addition(self):
        for operation in ("design", "analyze"):
            with (
                self.subTest(operation=operation),
                tempfile.TemporaryDirectory() as folder,
            ):
                req = motor()
                req["operation"] = operation
                req["target"]["increments"]["ATP forward"] = np.int64(1)
                out = run_target_request(req)
                self.assertEqual(out["status"], "COMPLETE")
                w = out["result"]["witnesses"]
                self.assertEqual(len(w), 2)
                self.assertEqual(w[0]["target_values"], [1, 0])
                self.assertEqual(w[1]["histories"][0][0], w[1]["histories"][1][0])
                if operation == "design":
                    self.assertEqual(
                        out["result"]["minimum_designs"], [["ATP counter"]]
                    )
                dest = Path(folder) / "results"
                write_target_bundle(out, dest)
                replay = run_target_request(
                    json.loads((dest / "request.json").read_text())
                )
                self.assertEqual(replay, out)
                req["readouts"] = req.pop("candidates")
                self.assertFalse(run_target_request(req)["result"]["witnesses"])

    def test_self_events_waiting_and_multiple_starts(self):
        req = motor()
        req.update(operation="design", candidates=[])
        req["model"] = {
            "states": ["a", "b", "c"],
            "initial_states": ["a"],
            "channels": [
                {"id": "step", "from": "a", "to": "b"},
                {"id": "hidden", "from": "b", "to": "b"},
                {"id": "unreachable", "from": "c", "to": "c"},
            ],
        }
        req["target"] = {
            "name": "count",
            "increments": {"hidden": 3, "unreachable": 7},
            "endpoint_potential": {"a": -2, "b": 1},
        }
        r = run_target_request(req)["result"]
        self.assertEqual(len(r["witnesses"]), 1)
        w = r["witnesses"][0]
        self.assertEqual(w["histories"], [["step"], ["step", "hidden"]])
        self.assertEqual(w["target_values"], [3, 6])
        self.assertTrue(r["complete_minimum_list"])
        self.assertIsNone(r["minimum_added"])
        req["model"]["initial_states"].append("c")
        self.assertEqual(len(run_target_request(req)["result"]["witnesses"]), 2)

    def test_stopped_search_and_invalid_inputs(self):
        for key in ("max_pairs", "max_subsets"):
            req = dict(motor(), operation="design", limits={key: 1})
            out = run_target_request(req)
            self.assertEqual(out["status"], "LIMIT_REACHED")
            self.assertFalse(out["result"]["complete_minimum_list"])
        req = motor()
        req["target"]["increments"]["thermal slip"] = True
        with self.assertRaises(TypeError):
            run_target_request(req)

    def test_coset_actions_against_the_same_visible_input(self):
        data = dfr.load_dataset()
        req = dfr.make_predictions(
            data,
            [1.7, 1.7],
            semantics="conditional_mean",
            scheme="w",
            split="pressure",
            cohort="pressure",
        )
        base = dfr.evaluate_predictions(data, req)
        pmf = [
            {"value": z, "probability": p} for z, p in ((0, 0.55), (2, 0.05), (4, 0.4))
        ]
        posteriors = {r["trajectory_id"]: pmf for r in req["predictions"]}
        for loss, expected, extra in (
            ("squared", 2, {}),
            ("exact", 0, {"posteriors": posteriors}),
        ):
            out = dfr.evaluate_predictions(data, req, projection_loss=loss, **extra)
            self.assertEqual(out["raw"], base["raw"])
            self.assertEqual(
                [r["projected_prediction"] for r in out["records"]], [expected] * 2
            )
        with self.assertRaises(ValueError):
            dfr.evaluate_predictions(data, req, projection_loss="exact")
        with self.assertRaises(ValueError):
            dfr.legal_action(
                0,
                {"offset": 0, "step": 2},
                loss="exact",
                posterior=[{"value": 1, "probability": 1}],
            )
