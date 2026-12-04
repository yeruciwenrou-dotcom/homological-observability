"""Affine support witnesses and the complete exact-clock reporting workflow."""

import copy
import io
import itertools
import json
import math
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from homological_observability import infer_target_posterior, run_critical_request
from homological_observability.cli import main
from homological_observability.critical_recovery import critical_example
from homological_observability.record_io import render_record_result


class AffineWitnessTests(unittest.TestCase):
    def test_witnesses_name_supported_affine_targets_and_preserve_comparison(self):
        for mixed, operation in itertools.product(
            (False, True), ("compare_given_counts", "average")
        ):
            request = critical_example("two-opportunities")
            request["operation"] = operation
            if operation == "average":
                request.pop("counts")
            if mixed:
                group = {"free_rank": 1, "finite_moduli": [4]}
                request.update(group=group)
                request["target"] = {"codomain": group, "matrix": [[1, 0], [0, 1]]}
                request["readouts"]["parity"]["matrix"] = [[0, 1]]
                for mark in request["opportunities"][0]["law"]:
                    mark["mark"] = mark["mark"] * 2
            request["target_shift"] = [0, 0] if mixed else [0]
            baseline = run_critical_request(request)["result"]
            shifts = ([0, 0], [-1, 3], [2, -5]) if mixed else ([0], [1], [-5])
            for shift in shifts:
                with self.subTest(mixed=mixed, operation=operation, shift=shift):
                    shifted = run_critical_request(dict(request, target_shift=shift))
                    self.assertEqual(shifted["status"], "COMPLETE")
                    result = shifted["result"]
                    row = copy.deepcopy(result["schemes"]["parity"])
                    witness = row.pop("positive_support_collision")
                    # Enumerate the original 0/1 opportunities independently.
                    support = set()
                    histories = itertools.product((0, 1), repeat=witness["counts"][0])
                    for history in histories:
                        total = sum(history)
                        if total % 2 != witness["readout"][0]:
                            continue
                        target = (
                            (total + shift[0], (total + shift[1]) % 4)
                            if mixed
                            else ((total + shift[0]) % 4,)
                        )
                        support.add(target)
                    first, second = map(tuple, witness["targets"])
                    self.assertNotEqual(first, second)
                    self.assertIn(first, support)
                    self.assertIn(second, support)
                    unshifted = copy.deepcopy(baseline["schemes"]["parity"])
                    unshifted.pop("positive_support_collision")
                    self.assertEqual(row, unshifted)
                    self.assertEqual(
                        result["readout_comparison"], baseline["readout_comparison"]
                    )


class EnclosedClockReportTests(unittest.TestCase):
    @staticmethod
    def direct_request():
        return {
            "schema_version": 3,
            "source": "Independent Poisson clock with exact rational observation times",
            "time_unit": "s",
            "initial": "uniform",
            "target": "ticks",
            "model": {"channels": [[0, 0, 0.1, 1]], "endpoint_potential": [0]},
            "record": {"times": ["1/10", "1/3"], "state_masks": [[1], [1]]},
            "numerics": {"mode": "enclosure", "grid_size": 15, "tolerance": 1e-4},
        }

    @staticmethod
    def named_request():
        return {
            "schema_version": 2,
            "source": "Known one-channel Poisson clock",
            "time_unit": "s",
            "model": {
                "states": ["s"],
                "channels": [{"id": "tick", "from": "s", "to": "s"}],
            },
            "initial": {"s": 1},
            "emissions": {"s": {"x": 1}},
            "target": {"name": "ticks", "increments": {"tick": 1}},
            "query": {"kind": "integer"},
            "candidates": [{"name": "known", "rates": {"tick": 0.1}}],
            "record": {"times": ["0.25", "0.9"], "symbols": ["x", "x"]},
            "certification": {"method": "enclosure", "budget_seconds": 30},
        }

    def test_poisson_oracle_and_exact_time_text(self):
        doc = infer_target_posterior(self.direct_request())
        self.assertEqual(doc["status"], "COMPLETE")
        result = doc["result"]
        zero = next(row["probability"] for row in result["pmf"] if row["value"] == 0)
        self.assertLess(abs(zero - math.exp(-0.1 / 3)), result["total_variation_upper"])
        self.assertIn("Record through 1/3 s.", render_record_result(doc))

    def test_text_json_archives_and_replay_for_all_three_entries(self):
        mechanism = self.named_request()
        mechanism.pop("record")
        mechanism["candidates"][0]["rates"]["tick"] = 1000
        onboard = {
            "schema_version": 1,
            "source": "Measured rows in milliseconds",
            "goal": "physical_count",
            "mapping": {"time": "t", "symbol": "y"},
            "units": {"time": "ms"},
            "preparation_origin": 0,
            "rows": [{"t": time, "y": "x"} for time in (0.1, 0.2, 0.3)],
            "mechanism": mechanism,
        }
        for label, command, request in (
            ("direct", "posterior", self.direct_request()),
            ("named", "posterior", self.named_request()),
            ("onboard", "onboard", onboard),
        ):
            for fmt in ("text", "json"):
                with (
                    self.subTest(entry=label, format=fmt),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    folder = Path(tmp)
                    path = folder / "input.json"
                    path.write_text(json.dumps(request), encoding="utf-8")
                    archive, replay = folder / "archive", folder / "replay"
                    printed = io.StringIO()
                    with redirect_stdout(printed):
                        code = main(
                            [
                                command,
                                str(path),
                                "--format",
                                fmt,
                                "--output-dir",
                                str(archive),
                            ]
                        )
                    self.assertEqual(code, 0)
                    for name in (
                        "request.json",
                        "result.json",
                        "report.txt",
                        "checksums.json",
                    ):
                        self.assertTrue((archive / name).is_file(), name)
                    saved = json.loads((archive / "result.json").read_bytes())
                    self.assertEqual(saved["status"], "COMPLETE")
                    if fmt == "json":
                        self.assertEqual(json.loads(printed.getvalue()), saved)
                    else:
                        self.assertIn("COMPLETE", printed.getvalue())
                    original_bytes = {p.name: p.read_bytes() for p in archive.iterdir()}
                    with redirect_stdout(io.StringIO()):
                        code = main(
                            [
                                "replay",
                                str(archive),
                                "--output-dir",
                                str(replay),
                                "--format",
                                "json",
                            ]
                        )
                    self.assertEqual(code, 0)
                    replayed = json.loads((replay / "result.json").read_bytes())
                    self.assertTrue(replayed["replay"]["same_scientific_result"])
                    self.assertEqual(
                        original_bytes,
                        {p.name: p.read_bytes() for p in archive.iterdir()},
                    )
