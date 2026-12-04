"""Table binding preserves the source qualification across equivalent displays."""

import json
import math
import unittest
from copy import deepcopy
from pathlib import Path

from homological_observability import (
    RecordStudy,
    declare_current_weights,
    infer_history,
    verify_current_weights,
)
from homological_observability._marked_experiment import evidence_identity
from homological_observability.onboarding import run_onboard


class QualifiedTableBindingTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_text()
        )["mechanism"]
        self.source["query"].update(false_positive=2, false_negative=1)

    def make_source(self, kind, reverse):
        source = deepcopy(self.source)
        if kind == "wrong_prior":
            source["weights"]["prior_values"] = {"dim": 0.75, "bright": 0.25}
        if kind == "declare":
            del source["weights"]["prior_values"]
            source = declare_current_weights(source, note="external analytic input")
        else:
            source = verify_current_weights(source)
        if reverse:
            source["candidates"].reverse()
        return source

    @staticmethod
    def table(source, record=None):
        record = source["record"] if record is None else record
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
        if "exact_readout" in record:
            table["observations"] = {"exact_readout": record["exact_readout"]}
        return table

    def test_same_record_retains_qualification_and_rejects_conflicts(self):
        for kind in ("verify", "declare", "wrong_prior"):
            for reverse in (False, True):
                with self.subTest(kind=kind, reverse=reverse):
                    source = self.make_source(kind, reverse)
                    doc = run_onboard(self.table(source))
                    direct = infer_history(source)
                    self.assertEqual(doc["status"], direct["status"])
                    if kind == "wrong_prior":
                        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
                        self.assertNotIn("posterior_request", doc["result"])
                    else:
                        self.assertEqual(doc["status"], "COMPLETE")
                        self.assertEqual(
                            doc["result"]["posterior_request"]["weights"],
                            source["weights"],
                        )
                        self.assertEqual(
                            doc["result"]["posterior"]["result"]["mixture"],
                            direct["result"]["mixture"],
                        )

    def test_added_observation_uses_joint_record_once(self):
        records = (
            {"times": [0.5, 1], "symbols": ["no", "yes"]},
            {
                "times": [1],
                "symbols": ["yes"],
                "exact_readout": {
                    "quantity": {"name": "red-lit", "increments": {"red-lit": 1}},
                    "value": 0,
                },
            },
        )
        for kind in ("verify", "declare", "wrong_prior"):
            for reverse in (False, True):
                for record in records:
                    with self.subTest(kind=kind, reverse=reverse, record=record):
                        source = self.make_source(kind, reverse)
                        doc = run_onboard(self.table(source, record))
                        direct = (
                            RecordStudy.from_request(source).revise(record=record).run()
                        )
                        self.assertEqual(doc["status"], direct["status"])
                        if kind == "wrong_prior":
                            self.assertEqual(doc["status"], "INPUTS_REQUIRED")
                        else:
                            self.assertEqual(doc["status"], "COMPLETE")
                            for key in ("weights", "pmf", "decision"):
                                self.assertEqual(
                                    doc["result"]["posterior"]["result"]["mixture"][
                                        key
                                    ],
                                    direct["result"]["mixture"][key],
                                )
                            self.assertEqual(
                                direct["result"]["mixture"]["conditioned_weights"][
                                    "qualification"
                                ]["kind"],
                                "derived_numeric",
                            )

    def test_invalid_source_cannot_fall_back_to_original_prior(self):
        for reverse in (False, True):
            for change in ("signature", "source_record", "lineage"):
                source = self.make_source("verify", reverse)
                if change == "signature":
                    source["weights"]["evidence_sha256"] = "0" * 64
                elif change == "source_record":
                    source["weights"]["source_record"] = {
                        "times": [1],
                        "symbols": ["no"],
                    }
                else:
                    source["weights"]["qualification"]["original_artifact_sha256"] = (
                        "0" * 64
                    )
                for record in (
                    {"times": [1], "symbols": ["yes"]},
                    {"times": [0.5, 1], "symbols": ["no", "yes"]},
                    {"times": [2], "symbols": ["yes"]},
                ):
                    with self.subTest(reverse=reverse, change=change, record=record):
                        doc = run_onboard(self.table(source, record))
                        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
                        self.assertNotIn("posterior_request", doc["result"])

    def test_inserted_frame_changes_weights_by_conditional_likelihood(self):
        source = deepcopy(self.source)
        source["candidates"][1]["rates"]["blue-unlit"] += 0.25
        del source["weights"]["prior_values"]
        source["weights"]["evidence_sha256"] = evidence_identity(
            source, source["record"]
        )
        source = declare_current_weights(source, note="external current distribution")
        record = {"times": [0.5, 1], "symbols": ["no", "yes"]}
        # For a single absorption, P(no at t/2 | yes at t) = 1/(1+exp(rate*t/2)).
        dim = 0.25 / (1 + math.exp(1))
        bright = 0.75 / (1 + math.exp(1.125))
        expected = dim / (dim + bright)
        self.assertGreater(abs(expected - 0.25), 0.01)
        for reverse in (False, True):
            source = deepcopy(source)
            if reverse:
                source["candidates"].reverse()
            table_doc = run_onboard(self.table(source, record))
            object_doc = RecordStudy.from_request(source).revise(record=record).run()
            for doc in (table_doc["result"]["posterior"], object_doc):
                with self.subTest(reverse=reverse, schema=doc["schema_name"]):
                    self.assertEqual(doc["status"], "COMPLETE")
                    mix = doc["result"]["mixture"]
                    self.assertAlmostEqual(mix["weights"]["dim"], expected, places=13)
                    self.assertEqual(
                        mix["conditioned_weights"]["values"], mix["weights"]
                    )
                    self.assertEqual(
                        mix["conditioned_weights"]["qualification"]["kind"],
                        "derived_numeric",
                    )
