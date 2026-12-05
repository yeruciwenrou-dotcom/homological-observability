"""Public paths for continuing an independently calibrated record."""

import json
import math
import unittest
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import validate

from homological_observability import (
    RecordStudy,
    adopt_current_weights,
    compare_recording_protocols,
    declare_current_weights,
    infer_history,
    load_task_schema,
    verify_current_weights,
)
from homological_observability._clock_io import read_authored, request_json
from homological_observability._marked_experiment import evidence_identity
from homological_observability.cli import main as cli_main
from homological_observability.onboarding import run_onboard


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.table = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_bytes()
        )
        self.source = self.table["mechanism"]
        self.q = self.source["weights"]["values"]
        self.reference = -math.expm1(-3) / 2

    def transfer(self, source):
        return run_onboard(dict(self.table, mechanism=source))

    def stop(self, source, status, reason):
        doc = self.transfer(source)
        self.assertEqual(doc["status"], status)
        self.assertEqual(doc["result"]["source_evidence"]["reason"], reason)
        self.assertNotIn("posterior_request", doc["result"])
        with self.assertRaisesRegex(ValueError, reason):
            RecordStudy.from_request(source).next_experiment(
                "B", [{"name": "frame", "times": [1]}]
            )

    def success(self, source, expected=None):
        doc = self.transfer(source)
        self.assertEqual(
            doc["status"], "COMPLETE", doc["result"].get("source_evidence")
        )
        req = doc["result"]["posterior_request"]
        validate(req, load_task_schema("marked-posterior", document="request"))
        validate(doc["result"]["posterior"], load_task_schema("marked-posterior"))
        self.assertEqual(req["weights"]["inheritance"]["source_request"], source)
        self.assertEqual(req["weights"]["values"], source["weights"]["values"])
        self.assertEqual(read_authored(request_json(req)), req)
        mix = doc["result"]["posterior"]["result"]["mixture"]
        if expected is not None:
            self.assertAlmostEqual(
                mix["decision"]["event_probability"], expected, places=13
            )
        self.assertEqual(mix, RecordStudy.from_request(req).run()["result"]["mixture"])
        child = RecordStudy.from_request(source).next_experiment(
            "B", [{"name": "frame", "times": [1]}]
        )
        self.assertEqual(child["request"]["weights"], req["weights"])
        self.assertEqual(
            mix["conditioned_weights"]["qualification"]["kind"], "derived_numeric"
        )
        return req, mix

    def test_cli_explains_unusable_qualification_inputs(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "source.json"
            for source, operation, expected in (
                (self.source, "adopt", "nonempty adoption note"),
                (self.table, "verify", "use its mechanism object"),
            ):
                with self.subTest(operation=operation):
                    path.write_text(json.dumps(source), encoding="utf-8")
                    message = StringIO()
                    with redirect_stderr(message):
                        status = cli_main(["qualify-weights", operation, str(path)])
                    self.assertEqual(status, 2)
                    self.assertIn(expected, message.getvalue())

    def test_verified_and_declared(self):
        for with_prior, operation in (
            (True, "verify"),
            (True, "declare"),
            (False, "declare"),
        ):
            s = deepcopy(self.source)
            if not with_prior:
                del s["weights"]["prior_values"]
            s = (
                verify_current_weights(s)
                if operation == "verify"
                else declare_current_weights(s, note="external calibration")
            )
            with self.subTest(with_prior=with_prior, operation=operation):
                req, mix = self.success(s, self.reference)
                self.assertEqual(
                    req["weights"]["inheritance"]["relation"]["status"],
                    "certified" if with_prior else "not_asserted",
                )
                self.assertIs(mix["decision"]["action"], False)

    def test_planning_requires_transfer_of_source_bound_weights(self):
        protocols = [{"name": "frame", "times": [1]}]
        qualified = verify_current_weights(self.source)
        child = RecordStudy.from_request(qualified).next_experiment("B", protocols)
        request = child["request"]
        expected = -math.expm1(-2) / 2
        self.assertAlmostEqual(
            child["result"]["protocols"][0]["mixture_risk"], expected
        )
        self.assertEqual(
            compare_recording_protocols(request)["result"], child["result"]
        )
        for values in (self.q, {"dim": 0.5, "bright": 0.5}):
            source = deepcopy(self.source)
            source["weights"]["values"] = values
            raw = dict(request, weights=verify_current_weights(source)["weights"])
            with self.subTest(values=values):
                with self.assertRaisesRegex(ValueError, "next_experiment"):
                    compare_recording_protocols(raw)
                # Omitting the acquisition label must not bypass source verification.
                raw.pop("acquisition")
                with self.assertRaisesRegex(ValueError, "next_experiment"):
                    compare_recording_protocols(raw)

    def test_identity_and_physical_changes(self):
        qualified = verify_current_weights(self.source)
        for key in (
            "reverse",
            "loss",
            "target",
            "clock",
            "frame",
            "counter",
            "calibration",
            "digest",
            "values",
            "original",
        ):
            s = deepcopy(qualified)
            with self.subTest(key=key):
                if key == "reverse":
                    s["candidates"].reverse()
                if key == "loss":
                    s["query"]["false_positive"] = 3
                if key == "target":
                    s["target"] = {"name": "none", "increments": {}}
                if key == "clock":
                    s["record"]["times"] = [2]
                if key == "frame":
                    s["record"] = {"times": [1], "symbols": ["no"]}
                if key == "counter":
                    s["record"]["counter"] = {"increments": {"red-lit": 1}, "value": 1}
                if key == "calibration":
                    s["candidates"][0]["rates"]["red-lit"] += 1
                if key == "digest":
                    s["weights"]["evidence_sha256"] = "0" * 64
                if key == "values":
                    s["weights"]["values"] = {"dim": 0.5, "bright": 0.5}
                if key == "original":
                    del s["weights"]["qualification"]["original_artifact_request"]
                if key in ("loss", "target", "reverse"):
                    self.success(s, 0 if key == "target" else self.reference)
                else:
                    self.assertEqual(self.transfer(s)["status"], "INPUTS_REQUIRED")

    def test_source_budget_and_scope(self):
        s = deepcopy(self.source)
        s["weights"]["prior_values"] = {"dim": 0.75, "bright": 0.25}
        self.stop(
            verify_current_weights(s),
            "INPUTS_REQUIRED",
            "source_prior_bayes_relation_contradicted",
        )
        s = deepcopy(self.source)
        s["candidates"][0]["rates"]["red-unlit"] = 2
        s["weights"]["evidence_sha256"] = evidence_identity(s, s["record"])
        self.stop(
            declare_current_weights(s, note="external q"),
            "LIMIT_REACHED",
            "source_weight_consistency_not_certified",
        )
        del s["weights"]["prior_values"]
        self.success(declare_current_weights(s, note="input assumption"))
        self.stop(
            verify_current_weights(s),
            "LIMIT_REACHED",
            "source_weight_consistency_not_certified",
        )
        self.stop(self.source, "INPUTS_REQUIRED", "legacy_current_weights_unqualified")
        s = deepcopy(self.source)
        s["limits"] = {"max_cells": 1}
        self.assertEqual(
            self.transfer(verify_current_weights(s))["status"], "LIMIT_REACHED"
        )

    def test_numeric_and_explicit_adoption(self):
        req, mix = self.success(verify_current_weights(self.source), self.reference)
        current = dict(req, weights=mix["conditioned_weights"])

        def transfer_c(s):
            return run_onboard(dict(self.table, mechanism=s, acquisition_id="C"))

        for change in ("original", "delete_prior", "source", "reopen"):
            s = deepcopy(current)
            if change == "delete_prior":
                del s["weights"]["prior_values"]
            if change == "source":
                s["weights"]["source"] = "Exact Bayesian certificate"
            if change == "reopen":
                s = read_authored(request_json(s))
            with self.subTest(change=change):
                doc = transfer_c(s)
                self.assertEqual(
                    doc["result"]["source_evidence"]["reason"],
                    "derived_numeric_not_transfer_qualified",
                )
        adopted = adopt_current_weights(
            current, note="use B estimate as my new experimental assumption"
        )
        parent = adopted["weights"]["qualification"]["parent_request"]
        self.assertEqual(parent, current)
        self.assertNotIn("prior_values", adopted["weights"])
        self.assertEqual(transfer_c(adopted)["status"], "COMPLETE")
        parent["weights"]["prior_values"]["dim"] = 1
        self.assertEqual(transfer_c(adopted)["status"], "INPUTS_REQUIRED")

    def test_logs_impossible_support_and_tampering(self):
        s = deepcopy(self.source)
        del s["weights"]["prior_values"]
        extra = deepcopy(s["candidates"][0])
        extra["name"] = "tiny"
        s["candidates"].append(extra)
        s["weights"]["values"]["tiny"] = math.ulp(0.0)
        s["weights"]["log_values"] = {
            "dim": math.log(0.25),
            "bright": math.log(0.75),
            "tiny": -744.5,
        }
        s["weights"]["evidence_sha256"] = evidence_identity(s, s["record"])
        req, _ = self.success(
            declare_current_weights(s, note="measured log weights"), self.reference
        )
        self.assertEqual(req["weights"]["log_values"]["tiny"], -744.5)
        for c in ("values", "receipt", "source"):
            broken = deepcopy(req)
            if c == "values":
                broken["weights"]["values"].update(dim=0.5, bright=0.5)
            if c == "receipt":
                broken["weights"]["inheritance"]["relation"]["status"] = "certified"
            if c == "source":
                broken["weights"]["inheritance"]["source_request"]["record"][
                    "times"
                ] = [2]
            with self.subTest(c=c), self.assertRaises(ValueError):
                infer_history(broken)
        extra["rates"] = {k: 0 for k in extra["rates"]}
        s["weights"]["evidence_sha256"] = evidence_identity(s, s["record"])
        self.stop(
            declare_current_weights(s, note="source check"),
            "INPUTS_REQUIRED",
            "current_weights_conflict_with_source_support",
        )
