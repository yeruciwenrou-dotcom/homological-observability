"""User-facing regressions for risk, posterior support and archive validity."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from homological_observability import infer_history, recover_critical
from homological_observability.critical_recovery import render_recovery
from homological_observability.marked_records import _pmf, _posterior_law
from homological_observability.record_io import recording_example, render_record_result
from homological_observability.replay import _compare_science


def request(name):
    source = Path(__file__).parent / "fixtures/report_revision" / (name + ".json")
    return json.loads(source.read_text())


class ReportRevisionTests(unittest.TestCase):
    def test_partial_candidate_results_do_not_define_an_overall_action(self):
        for kind in ("integer", "nonzero"):
            with self.subTest(kind=kind):
                q = request("partial-models")
                q["query"] = {"kind": kind}
                limited = infer_history(q)
                report = render_record_result(limited)
                self.assertEqual(limited["status"], "LIMIT_REACHED")
                self.assertIsNone(limited["result"]["mixture"])
                self.assertEqual(report.splitlines()[1], "Status: LIMIT_REACHED")
                self.assertIn("Overall decision unresolved", report.splitlines()[2])
                self.assertIn("1 of 2", report.splitlines()[2])
                self.assertIn("inactive: ", report)
                self.assertNotIn("requires model weights", report)

                del q["limits"]
                complete = infer_history(q)
                self.assertEqual(complete["status"], "COMPLETE")
                self.assertEqual(complete["result"]["mixture"]["decision"]["action"], 1)
                headline = render_record_result(complete).splitlines()[2]
                self.assertIn("62.58%", headline)
                self.assertIn(
                    "Best count estimate: 1" if kind == "integer" else "Report nonzero",
                    headline,
                )

    def test_integer_report_without_model_weights(self):
        request = recording_example("posterior", "two-contact-gross")
        result = infer_history(request)
        self.assertIsNone(result["result"]["mixture"])
        report = render_record_result(result)
        self.assertIn("Conditional wrong-count risk", report.splitlines()[2])
        self.assertNotIn("Identifying the model", report)

        alternative = dict(request["candidates"][0], name="second calibration")
        request["candidates"].append(alternative)
        result = infer_history(request)
        self.assertIsNone(result["result"]["mixture"])
        self.assertIn(
            "Combining them requires model weights",
            render_record_result(result).splitlines()[2],
        )

    def test_positive_full_risk_with_zero_retained_estimate(self):
        doc = recover_critical(request("cut2"))
        d = doc["result"]["bounded_decision"]
        self.assertIs(d["action"], False)
        self.assertEqual(d["risk"], 0)
        self.assertEqual(d["certificate"]["optimal_risk"]["exact"], ["0", "2/11"])
        report = render_recovery(doc)
        self.assertIn("including all omitted mass: [0, 0.18181819]", report)
        self.assertNotIn("below display precision", report)

    def test_large_risk_endpoints_can_be_rendered_and_replayed(self):
        doc = recover_critical(request("large-cost"))
        d = doc["result"]["bounded_decision"]
        self.assertIsNone(d["risk_analytic_range"][1])
        self.assertGreater(Fraction(d["certificate"]["optimal_risk"]["exact"][1]), 1)
        self.assertIn("e+308", render_recovery(doc))
        self.assertEqual(_compare_science(doc, doc)["assessment"], "identical")

    def test_singleton_support_and_legacy_archive(self):
        doc = infer_history(request("id-tagged"))
        self.assertEqual(
            doc["result"]["mixture"]["pmf"], [{"value": 1, "probability": 1.0}]
        )
        archived = deepcopy(doc)
        archived["result"]["mixture"]["pmf"][0]["probability"] = 1.0000000000000002
        comparison = _compare_science(archived, doc)
        self.assertEqual(comparison["assessment"], "historical_probability_invalid")
        self.assertEqual(comparison["action_changes"], [])
        self.assertFalse(comparison["same_scientific_result"])
        self.assertEqual(
            comparison["probability_validity"]["archived_errors"][0]["path"],
            "result.mixture.pmf",
        )
        same_invalid = _compare_science(archived, archived)
        self.assertTrue(same_invalid["exact_result_equal"])
        self.assertFalse(same_invalid["same_scientific_result"])
        self.assertEqual(
            same_invalid["assessment"], "archived_and_current_probability_invalid"
        )

    def test_replay_scopes_provenance_to_the_posterior_document(self):
        posterior = infer_history(request("id-tagged"))
        current = {
            "schema_name": "homological-observability.onboard",
            "schema_version": 1,
            "status": "COMPLETE",
            "result": {"posterior": posterior},
        }
        archived = deepcopy(current)
        old = archived["result"]["posterior"]
        old["producer"]["environment"]["machine"] = "other-machine"
        old["software"]["version"] = "older"
        original = deepcopy(archived)

        direct = _compare_science(old, posterior)
        embedded = _compare_science(archived, current)
        self.assertTrue(direct["same_scientific_result"])
        self.assertEqual(direct["assessment"], "identical")
        self.assertEqual(direct["assessment"], embedded["assessment"])
        self.assertTrue(embedded["same_scientific_result"])
        self.assertFalse(embedded["exact_result_equal"])
        self.assertEqual(
            direct["run_provenance_changes"]["archive"],
            embedded["run_provenance_changes"]["result.posterior"],
        )
        self.assertEqual(archived, original)

        for path, different in [
            (("status",), "LIMIT_REACHED"),
            (("qualification", "execution"), "UNRESOLVED"),
            (("request_sha256",), "0" * 64),
            (("request", "source"), "different calibration"),
            (("result", "mixture", "decision", "action"), None),
            (("result", "producer"), {"version": "scientific payload"}),
        ]:
            with self.subTest(path=path):
                changed = deepcopy(archived)
                node = changed["result"]["posterior"]
                for field in path[:-1]:
                    node = node[field]
                node[path[-1]] = different
                self.assertFalse(
                    _compare_science(changed, current)["same_scientific_result"]
                )
                self.assertFalse(
                    _compare_science(changed["result"]["posterior"], posterior)[
                        "same_scientific_result"
                    ]
                )

        for doc in (archived, current):
            doc["result"]["posterior"]["schema_name"] = "other.posterior"
        self.assertFalse(_compare_science(archived, current)["same_scientific_result"])

    def test_positive_rare_support_survives_display_underflow(self):
        logs, law = _posterior_law({0: 0.0, 1: -1000.0})
        self.assertEqual(
            _pmf(law, logs)[1],
            {"value": 1, "probability": 0.0, "log_probability": -1000.0},
        )
