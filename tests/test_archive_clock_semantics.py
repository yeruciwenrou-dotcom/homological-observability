"""Archived clocks and enclosure diagnostics retain their scientific meaning."""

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


def current_enclosures():
    from homological_observability import infer_history
    from homological_observability.onboarding import run_onboard

    path = Path(__file__).parent / "fixtures/revision/named-clock.json"
    request = read_authored(path.read_bytes())
    yield "posterior", infer_history(request)
    mechanism = {k: v for k, v in request.items() if k != "record"}
    yield (
        "onboard",
        run_onboard(
            {
                "schema_version": 1,
                "goal": "physical_count",
                "source": "Calibrated clock measurements",
                "units": {"time": "s"},
                "mapping": {"time": "t", "symbol": "y"},
                "rows": [{"t": "1/4", "y": "x"}, {"t": "9/10", "y": "x"}],
                "mechanism": mechanism,
            }
        ),
    )


class ArchiveClockSemantics(unittest.TestCase):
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

    def test_enclosure_step_count_is_a_diagnostic_with_scientific_controls(self):
        for name, old in current_enclosures():
            with self.subTest(archive=name):
                new = deepcopy(old)
                path = "result" if name == "posterior" else "result.posterior.result"

                def payload(doc):
                    return (
                        doc["result"]
                        if name == "posterior"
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
                atom = max(b["pmf"], key=lambda row: row["probability"])
                atom["probability"] = math.nextafter(atom["probability"], 0)
                report = _compare_science(old, new)
                self.assertFalse(report["within_combined_certificates"])
                self.assertFalse(report["same_scientific_result"])

    def test_enclosure_certificates_compare_exactly_at_contact(self):
        delta = 2.0**-44
        radius = delta / 2
        for name, base in current_enclosures():
            for bound, compatible in (
                (math.nextafter(radius, 0), False),
                (radius, True),
                (math.nextafter(radius, math.inf), True),
            ):
                with self.subTest(archive=name, bound=bound):
                    pair = [deepcopy(base), deepcopy(base)]
                    for doc, shift in zip(pair, (0.0, delta)):
                        result = doc["result"]
                        if name == "onboard":
                            result = result["posterior"]["result"]
                        result["pmf"] = [
                            {"value": 0, "probability": 0.75 + shift},
                            {"value": 1, "probability": 0.25 - shift},
                        ]
                        result["total_variation_upper"] = bound
                    report = _compare_science(*pair)
                    self.assertEqual(report["within_combined_certificates"], compatible)
                    self.assertEqual(report["same_scientific_result"], compatible)

    def test_current_table_replays_from_its_own_exact_clock(self):
        from homological_observability._artifacts import write_task_archive
        from homological_observability.onboarding import render_onboard

        document = dict(current_enclosures())["onboard"]
        with TemporaryDirectory() as tmp:
            run = Path(tmp) / "original"
            write_task_archive(
                run, document["request"], document, render_onboard(document)
            )
            before = {p.name: p.read_bytes() for p in run.iterdir()}
            for dest in ("first", "second"):
                reread = replay_run(run, Path(tmp) / dest)
                self.assertTrue(reread["replay"]["same_scientific_result"])
                self.assertEqual(reread["replay"]["action_changes"], [])
                run = Path(tmp) / dest
            self.assertEqual(
                before,
                {p.name: p.read_bytes() for p in (Path(tmp) / "original").iterdir()},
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
