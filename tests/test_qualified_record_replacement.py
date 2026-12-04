"""A record revision validates old knowledge before using the original prior.

The replacement pair was identified by the independent rc12 peer matrix;
these controls also distinguish a real extension from a replacement.
"""

import json
import math
import unittest
from copy import deepcopy
from pathlib import Path

from homological_observability import (
    RecordStudy,
    declare_current_weights,
    verify_current_weights,
)
from homological_observability._marked_experiment import evidence_identity
from homological_observability.onboarding import run_onboard


class QualifiedRecordReplacementTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_text()
        )["mechanism"]
        self.source["query"].update(false_positive=2, false_negative=3)

    @staticmethod
    def both_routes(source, record):
        table = dict(
            schema_version=1,
            goal="physical_count",
            source="same physical acquisition",
            acquisition_id="A",
            conditioned_weights="same_record",
            units={"time": "s"},
            rows=[{"t": t, "s": s} for t, s in zip(record["times"], record["symbols"])],
            mapping={"time": "t", "symbol": "s"},
            mechanism=source,
        )
        imported = run_onboard(table)
        revised = RecordStudy.from_request(source).revise(record=record).run()
        return imported["result"].get("posterior", imported), revised

    def test_valid_replacement_restarts_from_original_prior(self):
        record = {"times": [1], "symbols": ["no"]}
        survival = math.exp(-2)
        expected_dim = (0.75 + 0.25 * survival) / (1 + survival)
        expected_event = 0.75 * (1 - survival) / (1 + survival)
        for kind in ("verified", "declared"):
            current = deepcopy(self.source)
            if kind == "verified":
                current = verify_current_weights(current)
            else:
                current = declare_current_weights(
                    current, note="external current input"
                )
            for reverse in (False, True):
                source = deepcopy(current)
                if reverse:
                    source["candidates"].reverse()
                with self.subTest(kind=kind, reverse=reverse):
                    docs = self.both_routes(source, record)
                    for doc in docs:
                        self.assertEqual(doc["status"], "COMPLETE")
                        mix = doc["result"]["mixture"]
                        self.assertAlmostEqual(
                            mix["weights"]["dim"], expected_dim, places=13
                        )
                        self.assertAlmostEqual(
                            mix["decision"]["event_probability"],
                            expected_event,
                            places=13,
                        )
                        self.assertEqual(
                            mix["conditioned_weights"]["qualification"]["kind"],
                            "derived_numeric",
                        )
                    for key in ("weights", "pmf", "decision"):
                        self.assertEqual(
                            docs[0]["result"]["mixture"][key],
                            docs[1]["result"]["mixture"][key],
                        )

    def test_invalid_source_cannot_use_original_prior(self):
        record = {"times": [1], "symbols": ["no"]}
        for change in ("prior", "signature", "source_record", "lineage"):
            current = deepcopy(self.source)
            if change == "prior":
                current["weights"]["prior_values"] = {"dim": 0.75, "bright": 0.25}
            current = verify_current_weights(current)
            if change == "signature":
                current["weights"]["evidence_sha256"] = "0" * 64
            elif change == "source_record":
                current["weights"]["source_record"] = deepcopy(record)
            elif change == "lineage":
                current["weights"]["qualification"]["original_artifact_sha256"] = (
                    "0" * 64
                )
            for reverse in (False, True):
                source = deepcopy(current)
                if reverse:
                    source["candidates"].reverse()
                with self.subTest(change=change, reverse=reverse):
                    for doc in self.both_routes(source, record):
                        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
                        self.assertIsNone(doc["result"].get("mixture"))

    def test_no_prior_distinguishes_extension_from_replacement(self):
        source = deepcopy(self.source)
        source["candidates"][0]["rates"] = {
            "red-lit": 1,
            "blue-lit": 0,
            "red-unlit": 0,
            "blue-unlit": 0,
        }
        source["candidates"][1]["rates"] = {
            "red-lit": 0,
            "blue-lit": 4,
            "red-unlit": 0,
            "blue-unlit": 0,
        }
        del source["weights"]["prior_values"]
        source["weights"]["evidence_sha256"] = evidence_identity(
            source, source["record"]
        )
        source = declare_current_weights(source, note="external current distribution")
        dim = 0.25 / (1 + math.exp(0.5))
        bright = 0.75 / (1 + math.exp(2))
        expected = dim / (dim + bright)
        cases = (
            ("same", {"times": [1], "symbols": ["yes"]}, 0.25, "declared_input"),
            (
                "extend",
                {"times": [0.5, 1], "symbols": ["no", "yes"]},
                expected,
                "derived_numeric",
            ),
            ("replace", {"times": [1], "symbols": ["no"]}, None, None),
        )
        for reverse in (False, True):
            current = deepcopy(source)
            if reverse:
                current["candidates"].reverse()
            for case, record, probability, qualification in cases:
                with self.subTest(reverse=reverse, case=case):
                    for doc in self.both_routes(current, record):
                        if case == "replace":
                            self.assertEqual(doc["status"], "INPUTS_REQUIRED")
                            continue
                        self.assertEqual(doc["status"], "COMPLETE")
                        mix = doc["result"]["mixture"]
                        self.assertAlmostEqual(
                            mix["decision"]["event_probability"], probability, places=13
                        )
                        self.assertEqual(mix["decision"]["action"], case == "extend")
                        self.assertEqual(
                            mix["conditioned_weights"]["qualification"]["kind"],
                            qualification,
                        )


if __name__ == "__main__":
    unittest.main()
