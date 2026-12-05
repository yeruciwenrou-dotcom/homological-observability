"""Check channel inference against exact observation examples and independent laws."""

import math
import unittest

import numpy as np
from scipy.stats import poisson

from homological_observability import (
    compare_recording_protocols,
    infer_target_posterior,
)
from homological_observability.record_io import recording_example


def two_colors():
    return {
        "schema_version": 2,
        "model": {"states": ["red", "blue"], "channels": []},
        "initial": {"red": 0.5, "blue": 0.5},
        "target": {"name": "count", "increments": {}},
        "time_unit": "s",
        "source": "constructed example",
        "query": {"kind": "integer"},
        "emissions": {
            "red": {"miss": 0.99, "seen": 0.01},
            "blue": {"miss": 0.01, "seen": 0.99},
        },
        "candidates": [{"name": "first", "rates": {}}],
        "record": {"times": [0], "symbols": ["miss"]},
    }


class MarkedRecordTests(unittest.TestCase):
    def test_noisy_omission_informs_target_and_conditioning(self):
        r = two_colors()
        # A known preparation branches first, then the detector supplies a
        # symbol. Count 1 on entry into red and 0 on entry into blue.
        r["model"]["states"].append("start")
        r["model"]["channels"] = [
            {"id": s, "from": "start", "to": s} for s in ("red", "blue")
        ]
        r["initial"] = {"start": 1}
        r["target"]["increments"] = {"red": 1}
        r["emissions"]["start"] = {"other": 1}
        r["candidates"][0]["rates"] = {"red": 1, "blue": 1}
        r["record"]["times"] = [0.3]
        r["query"] = {"kind": "nonzero"}
        one = infer_target_posterior(r)["result"]["models"][0]
        self.assertAlmostEqual(one["decision"]["event_probability"], 0.99)
        self.assertAlmostEqual(math.exp(one["log_evidence"]), -math.expm1(-0.6) / 2)
        for s in ("red", "blue"):
            r["emissions"][s] = {"miss": 1}
        two = infer_target_posterior(r)["result"]["models"][0]
        self.assertAlmostEqual(two["decision"]["event_probability"], 0.5)

    def test_self_event_and_unknown_initial_offset(self):
        r = two_colors()
        r["model"]["channels"] = [{"id": "click", "from": "red", "to": "red"}]
        r["target"].update(
            increments={"click": 1}, endpoint_potential={"red": 12, "blue": -2}
        )
        r["candidates"][0]["rates"] = {"click": 2}
        r["record"] = {"times": [0.1, 1.1], "symbols": ["seen", "miss"]}
        # Both preparations give the same observed-symbol product; only red can click.
        m = infer_target_posterior(r)["result"]["models"][0]
        p = {x["value"]: x["probability"] for x in m["pmf"]}
        for k in range(8):
            self.assertAlmostEqual(p[k], 0.5 * poisson.pmf(k, 2.2) + 0.5 * (k == 0))
        self.assertLess(m["conditional_truncation_bound"], 1e-12)
        r["limits"] = {"max_cells": 5}
        self.assertEqual(infer_target_posterior(r)["status"], "LIMIT_REACHED")

    def test_prior_updated_once_and_unknown_weights(self):
        req = recording_example("posterior", "double-dot")
        result = infer_target_posterior(req)["result"]
        self.assertAlmostEqual(
            1 - result["mixture"]["decision"]["risk"], 0.527723, places=6
        )
        weights = result["mixture"]["weights"]
        prior = req["weights"]["values"]
        raw = {
            m["name"]: prior[m["name"]] * math.exp(m["log_evidence"])
            for m in result["models"]
        }
        for name, p in weights.items():
            self.assertAlmostEqual(p, raw[name] / sum(raw.values()))
        req["weights"].update(basis="conditioned_on_current_record", values=weights)
        req["query"] = {"kind": "nonzero", "false_positive": 1, "false_negative": 3}
        next_result = infer_target_posterior(req)["result"]
        for name, p in weights.items():
            self.assertAlmostEqual(p, next_result["mixture"]["weights"][name])
        self.assertEqual(next_result["mixture"]["decision"]["action"], True)
        del req["weights"]
        self.assertIsNone(infer_target_posterior(req)["result"]["mixture"])

    def test_next_experiment_against_independent_fourier_calculation(self):
        req = recording_example("compare-protocols", "double-dot")
        result = compare_recording_protocols(req)
        self.assertEqual(result["status"], "COMPLETE")
        a, b = result["result"]["protocols"]
        self.assertAlmostEqual(a["mixture_risk"], 0.2519687, places=7)
        self.assertAlmostEqual(b["mixture_risk"], 0.2385319, places=7)
        self.assertAlmostEqual(
            100 * (a["mixture_risk"] - a["risk_with_model_known"]), 0.0001344, places=6
        )
        req["candidates"].reverse()
        self.assertAlmostEqual(
            compare_recording_protocols(req)["result"]["protocols"][0]["mixture_risk"],
            a["mixture_risk"],
        )
        req["limits"] = {"max_records": 16}
        limited = compare_recording_protocols(req)
        self.assertEqual(limited["status"], "LIMIT_REACHED")
        self.assertEqual(len(limited["result"]["protocols"]), 1)
        self.assertAlmostEqual(
            limited["result"]["protocols"][0]["mixture_risk"], a["mixture_risk"]
        )

    def test_noisy_count_detector_and_changes_in_rates(self):
        req = two_colors()
        req["model"] = {
            "states": ["s"],
            "channels": [{"id": "click", "from": "s", "to": "s"}],
        }
        req["initial"] = {"s": 1}
        req["emissions"] = {"s": {"frame": 1}}
        req["candidates"] = [
            {
                "name": "sensor",
                "rates": {"click": 1},
                "segments": [{"start": 0.5, "rates": {"click": 3}}],
            }
        ]
        req["target"] = {"name": "true clicks", "increments": {"click": 1}}
        req["record"] = {
            "times": [0.2, 1.0],
            "likelihoods": [{"s": 0.5}, {"s": 1.0}],
            "counter": {"value": 1, "efficiencies": {"click": 0.5}, "dark_mean": 0.5},
        }
        result = infer_target_posterior(req)["result"]["models"][0]
        # Integrated true intensity 2. Missed events form an independent Pois(1).
        # Given one recorded count, it is physical with probability 2/3.
        pmf = {r["value"]: r["probability"] for r in result["pmf"]}
        for z in range(8):
            self.assertAlmostEqual(
                pmf[z], (poisson.pmf(z, 1) + 2 * poisson.pmf(z - 1, 1)) / 3
            )
        self.assertAlmostEqual(
            math.exp(result["log_evidence"]), 0.5 * poisson.pmf(1, 1.5)
        )

    def test_signed_readout_conditions_physical_count(self):
        req = two_colors()
        req["model"] = {
            "states": ["s"],
            "channels": [{"id": "slip", "from": "s", "to": "s"}],
        }
        req["initial"] = {"s": 1}
        req["emissions"] = {"s": {"frame": 1}}
        req["candidates"] = [{"name": "motor", "rates": {"slip": 2}}]
        req["target"] = {"name": "slips", "increments": {"slip": 1}}
        req["record"] = {
            "times": [0.5],
            "symbols": ["frame"],
            "exact_readout": {
                "quantity": {
                    "name": "backward displacement",
                    "increments": {"slip": -1},
                },
                "value": -1,
            },
        }
        out = infer_target_posterior(req)
        self.assertEqual(out["status"], "COMPLETE")
        model = out["result"]["models"][0]
        self.assertAlmostEqual(model["log_evidence"], -1)
        self.assertEqual(model["decision"]["action"], 1)
        self.assertAlmostEqual(model["decision"]["risk"], 0.0)

    def test_additional_signed_counter_in_a_new_experiment(self):
        req = two_colors()
        req["model"] = {
            "states": ["s"],
            "channels": [
                {"id": "forward", "from": "s", "to": "s"},
                {"id": "slip", "from": "s", "to": "s"},
            ],
        }
        req["initial"] = {"s": 1}
        req["emissions"] = {"s": {"frame": 1}}
        req["candidates"] = [{"name": "known", "rates": {"forward": 1, "slip": 1}}]
        req["target"] = {"name": "events", "increments": {"forward": 1, "slip": 1}}
        del req["record"]
        sensor = {"name": "backward readout", "increments": {"slip": -1}}
        req["protocols"] = [
            {"name": "frames", "times": [1]},
            {"name": "slip counter", "times": [1], "exact_readout": sensor},
            {"name": "all events", "times": [1], "exact_readout": req["target"]},
        ]
        result = compare_recording_protocols(req)
        self.assertEqual(result["status"], "COMPLETE")
        risks = [
            row["risks_by_model"]["known"] for row in result["result"]["protocols"]
        ]
        # Without a side counter the target is Pois(2); after observing slips only Pois(1) remains unknown.
        for risk, expected in zip(risks, [1 - 2 * math.exp(-2), 1 - math.exp(-1), 0]):
            self.assertAlmostEqual(risk, expected)

    def test_zero_evidence_for_one_candidate(self):
        req = two_colors()
        req["model"]["channels"] = [{"id": "move", "from": "red", "to": "blue"}]
        req["initial"] = {"red": 1}
        req["record"] = {"times": [1], "likelihoods": [{"red": 0, "blue": 1}]}
        del req["emissions"]
        req["candidates"] = [
            {"name": "stopped", "rates": {"move": 0}},
            {"name": "moves", "rates": {"move": 1}},
        ]
        req["weights"] = {
            "source": "toy prior",
            "basis": "prior",
            "values": {"moves": 0.5, "stopped": 0.5},
        }
        r = infer_target_posterior(req)
        self.assertEqual(r["status"], "COMPLETE")
        self.assertEqual(r["result"]["mixture"]["weights"], {"stopped": 0, "moves": 1})
        self.assertEqual(r["result"]["models"][0]["outcome"], "impossible_record")

    def test_exact_count_excludes_only_incompatible_mechanisms(self):
        req = two_colors()
        req["model"]["channels"] = [{"id": "move", "from": "red", "to": "blue"}]
        req["initial"] = {"red": 1}
        req["target"]["increments"] = {"move": 1}
        req["candidates"] = [
            {"name": "open", "rates": {"move": 1}},
            {"name": "shut", "rates": {"move": 0}},
        ]
        req["weights"] = {
            "basis": "prior",
            "source": "equal calibration",
            "values": {"open": 0.5, "shut": 0.5},
        }
        req["record"] = {
            "times": [1],
            "likelihoods": [{"red": 1, "blue": 1}],
            "exact_readout": {"quantity": req["target"], "value": 1},
        }
        for _ in range(2):
            result = infer_target_posterior(req)
            self.assertEqual(result["status"], "COMPLETE")
            mixture = result["result"]["mixture"]
            self.assertEqual(mixture["weights"], {"open": 1, "shut": 0})
            self.assertEqual(mixture["decision"]["action"], 1)
            req["candidates"].reverse()
        req["record"]["exact_readout"]["value"] = 1000
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(result["result"]["outcome"], "impossible_record")

    def test_early_frame_can_rule_out_all_count_overflows(self):
        req = two_colors()
        # Only red can accumulate arbitrarily large counts. A frame which
        # excludes red also rules out trajectories which crossed the cutoff.
        req["model"]["channels"] = [{"id": "click", "from": "red", "to": "red"}]
        req["candidates"] = [{"name": "known", "rates": {"click": 0.01}}]
        frame = {"red": 0, "blue": 1}
        req["record"] = {
            "times": [0.5, 1],
            "likelihoods": [frame, {"red": 1, "blue": 1}],
            "exact_readout": {
                "quantity": {"name": "count", "increments": {"click": 1}},
                "value": 1000,
            },
        }
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(result["result"]["outcome"], "impossible_record")
        frame.update(red=1, blue=0)
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "LIMIT_REACHED")
        self.assertEqual(
            result["result"]["reason"], "zero_retained_signed_readout_evidence"
        )

    def test_opposite_direction_count_uses_each_candidates_active_rates(self):
        req = two_colors()
        req["initial"] = {"red": 1}
        req["model"]["channels"] = [
            {"id": e, "from": "red", "to": "red"} for e in ("forward", "backward")
        ]
        forward = {"forward": 1, "backward": 0}
        backward = {"forward": 0, "backward": 1}
        req["candidates"] = [
            {
                "name": "forward",
                "rates": forward,
                "segments": [{"start": 1, "rates": backward}],
            },
            {"name": "backward", "rates": backward},
        ]
        req["weights"] = {
            "basis": "prior",
            "source": "two directions",
            "values": {"forward": 0.5, "backward": 0.5},
        }
        req["record"] = {
            "times": [1],
            "likelihoods": [{"red": 1, "blue": 1}],
            "exact_readout": {
                "quantity": {
                    "name": "signed",
                    "increments": {"forward": 1, "backward": -1},
                },
                "value": -1,
            },
        }
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(
            result["result"]["mixture"]["weights"], {"forward": 0, "backward": 1}
        )
        self.assertEqual(result["result"]["models"][0]["outcome"], "impossible_record")
        # A positive interval of reverse calibration is physically distinct
        # even when its start would round to the horizon as a binary float.
        req["candidates"][0]["segments"][0]["start"] = (
            "999999999999999999/1000000000000000000"
        )
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertGreater(result["result"]["mixture"]["weights"]["forward"], 0)

    def test_one_sided_count_includes_endpoint_potential(self):
        req = two_colors()
        req["model"]["channels"] = [{"id": "step", "from": "red", "to": "blue"}]
        req["initial"] = {"red": 1}
        req["candidates"] = [{"name": "open", "rates": {"step": 1}}]
        req["record"] = {"times": [1], "likelihoods": [{"red": 0, "blue": 1}]}
        for increment, potential in ((1, -2), (-1, 2), (0, -2), (0, 2)):
            req["record"]["exact_readout"] = {
                "quantity": {
                    "name": "counter",
                    "increments": {"step": increment},
                    "endpoint_potential": {"blue": potential},
                },
                "value": increment + potential,
            }
            with self.subTest(increment=increment, potential=potential):
                result = infer_target_posterior(req)
                self.assertEqual(result["status"], "COMPLETE")
                self.assertAlmostEqual(
                    result["result"]["models"][0]["log_evidence"],
                    math.log(-math.expm1(-1)),
                )

    def test_one_sided_total_count_survives_coboundary_reexpression(self):
        # Each written quantity equals sign * (N_red_blue + N_blue_red).
        for sign in (-1, 1):
            req = two_colors()
            req["initial"] = {"red": 1}
            req["model"]["channels"] = [
                {"id": "out", "from": "red", "to": "blue"},
                {"id": "back", "from": "blue", "to": "red"},
            ]
            req["candidates"] = [{"name": "known", "rates": {"out": 1, "back": 1}}]
            req["record"] = {
                "times": [1],
                "likelihoods": [{"red": 1, "blue": 1}],
                "exact_readout": {
                    "quantity": {
                        "name": "total jumps with a moved endpoint potential",
                        "increments": {"out": 3 * sign, "back": -sign},
                        "endpoint_potential": {"blue": -2 * sign},
                    },
                    "value": -sign,
                },
            }
            with self.subTest(sign=sign, count=-sign):
                result = infer_target_posterior(req)
                self.assertEqual(result["status"], "COMPLETE")
                self.assertEqual(result["result"]["outcome"], "impossible_record")
            for count in (0, sign):
                req["record"]["exact_readout"]["value"] = count
                with self.subTest(sign=sign, count=count):
                    result = infer_target_posterior(req)
                    self.assertEqual(result["status"], "COMPLETE")
                    self.assertAlmostEqual(
                        result["result"]["models"][0]["log_evidence"], -1
                    )

        # A positive written jump can have a legitimate negative total count.
        req = two_colors()
        req["initial"] = {"red": 1}
        req["model"]["channels"] = [{"id": "jump", "from": "red", "to": "blue"}]
        req["candidates"] = [{"name": "known", "rates": {"jump": 1}}]
        req["record"] = {
            "times": [1],
            "likelihoods": [{"red": 0, "blue": 1}],
            "exact_readout": {
                "quantity": {
                    "name": "negative endpoint contribution",
                    "increments": {"jump": 1},
                    "endpoint_potential": {"blue": -2},
                },
                "value": -1,
            },
        }
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertAlmostEqual(
            result["result"]["models"][0]["log_evidence"], math.log(-math.expm1(-1))
        )

        # Mixed total increments retain either rare positive direction.
        req["model"]["channels"] = [
            {"id": e, "from": "red", "to": "red"} for e in ("plus", "minus")
        ]
        req["record"]["likelihoods"] = [{"red": 1, "blue": 1}]
        req["record"]["exact_readout"]["quantity"] = {
            "name": "signed Poisson flows",
            "increments": {"plus": 1, "minus": -1},
        }
        for sign in (-1, 1):
            for rare in (1e-25, 1e-300):
                req["candidates"][0]["rates"] = {
                    "plus": rare if sign > 0 else 1,
                    "minus": rare if sign < 0 else 1,
                }
                req["record"]["exact_readout"]["value"] = sign
                with self.subTest(rare_direction=sign, rate=rare):
                    result = infer_target_posterior(req)
                    self.assertIn(result["status"], ("COMPLETE", "LIMIT_REACHED"))
                    self.assertNotEqual(
                        result["result"].get("outcome"), "impossible_record"
                    )
                    self.assertTrue(
                        all(
                            m.get("outcome") != "impossible_record"
                            for m in result["result"]["models"]
                        )
                    )
                    if rare == 1e-25:
                        self.assertEqual(result["status"], "COMPLETE")
                        self.assertAlmostEqual(
                            result["result"]["models"][0]["log_evidence"],
                            math.log(rare) - 1,
                        )

    def test_signed_count_can_return_after_mandatory_overflow(self):
        req = two_colors()
        req["initial"] = {"red": 1}
        channels = [
            {"id": name + color, "from": color, "to": other}
            for name in ("plus", "minus")
            for color, other in (("red", "blue"), ("blue", "red"))
        ]
        req["model"]["channels"] = channels
        req["emissions"] = {"red": {"R": 1}, "blue": {"B": 1}}
        readout = {
            "name": "signed crossings",
            "increments": {
                c["id"]: 1 if c["id"].startswith("plus") else -1 for c in channels
            },
        }
        forward = {e: 1e-12 if s == 1 else 0 for e, s in readout["increments"].items()}
        reverse = {e: 1e-12 if s == -1 else 0 for e, s in readout["increments"].items()}
        req["candidates"] = [
            {
                "name": "known",
                "rates": forward,
                "segments": [{"start": 8, "rates": reverse}],
            }
        ]
        # Sixteen successive color changes force at least eight forward
        # crossings then eight backward ones. Exactly one change per interval
        # has positive probability and ends with net count zero.
        req["record"] = {
            "times": list(range(1, 17)),
            "symbols": ["B", "R"] * 8,
            "exact_readout": {"quantity": readout, "value": 0},
        }
        result = infer_target_posterior(req)
        self.assertEqual(result["status"], "LIMIT_REACHED")
        self.assertEqual(
            result["result"]["reason"], "zero_retained_signed_readout_evidence"
        )

    def test_noncommuting_piecewise_schedule_and_dense_fallback(self):
        req = two_colors()
        req["model"] = {
            "states": ["a", "b", "c"],
            "channels": [
                {"id": "ab", "from": "a", "to": "b"},
                {"id": "bc", "from": "b", "to": "c"},
            ],
        }
        req["initial"] = {"a": 1}
        req["target"] = {
            "name": "reached c",
            "increments": {},
            "endpoint_potential": {"c": 1},
        }
        first = {"ab": 2, "bc": 0}
        second = {"ab": 0, "bc": 2}
        req["record"] = {"times": [2.0], "likelihoods": [{"a": 1, "b": 1, "c": 1}]}
        del req["emissions"]
        req["candidates"] = [
            {
                "name": "forward",
                "rates": first,
                "segments": [{"start": 1.0, "rates": second}],
            },
            {
                "name": "backward",
                "rates": second,
                "segments": [{"start": 1.0, "rates": first}],
            },
        ]
        req["query"] = {"kind": "nonzero"}
        model = infer_target_posterior(req)["result"]["models"]
        self.assertAlmostEqual(
            model[0]["decision"]["event_probability"], (-math.expm1(-2)) ** 2
        )
        self.assertAlmostEqual(model[1]["decision"]["event_probability"], 0)
        first["ab"] = 200
        model = infer_target_posterior(req)["result"]["models"]
        self.assertIn("dense_matrix_exponential", model[0]["propagation_methods"])

    def test_forgetting_added_frame_recovers_the_original_joint_law(self):
        from homological_observability.marked_records import _protocol_law

        req = recording_example("compare-protocols", "noisy-double-dot")
        for candidate in req["candidates"]:
            a, *_ = _protocol_law(req, candidate, [0.01, 0.02])
            b, *_ = _protocol_law(req, candidate, [0.005, 0.01, 0.02])
            for z in a:
                np.testing.assert_allclose(
                    a[z], b[z].reshape(4, 16).sum(axis=0), atol=2e-14, rtol=0
                )

    def test_malformed_acquisition_and_inputs(self):
        for times in ([-1], [1, 1], [True]):
            r = two_colors()
            r["record"]["times"] = times
            with self.assertRaises((TypeError, ValueError)):
                infer_target_posterior(r)
        r = two_colors()
        with self.assertRaises(ValueError):
            infer_target_posterior(dict(r, initial={"red": np.nan}))
        r["record"]["symbols"] = ["unknown"]
        with self.assertRaises(ValueError):
            infer_target_posterior(r)
