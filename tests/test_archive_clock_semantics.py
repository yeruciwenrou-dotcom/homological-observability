"""Executable result excerpts and sealed historical clocks keep their physical ordering."""

import hashlib
import json
import math
import unittest
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from homological_observability._artifacts import target_json
from homological_observability._clock_io import read_authored
from homological_observability.record_io import (
    load_record_request,
    write_record_request,
)
from homological_observability.replay import _compare_science, replay_run


class ArchiveClockSemantics(unittest.TestCase):
    def test_historical_tables_compare_optional_records_and_preparation_origins(self):
        root = Path(__file__).parent / "fixtures" / "rc8_onboard_tables"
        hashes = {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*")
            if p.is_file()
        }
        with TemporaryDirectory() as tmp:
            for source in sorted(p for p in root.iterdir() if p.is_dir()):
                with self.subTest(table=source.name):
                    old = json.loads((source / "result.json").read_bytes())
                    new = replay_run(source, Path(tmp) / source.name)
                    same = source.name != "fraction_only"
                    self.assertEqual(new["replay"]["same_scientific_result"], same)
                    if same:
                        self.assertIn(
                            new["replay"]["assessment"],
                            ("identical", "consistent_with_comparison_tolerances"),
                        )
                        self.assertFalse(new["replay"]["action_changes"])
                        if "posterior" in old["result"]:
                            a, b = (d["result"]["posterior"] for d in (old, new))
                            self.assertEqual(a["status"], b["status"])
                            self.assertEqual(a["schema_name"], b["schema_name"])
                            if "map_candidate" in a["result"]:
                                self.assertEqual(
                                    a["result"]["map_candidate"],
                                    b["result"]["map_candidate"],
                                )
                                self.assertTrue(
                                    new["replay"]["within_combined_certificates"]
                                )
                            self.assertEqual(a["qualification"], b["qualification"])
                        repeated = replay_run(
                            Path(tmp) / source.name,
                            Path(tmp) / (source.name + "-again"),
                        )
                        self.assertEqual(repeated["replay"]["assessment"], "identical")
                    if source.name == "centered":
                        self.assertEqual(
                            old["result"]["posterior"]["request_sha256"],
                            new["result"]["posterior"]["request_sha256"],
                        )
                        corrupt = deepcopy(old)
                        corrupt["result"]["posterior"]["certification"][
                            "numerical_request_sha256"
                        ] = "0" * 64
                        with self.assertRaisesRegex(ValueError, "numerical request"):
                            _compare_science(corrupt, new)
                    if source.name == "position_only":
                        for field, value in (("origin", "0"), ("unit", "ms")):
                            altered = deepcopy(new)
                            altered["result"]["record_clock"][field] = value
                            self.assertFalse(
                                _compare_science(old, altered)["same_scientific_result"]
                            )
                        altered = deepcopy(old)
                        altered["result"]["measured_displacement"]["value"] = 9
                        self.assertFalse(
                            _compare_science(altered, new)["same_scientific_result"]
                        )
                        altered = deepcopy(old)
                        altered["request_sha256"] = "0" * 64
                        with self.assertRaisesRegex(ValueError, "onboard request"):
                            _compare_science(altered, new)
        self.assertEqual(
            hashes,
            {
                str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob("*")
                if p.is_file()
            },
        )

    def test_runnable_subdocuments_preserve_binary_clock_in_result_json(self):
        gate = math.nextafter(1700000000.0, math.inf)
        request = {
            "schema_version": 2,
            "record": {"times": [gate]},
            "candidates": [{"segments": [{"start": gate, "rates": {"a": 0.1}}]}],
        }
        child = {
            "schema_name": "homological-observability.marked-posterior",
            "request": request,
        }
        parent = {
            "schema_name": "homological-observability.onboard",
            "request": {"schema_version": 1, "mechanism": request},
            "result": {"posterior_request": request, "posterior": child},
        }
        doc = json.loads(target_json(parent), parse_float=Decimal)
        for q in [
            doc["request"]["mechanism"],
            doc["result"]["posterior_request"],
            doc["result"]["posterior"]["request"],
        ]:
            self.assertEqual(Fraction(q["record"]["times"][0]), Fraction(gate))
            self.assertEqual(
                Fraction(q["candidates"][0]["segments"][0]["start"]), Fraction(gate)
            )
            self.assertEqual(
                q["candidates"][0]["segments"][0]["rates"]["a"], Decimal("0.1")
            )
        self.assertEqual(json.loads(target_json(parent)), parent)

    def test_historical_enclosure_reopens_and_preserves_source(self):
        source = Path(__file__).parent / "fixtures" / "rc8_enclosure"

        def hashes():
            return {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in source.iterdir()
            }

        before = hashes()
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "restored"
            first = replay_run(source, out)
            self.assertTrue(first["replay"]["same_scientific_result"])
            self.assertNotEqual(
                first["replay"]["request_migration"]["original_request_sha256"],
                first["request_sha256"],
            )
            self.assertAlmostEqual(
                first["result"]["map_probability"], 0.9801986607028373
            )
            times = read_authored((out / "request.json").read_bytes())["record"][
                "times"
            ]
            self.assertEqual(Fraction(times[0]), Fraction(1, 10))
            self.assertTrue(
                replay_run(out, Path(tmp) / "again")["replay"]["same_scientific_result"]
            )
        self.assertEqual(before, hashes())

    def test_enclosure_step_count_is_a_diagnostic_with_scientific_controls(self):
        fixtures = Path(__file__).parent / "fixtures"
        for name in ("rc8_enclosure", "rc8_onboard_rational"):
            with self.subTest(archive=name):
                with TemporaryDirectory() as tmp:
                    # Compare two equivalent, current-format envelopes.
                    old = replay_run(fixtures / name, Path(tmp) / "first")
                new = deepcopy(old)
                path = (
                    "result" if name == "rc8_enclosure" else "result.posterior.result"
                )

                def payload(doc):
                    return (
                        doc["result"]
                        if name == "rc8_enclosure"
                        else doc["result"]["posterior"]["result"]
                    )

                r = payload(new)
                r["BDF_steps"] += 1
                report = _compare_science(old, new)
                self.assertTrue(report["same_scientific_result"])
                self.assertFalse(report["exact_result_equal"])
                self.assertTrue(report["within_combined_certificates"])
                self.assertEqual(
                    report["assessment"], "consistent_with_comparison_tolerances"
                )
                self.assertEqual(
                    report["solver_diagnostic_changes"][path + ".BDF_steps"],
                    {"count": 1, "maximum_absolute_difference": 1},
                )
                for key, value in (
                    ("BDF_steps", -1),
                    ("BDF_steps", 1.5),
                    ("map_candidate", r["map_candidate"] + 1),
                    ("confidence_threshold_met", not r["confidence_threshold_met"]),
                ):
                    changed = deepcopy(new)
                    payload(changed)[key] = value
                    self.assertFalse(
                        _compare_science(old, changed)["same_scientific_result"]
                    )
                bad_mass = deepcopy(new)
                payload(bad_mass)["pmf"][0]["probability"] = -1e-18
                self.assertEqual(
                    _compare_science(old, bad_mass)["assessment"],
                    "current_probability_invalid",
                )
                # A small PMF change which violates a pair of zero-width bounds.
                a, b = payload(old), payload(new)
                a["total_variation_upper"] = b["total_variation_upper"] = 0
                atom = b["pmf"][0]
                atom["probability"] = math.nextafter(atom["probability"], 0)
                report = _compare_science(old, new)
                self.assertFalse(report["within_combined_certificates"])
                self.assertFalse(report["same_scientific_result"])

    def test_enclosure_certificates_compare_exactly_at_contact(self):
        root = Path(__file__).parent / "fixtures"
        delta = 2.0**-44
        radius = delta / 2
        for name in ("rc8_enclosure", "rc8_onboard_rational"):
            base = json.loads((root / name / "result.json").read_bytes())
            for bound, compatible in (
                (math.nextafter(radius, 0), False),
                (radius, True),
                (math.nextafter(radius, math.inf), True),
            ):
                with self.subTest(archive=name, bound=bound):
                    pair = [deepcopy(base), deepcopy(base)]
                    for doc, shift in zip(pair, (0.0, delta)):
                        result = doc["result"]
                        if name == "rc8_onboard_rational":
                            result = result["posterior"]["result"]
                        result["pmf"] = [
                            {"value": 0, "probability": 0.75 + shift},
                            {"value": 1, "probability": 0.25 - shift},
                        ]
                        result["total_variation_upper"] = bound
                    report = _compare_science(*pair)
                    self.assertEqual(report["within_combined_certificates"], compatible)
                    self.assertEqual(report["same_scientific_result"], compatible)

    def test_old_named_mask_and_rate_selection_keep_the_same_experiment(self):
        source = Path(__file__).parent / "fixtures" / "rc8_named_switch"
        old = json.loads((source / "result.json").read_bytes())
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "projection"
            doc = replay_run(source, out)
            self.assertTrue(doc["replay"]["same_scientific_result"])
            receipt = doc["replay"]["request_migration"]
            self.assertEqual(receipt["original_named_request"], old["request"])
            self.assertEqual(
                receipt["original_numerical_request_sha256"],
                old["certification"]["numerical_request_sha256"],
            )
            self.assertEqual(doc["request"]["schema_version"], 3)
            self.assertEqual(
                Fraction(doc["request"]["record"]["times"][-1]), Fraction(3, 10)
            )
            self.assertTrue(
                replay_run(out, Path(tmp) / "again")["replay"]["same_scientific_result"]
            )

    def test_nested_replay_compares_physical_clocks_and_detects_changed_experiment(
        self,
    ):
        root = Path(__file__).parent / "fixtures"
        with TemporaryDirectory() as tmp:
            for name, same in (("rational", True), ("changed", False)):
                with self.subTest(name=name):
                    source = root / ("rc8_onboard_" + name)
                    doc = replay_run(source, Path(tmp) / name)
                    report = doc["replay"]
                    self.assertEqual(report["same_scientific_result"], same)
                    self.assertEqual(bool(report["action_changes"]), not same)
                    if same:
                        self.assertTrue(report["within_combined_certificates"])
                        self.assertAlmostEqual(
                            doc["result"]["posterior"]["result"]["map_probability"],
                            0.980198657920738,
                            places=13,
                        )
                        old = json.loads((source / "result.json").read_bytes())
                        old["result"]["posterior"]["request_sha256"] = "0" * 64
                        with self.assertRaisesRegex(ValueError, "nested posterior"):
                            _compare_science(old, doc)
                    else:
                        self.assertEqual(
                            doc["result"]["posterior"]["result"]["models"][0][
                                "decision"
                            ]["event_probability"],
                            0,
                        )
                    self.assertTrue(
                        replay_run(Path(tmp) / name, Path(tmp) / (name + "-again"))[
                            "replay"
                        ]["same_scientific_result"]
                    )

    def test_editable_request_writer_preserves_snapshot_and_rate_gate(self):
        gate = math.nextafter(1700000000.0, math.inf)
        q = {
            "schema_version": 2,
            "record": {"times": [0, Fraction(1, 10)]},
            "weights": {"source_record": {"times": [gate]}},
            "candidates": [{"segments": [{"start": gate}]}],
            "query": {"kind": "nonzero"},
        }
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "new-loss.json"
            write_record_request(path, q)
            draft = load_record_request(path)
            draft["query"]["false_positive"] = 3
            write_record_request(path, draft)
            reopened = load_record_request(path)
            self.assertEqual(reopened, draft)
            self.assertEqual(Fraction(reopened["record"]["times"][1]), Fraction(1, 10))
            raw = json.loads(path.read_bytes(), parse_float=Decimal)
            self.assertEqual(
                raw["weights"]["source_record"]["times"][0], Decimal.from_float(gate)
            )
            self.assertEqual(
                raw["candidates"][0]["segments"][0]["start"], Decimal.from_float(gate)
            )
