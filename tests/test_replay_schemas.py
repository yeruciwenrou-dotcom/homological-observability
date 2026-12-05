"""Read the ordinary and replayed CLI archives through the installed v1 schemas."""

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jsonschema import Draft202012Validator

import homological_observability as ho
from homological_observability.cli import main
from homological_observability.record_io import recording_example
from homological_observability.replay import render_replay


class ReplaySchemaTests(unittest.TestCase):
    def test_three_public_loaders_read_originals_and_replays(self):
        target = Path(__file__).resolve().parents[1] / "examples" / "dfr_target.json"
        protocol = recording_example("compare-protocols", "triangle")
        protocol["source"]["trajectories"] = 2
        cases = [
            ("target", json.loads(target.read_bytes()), ho.load_target_task_schema),
            (
                "posterior",
                recording_example("posterior", "triangle"),
                ho.load_posterior_schema,
            ),
            ("compare-protocols", protocol, ho.load_protocol_comparison_schema),
        ]
        for command, request, loader in cases:
            with self.subTest(command=command), tempfile.TemporaryDirectory() as work:
                folder = Path(work)
                request_path = folder / "input.json"
                request_path.write_text(json.dumps(request))
                original, replayed = folder / "original", folder / "replayed"
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(
                        main(
                            [command, str(request_path), "--output-dir", str(original)]
                        ),
                        0,
                    )
                    self.assertEqual(
                        main(["replay", str(original), "--output-dir", str(replayed)]),
                        0,
                    )
                before = json.loads((original / "result.json").read_bytes())
                after = json.loads((replayed / "result.json").read_bytes())
                schema = loader()
                Draft202012Validator.check_schema(schema)
                validator = Draft202012Validator(schema)
                validator.validate(before)
                validator.validate(after)
                self.assertNotIn("replay", before)
                self.assertTrue(after["replay"]["same_scientific_result"])
                self.assertEqual(after["result"], before["result"])
                self.assertEqual(after["request_sha256"], before["request_sha256"])

                older = copy.deepcopy(after)
                del older["replay"]["run_provenance_changes"]
                validator.validate(older)

                for path, invalid in (
                    (("replaay",), {}),
                    (("replay", "assesment"), "identical"),
                    (("replay", "same_scientific_result"), "true"),
                    (
                        ("replay", "numeric_comparison", "maximum_absolute_difference"),
                        -1,
                    ),
                    (("replay", "original_files_sha256", "request.json"), "bad hash"),
                    (("producer", "environment", "machine"), 7),
                ):
                    corrupt = copy.deepcopy(after)
                    section = corrupt
                    for key in path[:-1]:
                        section = section[key]
                    section[path[-1]] = invalid
                    with self.subTest(path=path):
                        self.assertFalse(validator.is_valid(corrupt))

                if command == "target":
                    self.assertNotIn("producer", before)
                    incomplete = {
                        key: value for key, value in after.items() if key != "producer"
                    }
                    self.assertFalse(validator.is_valid(incomplete))
                    report = (replayed / "report.txt").read_text()
                    self.assertIn("Producer details first recorded at archive.", report)
                    self.assertNotIn("Run provenance changed", report)
                    changed = after["replay"]["run_provenance_changes"]["archive"]
                    changed["archived"]["software"]["version"] = "older"
                    self.assertIn(
                        "Run provenance changed at archive.", render_replay(after)
                    )

    def test_standalone_schemas_share_the_replay_contract(self):
        posterior = ho.load_posterior_schema()["properties"]
        for loader in (ho.load_protocol_comparison_schema, ho.load_target_task_schema):
            with self.subTest(loader=loader.__name__):
                fields = loader()["properties"]
                for name in ("software", "producer", "request_sha256", "replay"):
                    self.assertEqual(fields[name], posterior[name])
