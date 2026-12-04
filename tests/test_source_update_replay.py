"""Old rc12 numerical source updates are confined to verified archive replay."""

import hashlib
import json
import math
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from jsonschema import Draft202012Validator

import homological_observability as ho
from homological_observability._artifacts import _sha256, write_task_archive
from homological_observability._marked_experiment import (
    historical_source_updates,
    historical_weights,
    inherit_record_knowledge,
)
from homological_observability.onboarding import run_onboard
from homological_observability.replay import _rc12_source_update_scope, replay_run


class SourceUpdateReplayTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = Path(__file__).parent / "fixtures" / "rc12_source_update"
        self.original = json.loads((self.fixtures / "C/result.json").read_bytes())
        self.c = deepcopy(self.original["request"])
        self.b = self.c["weights"]["inheritance"]["source_request"]

    def rewrite(self, folder, document):
        write_task_archive(folder, document["request"], document, "Test control")

    def bind(self, document, request):
        document["request"] = request
        document["request_sha256"] = _sha256(request)
        return document

    def assert_reset(self):
        self.assertFalse(historical_weights.get())
        self.assertIsNone(historical_source_updates.get())

    def test_real_original_archives_replay_twice_with_scoped_interpretation(self):
        before = {
            p: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in self.fixtures.rglob("*")
            if p.is_file()
        }
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, schema in (
                ("C", ho.load_task_schema("marked-posterior")),
                ("onboard-C", ho.load_task_schema("onboard")),
            ):
                with self.subTest(name=name):
                    old = json.loads(
                        (self.fixtures / name / "result.json").read_bytes()
                    )
                    first = replay_run(self.fixtures / name, root / name)
                    second = replay_run(root / name, root / (name + "-again"))
                    self.assertIn(
                        first["replay"]["assessment"],
                        ("identical", "consistent_with_comparison_tolerances"),
                    )
                    self.assertEqual(second["replay"]["assessment"], "identical")
                    for doc in (first, second):
                        self.assertTrue(doc["replay"]["same_scientific_result"])
                        self.assertFalse(doc["replay"]["action_changes"])
                        self.assertEqual(doc["request"], old["request"])
                        self.assertNotIn("weight_contract", doc["replay"])
                        scope = doc["replay"]["source_update_contract"]
                        self.assertEqual(
                            scope["source_request_sha256"], [_sha256(self.b)]
                        )
                        Draft202012Validator(schema).validate(doc)
                        posterior = doc if name == "C" else doc["result"]["posterior"]
                        weights = posterior["result"]["mixture"]["conditioned_weights"]
                        self.assertEqual(
                            weights["qualification"]["kind"], "derived_numeric"
                        )
                        self.assertEqual(
                            posterior["request"]["weights"]["values"],
                            self.c["weights"]["values"],
                        )
                    self.assertEqual(
                        first["replay"]["source_update_contract"],
                        second["replay"]["source_update_contract"],
                    )
                    self.assertIn(
                        "archived rc12 full-task numerical method",
                        (root / name / "report.txt").read_text(),
                    )
        self.assertEqual(
            before, {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in before}
        )
        self.assert_reset()

    def test_cross_platform_roundoff_reconstructs_the_archived_experiment(self):
        from homological_observability.tasks import infer_history

        bright = self.c["weights"]["values"]["bright"]
        self.assertEqual(math.nextafter(bright, 1), 0.9)
        for replacement, accepted in ((0.9, True), (bright + 1e-12, False)):

            def recompute(q, *args, **kwargs):
                doc = infer_history(q, *args, **kwargs)
                if q == self.b:
                    doc["result"]["mixture"]["conditioned_weights"]["values"][
                        "bright"
                    ] = replacement
                return doc

            for name in ("C", "onboard-C"):
                with (
                    self.subTest(archive=name, weight=replacement),
                    TemporaryDirectory() as tmp,
                    patch(
                        "homological_observability.tasks.infer_history",
                        side_effect=recompute,
                    ),
                ):
                    source = self.fixtures / name
                    out = Path(tmp) / "replayed"
                    if not accepted:
                        with self.assertRaisesRegex(
                            ValueError, "inherited prior differs"
                        ):
                            replay_run(source, out)
                    else:
                        first = replay_run(source, out)
                        posterior = (
                            first if name == "C" else first["result"]["posterior"]
                        )
                        self.assertEqual(
                            posterior["request_sha256"], self.original["request_sha256"]
                        )
                        self.assertEqual(posterior["request"], self.c)
                        self.assertEqual(
                            first["replay"]["solver_diagnostic_changes"][
                                f"source_update.{_sha256(self.b)}.values"
                            ]["maximum_absolute_difference"],
                            abs(replacement - bright),
                        )
                        self.assertTrue(first["replay"]["same_scientific_result"])
                        self.assertEqual(
                            replay_run(out, Path(tmp) / "again")["replay"][
                                "assessment"
                            ],
                            "identical",
                        )
                    self.assert_reset()

    def test_fresh_inputs_and_current_weights_keep_the_current_contract(self):
        table = json.loads((self.fixtures / "onboard-C/request.json").read_bytes())
        direct = run_onboard(table)
        self.assertEqual(direct["status"], "COMPLETE")
        self.assertIn("definition", direct["result"]["posterior_request"]["weights"])
        with self.assertRaisesRegex(ValueError, "inherited source proof changed"):
            ho.infer_history(self.c)
        numeric = deepcopy(self.b)
        numeric["weights"] = ho.infer_history(self.b)["result"]["mixture"][
            "conditioned_weights"
        ]
        result = run_onboard(dict(table, mechanism=numeric))
        self.assertEqual(
            result["result"]["source_evidence"]["reason"],
            "derived_numeric_not_transfer_qualified",
        )
        spoof = deepcopy(self.b)
        spoof["source_update_contract"] = {
            "method": "rc12_full_task_numeric_source_update_v1"
        }
        with self.assertRaises(ValueError):
            ho.infer_history(spoof)
        # Even a private scope cannot turn a current point into an old prior update.
        token = historical_source_updates.set({_sha256(numeric): None})
        try:
            with self.assertRaisesRegex(
                ValueError, "derived_numeric_not_transfer_qualified"
            ):
                inherit_record_knowledge(numeric, {})
        finally:
            historical_source_updates.reset(token)
        self.assert_reset()

    def test_invalid_archives_and_changed_inherited_values_fail_and_reset(self):
        controls = []
        outer = deepcopy(self.original)
        outer["request_sha256"] = "0" * 64
        controls.append(("outer", outer, "different tasks"))
        source = deepcopy(self.original)
        source["request"]["weights"]["inheritance"]["source_request_sha256"] = "0" * 64
        self.bind(source, source["request"])
        controls.append(("source", source, "source-update binding"))
        values = deepcopy(self.original)
        values["request"]["weights"]["values"]["dim"] = math.nextafter(
            values["request"]["weights"]["values"]["dim"], 1
        )
        self.bind(values, values["request"])
        controls.append(("values", values, "inherited prior differs"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, doc, message in controls:
                with self.subTest(name=name):
                    self.rewrite(root / name, doc)
                    with self.assertRaisesRegex(ValueError, message):
                        replay_run(root / name, root / (name + "-replayed"))
                    self.assert_reset()
            self.rewrite(root / "bad-checksum", self.original)
            (root / "bad-checksum/report.txt").write_text("changed")
            with self.assertRaisesRegex(ValueError, "saved checksums"):
                replay_run(root / "bad-checksum", root / "bad-checksum-replay")
            self.rewrite(root / "no-checksum", self.original)
            (root / "no-checksum/checksums.json").unlink()
            with self.assertRaisesRegex(ValueError, "requires saved checksums"):
                replay_run(root / "no-checksum", root / "no-checksum-replay")
        self.assert_reset()

    def test_method_producer_and_scope_labels_cannot_expand_replay(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = replay_run(self.fixtures / "C", root / "first")
            variants = {
                "method": ("method", "legacy"),
                "producer": ("producer_code_sha256", "0" * 64),
                "extra-source": (
                    "source_request_sha256",
                    sorted([_sha256(self.b), "0" * 64]),
                ),
                "missing-source": ("source_request_sha256", []),
            }
            for name, (key, value) in variants.items():
                with self.subTest(name=name):
                    changed = deepcopy(first)
                    changed["replay"]["source_update_contract"][key] = value
                    self.rewrite(root / name, changed)
                    with self.assertRaisesRegex(ValueError, "scope or method changed"):
                        replay_run(root / name, root / (name + "-replay"))
            unknown = deepcopy(self.original)
            unknown["producer"]["code_sha256"] = "0" * 64
            self.rewrite(root / "unknown-producer", unknown)
            with self.assertRaisesRegex(
                ValueError, "exact_source_weights_not_representable"
            ):
                replay_run(root / "unknown-producer", root / "unknown-producer-replay")
        self.assert_reset()

    def test_onboard_requires_the_complete_named_source_bridge(self):
        base = json.loads((self.fixtures / "onboard-C/result.json").read_bytes())
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for case in ("digest", "source", "acquisition", "child", "producer"):
                with self.subTest(case=case):
                    doc = deepcopy(base)
                    child = doc["result"]["posterior"]
                    request = doc["result"]["posterior_request"]
                    if case == "digest":
                        child["request_sha256"] = "0" * 64
                    elif case == "source":
                        request["weights"]["inheritance"]["source_request"]["query"][
                            "false_positive"
                        ] = 3
                    elif case == "acquisition":
                        request["acquisition"]["parent_request_sha256"] = "0" * 64
                    elif case == "child":
                        child["request"]["query"]["false_positive"] = 3
                    else:
                        child["producer"]["code_sha256"] = "0" * 64
                    self.rewrite(root / case, doc)
                    with self.assertRaisesRegex(ValueError, "onboard bridge"):
                        replay_run(root / case, root / (case + "-replay"))
        self.assert_reset()

    def test_current_qualifications_and_new_proofs_are_outside_legacy_scope(self):
        proof = deepcopy(self.original)
        proof["request"]["weights"]["inheritance"]["relation"]["proof"] = {
            "method": "new-proof"
        }
        scope, marker = _rc12_source_update_scope(
            proof, proof["request"], "marked-posterior", checksums_present=True
        )
        self.assertEqual(scope, {})
        self.assertIsNone(marker)
        current = deepcopy(self.original)
        entry = current["request"]["weights"]["inheritance"]
        source = entry["source_request"]
        source["weights"] = ho.infer_history(source)["result"]["mixture"][
            "conditioned_weights"
        ]
        entry["source_request_sha256"] = _sha256(source)
        self.bind(current, current["request"])
        scope, marker = _rc12_source_update_scope(
            current, current["request"], "marked-posterior", checksums_present=True
        )
        self.assertEqual(scope, {})
        self.assertIsNone(marker)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.rewrite(root / "current", current)
            with self.assertRaisesRegex(ValueError, "original qualification"):
                replay_run(root / "current", root / "replay")
        self.assert_reset()


if __name__ == "__main__":
    unittest.main()
