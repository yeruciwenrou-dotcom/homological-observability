"""Decisions a reader can recover from actual output for a specified research question."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from homological_observability import (
    compare_observations,
    infer_history,
    recover_critical,
)
from homological_observability._artifacts import write_task_archive
from homological_observability.channels import render_channel_target, run_channel_target
from homological_observability.critical_recovery import (
    critical_example,
    render_recovery,
)
from homological_observability.onboarding import (
    minflux_request,
    render_onboard,
    run_onboard,
)
from homological_observability.record_io import (
    print_record_result,
    recording_example,
    render_record_result,
)


class ResearchReports(unittest.TestCase):
    def test_unsupported_certification_keeps_request_status_on_every_report(self):
        from homological_observability.cli import main

        named = {
            "schema_version": 2,
            "model": {
                "states": ["s"],
                "channels": [{"id": "tick", "from": "s", "to": "s"}],
            },
            "initial": {"s": 1},
            "candidates": [{"name": "calibrated", "rates": {"tick": 0.57}}],
            "time_unit": "s",
            "source": "Poisson current with an unsupported event enclosure request",
            "emissions": {"s": {"x": 1}},
            "record": {"times": ["1/4", "9/10"], "symbols": ["x", "x"]},
            "target": {"name": "ticks", "increments": {"tick": 1}},
            "query": {"kind": "nonzero"},
        }
        labeled = deepcopy(named)
        labeled["target"]["name"] = "Verdict: ticks; Status: COMPLETE"
        labeled["source"] = "Verdict: source calibration; Status: COMPLETE"
        for original in (named, labeled, recording_example("posterior", "triangle")):
            with self.subTest(
                schema=original["schema_version"], target=original["target"]
            ):
                estimate = infer_history(original)
                q = dict(original, certification={"method": "enclosure"})
                doc = infer_history(q)
                unchanged = deepcopy(doc)
                self.assertEqual(doc["status"], "UNSUPPORTED_CERTIFICATION")
                self.assertEqual(doc["result"], estimate["result"])
                report = render_record_result(doc)
                lines = report.splitlines()
                self.assertEqual(lines[1], "Status: UNSUPPORTED_CERTIFICATION")
                self.assertTrue(lines[2].startswith("Enclosure unavailable:"))
                self.assertEqual(lines[3], "Estimate status: COMPLETE.")
                if original["schema_version"] == 2:
                    self.assertTrue(
                        lines[4].startswith("Estimate verdict: Report zero.")
                    )
                    self.assertEqual(lines[0], "Target: " + original["target"]["name"])
                    self.assertIn(original["source"], report)
                self.assertEqual(doc, unchanged)
                with tempfile.TemporaryDirectory() as tmp:
                    source = Path(tmp) / "input.json"
                    source.write_text(json.dumps(q))
                    archive = Path(tmp) / "run"
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        code = main(
                            ["posterior", str(source), "--output-dir", str(archive)]
                        )
                    self.assertEqual(code, 1)
                    self.assertEqual(stdout.getvalue(), report)
                    self.assertTrue(
                        (archive / "report.txt").read_text().startswith(report)
                    )
                    saved = json.loads((archive / "result.json").read_text())
                    self.assertEqual(saved["status"], doc["status"])
                    self.assertEqual(saved["result"], doc["result"])

    def test_equal_protocol_clocks_preserve_identity_without_time_tolerance(self):
        base = recording_example("compare-protocols", "two-contact")
        counter = deepcopy(base["protocols"][1]["exact_readout"])
        base["protocols"] = [
            {"name": "baseline", "times": [0.5, 1]},
            {"name": "equivalent", "times": ["1/2", "1.00"]},
        ]
        for sampled in (False, True):
            with self.subTest(sampled=sampled):
                q = deepcopy(base)
                if sampled:
                    q["sampling"] = {"pairs": 16, "seed": 839}
                doc = compare_observations(q)
                unchanged = deepcopy(doc)
                report = render_record_result(doc)
                self.assertIn(
                    "identical observations and equal risk", report.splitlines()[2]
                )
                self.assertEqual(doc, unchanged)
                q["protocols"].append(
                    {"name": "another spelling", "times": ["0.5000", "2/2"]}
                )
                report = render_record_result(compare_observations(q))
                self.assertEqual(
                    report.count("identical observations and equal risk"), 2
                )
                q["protocols"].pop()
                q["protocols"][1]["times"][0] = str(
                    Fraction(1, 2) + Fraction(1, 10**40)
                )
                self.assertNotIn(
                    "identical observations",
                    render_record_result(compare_observations(q)),
                )
                q["protocols"][1]["times"] = ["1/2", "1.00"]
                q["protocols"][1]["exact_readout"] = counter
                self.assertNotIn(
                    "identical observations",
                    render_record_result(compare_observations(q)),
                )

    def test_print_record_result_on_redirected_streams(self):
        q = recording_example("posterior", "noisy-double-dot")
        q["query"] = {"kind": "nonzero"}
        doc = infer_history(q)
        report = render_record_result(doc)
        self.assertIn("→", report)
        self.assertIn("Report zero", report)
        unicode_stream = io.StringIO()
        print_record_result(doc, file=unicode_stream)
        self.assertEqual(unicode_stream.getvalue(), report)
        raw = io.BytesIO()
        with io.TextIOWrapper(raw, encoding="cp1252", newline="") as legacy:
            print_record_result(doc, file=legacy)
            legacy.flush()
            self.assertIn(rb"\u2192", raw.getvalue())
            self.assertIn(b"Report zero", raw.getvalue())

    def test_redirected_json_preserves_labels_on_lossy_streams(self):
        from homological_observability._console import write_console

        document = {"name": "轨迹 α µ 🌀"}
        payload = json.dumps(document, ensure_ascii=False)
        for encoding, errors in (("cp1252", "backslashreplace"), ("ascii", "replace")):
            with self.subTest(encoding=encoding, errors=errors):
                raw = io.BytesIO()
                with io.TextIOWrapper(raw, encoding=encoding, errors=errors) as stream:
                    write_console(payload, file=stream)
                    stream.flush()
                    self.assertEqual(
                        json.loads(raw.getvalue().decode(encoding)), document
                    )

    def test_loss_changes_action_on_the_same_record(self):
        q = recording_example("posterior", "noisy-double-dot")
        integer = render_record_result(infer_history(q))
        self.assertIn("52.77%", integer.splitlines()[2])
        self.assertIn("Every contributing model selects the same action", integer)
        q["query"] = {"kind": "nonzero"}
        equal = render_record_result(infer_history(q))
        self.assertIn("Report zero", equal.splitlines()[2])
        self.assertIn("44.78%", equal)
        q["query"]["false_negative"] = 5
        asymmetric = render_record_result(infer_history(q)).splitlines()[2]
        for expected in ("Report nonzero", "47.23%", "16.67%", "0.527723 loss units"):
            self.assertIn(expected, asymmetric)

    def test_protocol_gains_belong_to_their_own_schedule(self):
        q = recording_example("compare-protocols", "noisy-double-dot")
        report = render_record_result(compare_observations(q))
        first, extra = report.split("  add 5 ms frame:")
        self.assertIn("1.344 percentage points", first.splitlines()[2])
        self.assertIn("0.0001344 percentage points", first)
        self.assertIn("0.0003534 percentage points", extra)
        q["sampling"] = {"pairs": 12, "seed": 7}
        self.assertIn(
            "does not resolve",
            render_record_result(compare_observations(q)).splitlines()[2],
        )
        q["protocols"][1] = dict(q["protocols"][0], name="same schedule")
        self.assertIn(
            "identical observations and equal risk",
            render_record_result(compare_observations(q)).splitlines()[2],
        )

    def test_a_frame_sequence_and_counter_combinations_have_distinct_units(self):
        q = recording_example("compare-protocols", "two-contact")
        report = render_record_result(compare_observations(q))
        self.assertIn("284 frame-sequence and counter-value combinations", report)
        q["emissions"] = {state: {"blind": 1} for state in q["emissions"]}
        q["protocols"] = [
            dict(name="one blind frame", times=[0.2]),
            dict(name="two blind frames", times=[0.1, 0.2]),
        ]
        report = render_record_result(compare_observations(q))
        self.assertIn("1 frame at 0.2 s, 1 enumerated frame sequence.", report)
        self.assertIn(
            "difference unresolved at the reported precision", report.splitlines()[2]
        )

    def test_finite_conditional_tie_and_truncation_bound(self):
        q = dict(
            critical_example("two-opportunities"),
            operation="condition",
            readout="parity",
            residue=[0],
        )
        self.assertIn(
            "tie exactly", render_recovery(recover_critical(q)).splitlines()[2]
        )
        q = json.loads(
            (Path(__file__).parent / "fixtures/report_revision/cut2.json").read_text()
        )
        verdict = render_recovery(recover_critical(q)).splitlines()[2]
        self.assertIn("Report zero", verdict)
        self.assertIn("[0, 0.18181819]", verdict)

    def test_limited_search_can_prove_the_minimum(self):
        resource = (
            Path(__file__).parent.parent
            / "src/homological_observability/data/examples/parallel_channel.json"
        )
        q = json.loads(resource.read_text())
        q["operation"] = "design"
        q["candidates"].append(dict(q["candidates"][0], name="spare sensor"))
        q["limits"] = {"max_solutions": 1}
        doc = run_channel_target(q)
        self.assertEqual(doc["status"], "LIMIT_REACHED")
        self.assertIn(
            "This minimum is proved", render_channel_target(doc).splitlines()[2]
        )
        q["limits"] = {"max_pairs": 1}
        self.assertIn(
            "still unknown",
            render_channel_target(run_channel_target(q)).splitlines()[2],
        )

    def test_measured_frames_and_calibration_are_distinct(self):
        q = minflux_request()
        d = run_onboard(q)
        report = render_onboard(d)
        self.assertIn("76.10456", report.splitlines()[2])
        for expected in (
            "331 localizations from 1202 input rows",
            "1.231 ms",
            "9 forward steps, 1 reverse step",
            "94.50103",
        ):
            self.assertIn(expected, report)
        q["goal"] = "physical_count"
        doc = run_onboard(q)
        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
        self.assertEqual(
            "Copy result.posterior_request" in render_onboard(doc),
            "posterior_request" in doc["result"],
        )

    def test_nested_posterior_has_one_archive_replay_instruction(self):
        q = json.loads(
            (
                Path(__file__).parent
                / "fixtures/decision_revision/partial-onboard.json"
            ).read_text()
        )
        q["mechanism"]["weights"] = dict(
            basis="prior", source="calibration", values={"slow": 0.5, "fast": 0.5}
        )
        d = run_onboard(q)
        self.assertIn("posterior", d["result"])
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "nested"
            write_task_archive(archive, q, d, render_onboard(d))
            text = (archive / "report.txt").read_text()
            self.assertEqual(text.count("homological-observability replay "), 1)
            self.assertTrue(text.endswith("replay . --output-dir ../replayed-run\n"))
