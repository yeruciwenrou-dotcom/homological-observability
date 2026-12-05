"""Scientific replay from released archives and current evidence-bound requests."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from homological_observability import RecordStudy, verify_current_weights
from homological_observability._artifacts import write_task_archive
from homological_observability.record_io import render_record_result
from homological_observability.replay import replay_run

FIXTURES = Path(__file__).parent / "fixtures"


class ScientificReplayTests(unittest.TestCase):
    def test_released_archives_without_checksum_manifest(self):
        for case in ("triangle", "compare"):
            source = FIXTURES / "released_2_2_0" / case
            with self.subTest(case=case), TemporaryDirectory() as tmp:
                files = {p.name: p.read_bytes() for p in source.iterdir()}
                self.assertEqual(
                    set(files), {"request.json", "result.json", "report.txt"}
                )
                self.assertEqual(
                    json.loads(files["result.json"])["software"]["version"], "2.2.0"
                )
                result = replay_run(source, Path(tmp) / "new")["replay"]
                self.assertFalse(result["archived_checksums_present"])
                self.assertTrue(result["same_scientific_result"])
                self.assertEqual(result["action_changes"], [])
                self.assertIn(
                    result["assessment"],
                    {"identical", "consistent_with_comparison_tolerances"},
                )
                self.assertEqual(
                    files, {p.name: p.read_bytes() for p in source.iterdir()}
                )

    def test_qualified_transfer_replays_twice_and_detects_corruption(self):
        source = json.loads((FIXTURES / "current-weights.json").read_bytes())[
            "mechanism"
        ]
        study = RecordStudy.from_request(verify_current_weights(source))
        result = study.next_experiment("B", [{"name": "frame", "times": [1]}])
        with TemporaryDirectory() as tmp:
            original = Path(tmp) / "original"
            write_task_archive(
                original, result["request"], result, render_record_result(result)
            )
            previous = original
            for name in ("first", "second"):
                output = Path(tmp) / name
                replayed = replay_run(previous, output)
                self.assertEqual(replayed["replay"]["assessment"], "identical")
                self.assertEqual(
                    replayed["result"]["protocols"], result["result"]["protocols"]
                )
                previous = output
            (original / "report.txt").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksums"):
                replay_run(original, Path(tmp) / "changed")

    def test_altered_archived_decision_is_reported(self):
        from homological_observability import infer_history
        from homological_observability.record_io import recording_example

        document = infer_history(recording_example("posterior", "noisy-double-dot"))
        archived = deepcopy(document)
        decision = archived["result"]["mixture"]["decision"]
        decision["action"] = not decision["action"]
        with TemporaryDirectory() as tmp:
            original = Path(tmp) / "original"
            write_task_archive(
                original, archived["request"], archived, render_record_result(archived)
            )
            result = replay_run(original, Path(tmp) / "replayed")["replay"]
            self.assertFalse(result["same_scientific_result"])
            self.assertTrue(
                any(c["path"].endswith(".action") for c in result["action_changes"])
            )
