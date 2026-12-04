"""A readable decision preserves the scientific basis of its model weights."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from homological_observability import (
    RecordStudy,
    adopt_current_weights,
    declare_current_weights,
    infer_history,
    verify_current_weights,
)
from homological_observability._record_reports import render_marked
from homological_observability.onboarding import render_onboard, run_onboard


class WeightQualificationReportTests(unittest.TestCase):
    def test_declaration_verification_and_adoption_remain_distinct(self):
        table = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_bytes()
        )
        source = table["mechanism"]
        declared = deepcopy(source)
        del declared["weights"]["prior_values"]
        declared = declare_current_weights(declared, note="external calibration")
        verified = verify_current_weights(source)
        reports = []
        decisions = []
        for request in (declared, verified):
            result = run_onboard(dict(table, mechanism=request))
            self.assertEqual(result["status"], "COMPLETE")
            reports.append(render_onboard(result))
            decisions.append(result["result"]["posterior"]["result"]["mixture"])
        self.assertEqual(decisions[0]["decision"], decisions[1]["decision"])
        self.assertIn("explicit input assumption", reports[0])
        self.assertIn("external calibration", reports[0])
        self.assertIn("Bayes relation verified", reports[1])
        self.assertNotIn("Bayes relation verified", reports[0])
        current = dict(
            result["result"]["posterior_request"],
            weights=decisions[1]["conditioned_weights"],
        )
        numeric_report = render_marked(infer_history(current))
        # The immediate weights are numerical, although their parent was verified.
        self.assertIn("numerical posterior estimate", numeric_report)
        self.assertNotIn("Bayes relation verified", numeric_report)
        adopted = adopt_current_weights(current, note="use this estimate for C")
        child = run_onboard(dict(table, mechanism=adopted, acquisition_id="C"))
        adopted_report = render_onboard(child)
        self.assertIn("explicitly adopted as a new input assumption", adopted_report)
        self.assertIn("use this estimate for C", adopted_report)
        self.assertNotIn("Bayes relation verified", adopted_report)
        extended = (
            RecordStudy.from_request(verified)
            .revise(record={"times": [1, 1.5], "symbols": ["yes", "yes"]})
            .run()
        )
        self.assertEqual(
            extended["result"]["mixture"]["conditioned_weights"]["qualification"][
                "kind"
            ],
            "derived_numeric",
        )
        self.assertIn(
            "Input model weights: Bayes relation verified", render_marked(extended)
        )

    def test_failed_verification_does_not_claim_success(self):
        table = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_bytes()
        )
        source = table["mechanism"]
        source["weights"]["prior_values"] = {"dim": 0.75, "bright": 0.25}
        doc = infer_history(verify_current_weights(source))
        self.assertEqual(doc["status"], "INPUTS_REQUIRED")
        self.assertNotIn("Bayes relation verified", render_marked(doc))

    def test_source_update_describes_the_new_proof(self):
        table = json.loads(
            (Path(__file__).parent / "fixtures/current-weights.json").read_bytes()
        )
        source = table["mechanism"]
        source["weights"] = {
            "basis": "prior",
            "source": "Original model probabilities",
            "values": source["weights"]["prior_values"],
        }
        doc = run_onboard(table)
        self.assertEqual(doc["status"], "COMPLETE")
        inheritance = doc["result"]["posterior_request"]["weights"]["inheritance"]
        self.assertEqual(inheritance["relation"]["status"], "source_update")
        self.assertEqual(inheritance["relation"]["proof"]["status"], "certified")
        report = render_onboard(doc)
        self.assertIn("reconstructed from the source input and observation", report)
        self.assertIn("with a finite proof", report)
        self.assertNotIn("explicit input assumption", report)
