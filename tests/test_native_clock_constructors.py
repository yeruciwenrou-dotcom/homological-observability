"""Public object constructors preserve physical time before freezing requests."""

import math
import unittest
from copy import deepcopy
from fractions import Fraction

import numpy as np

from homological_observability import ChannelExperiment
from homological_observability.onboarding import onboard_data
from homological_observability.posterior import infer_target_posterior


def mechanism():
    return {
        "schema_version": 2,
        "source": "Independent gated absorber",
        "time_unit": "s",
        "model": {
            "states": ["a", "b"],
            "channels": [{"id": "jump", "from": "a", "to": "b"}],
        },
        "initial": {"a": 1},
        "emissions": {"a": {"x": 1}, "b": {"x": 1}},
        "target": {"name": "crossing", "increments": {"jump": 1}},
        "query": {"kind": "nonzero"},
        "candidates": [
            {
                "name": "known",
                "rates": {"jump": 0},
                "segments": [{"start": "1/10", "rates": {"jump": 1e18}}],
            }
        ],
    }


def decision(doc):
    result = doc["result"].get("posterior", doc)["result"]
    return result["models"][0]["decision"]


class NativeClockConstructors(unittest.TestCase):
    def test_fraction_gate_and_native_float_gate_are_different_experiments(self):
        q = mechanism()
        q["candidates"][0]["segments"][0]["start"] = Fraction(1, 10)
        original = deepcopy(q)
        experiment = ChannelExperiment.from_request(q)
        record = {"times": (0.05, 0.1), "symbols": ["x", "x"]}
        study = experiment.record("A", record, target=q["target"], query=q["query"])
        d = decision(study.run())
        expected = -math.expm1(
            -float((Fraction(0.1) - Fraction(1, 10)) * Fraction(1e18))
        )
        self.assertAlmostEqual(d["event_probability"], expected, places=12)
        self.assertIs(d["action"], True)
        self.assertEqual(q, original)
        self.assertEqual(
            Fraction(experiment.definition()["candidates"][0]["segments"][0]["start"]),
            Fraction(1, 10),
        )
        self.assertIsInstance(study.request()["record"]["times"][-1], float)

        q["candidates"][0]["segments"][0]["start"] = 0.1
        floating = ChannelExperiment.from_request(q)
        d = decision(floating.infer(q["target"], record, query=q["query"]))
        self.assertEqual(d["event_probability"], 0)
        self.assertIs(d["action"], False)

    def test_fraction_record_and_table_clocks_do_not_cross_the_gate(self):
        q = mechanism()
        experiment = ChannelExperiment.from_request(q)
        for sequence in (list, tuple):
            with self.subTest(sequence=sequence.__name__):
                record = {
                    "times": sequence(["1/20", Fraction(1, 10)]),
                    "symbols": ["x", "x"],
                }
                study = experiment.record(
                    "A", record, target=q["target"], query=q["query"]
                )
                d = decision(study.run())
                self.assertEqual(d["event_probability"], 0)
                self.assertIs(d["action"], False)
                revised = study.revise(record=record)
                self.assertEqual(decision(revised.run())["event_probability"], 0)

                rows = [sequence(["1/20", "x"]), sequence([Fraction(1, 10), "x"])]
                original = deepcopy(rows)
                for index in (int, np.int64):
                    with self.subTest(index=index.__name__):
                        d = decision(
                            onboard_data(
                                rows,
                                mapping={"time": index(0), "symbol": index(1)},
                                units={"time": "s"},
                                source="Native table",
                                goal="physical_count",
                                preparation_origin=Fraction(0),
                                mechanism=q,
                            )
                        )
                        self.assertEqual(d["event_probability"], 0)
                        self.assertIs(d["action"], False)
                        self.assertEqual(rows, original)

    def test_nonclock_values_and_dictionary_task_boundary_are_unchanged(self):
        q = mechanism()
        q["candidates"][0]["segments"][0]["rates"]["jump"] = Fraction(1, 3)
        device = ChannelExperiment.from_request(q)
        rate = device.definition()["candidates"][0]["segments"][0]["rates"]["jump"]
        self.assertIsInstance(rate, float)
        self.assertEqual(rate, float(Fraction(1, 3)))
        q["record"] = {"times": [Fraction(1, 10)], "symbols": ["x"]}
        with self.assertRaisesRegex(TypeError, "JSON values"):
            infer_target_posterior(q)
