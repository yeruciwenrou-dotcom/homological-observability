"""Interval propagation, affine count and the certification deadline."""

import math
import unittest

from homological_observability import infer_target_posterior


class EnclosureTests(unittest.TestCase):
    def request(self, rate):
        return {
            "schema_version": 3,
            "source": "analytic Poisson clock",
            "time_unit": "s",
            "initial": "uniform",
            "target": "clicks",
            "model": {"endpoint_potential": [7], "channels": [[0, 0, rate, 1]]},
            "record": {"times": [0.2, 1.0], "state_masks": [[1], [1]]},
            "numerics": {"mode": "enclosure", "grid_size": 15, "tolerance": 1e-4},
        }

    def test_new_models_receive_new_bounds(self):
        for rate in (0.1, 0.3):
            req = self.request(rate)
            doc = infer_target_posterior(req)
            self.assertEqual(doc["status"], "COMPLETE")
            r = doc["result"]
            self.assertLess(r["total_variation_upper"], 1e-4)
            zero = next(v["probability"] for v in r["pmf"] if v["value"] == 0)
            self.assertLess(abs(zero - math.exp(-rate)), r["total_variation_upper"])
            self.assertTrue(r["unique_map_certified"])

    def test_symmetry_breaking_observation(self):
        req = self.request(0.2)
        req["model"]["source_orbits"] = [[0, 1]]
        req["record"]["state_masks"] = [[1, 0], [1, 1]]
        self.assertEqual(
            infer_target_posterior(req)["result"]["reason"],
            "observation_breaks_quotient_symmetry_original_process_required",
        )

    def test_time_and_qualification(self):
        req = self.request(0.1)
        req["numerics"]["budget_seconds"] = 1e-10
        self.assertEqual(infer_target_posterior(req)["status"], "LIMIT_REACHED")
        req["record"]["state_masks"] = [[0.1], [1]]
        self.assertEqual(infer_target_posterior(req)["status"], "UNSUPPORTED")
